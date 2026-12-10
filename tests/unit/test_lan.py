import pytest
from fastapi import FastAPI, WebSocket
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from irsp.server import lan


def peer(app, host):
    async def wrapped(scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            scope = dict(scope, client=(host, 50000))
        await app(scope, receive, send)
    return wrapped


def build(code="123456", enabled=True):
    from irsp.server import app as appmod
    app = FastAPI()
    app.get("/")(lambda: {"ok": True})

    @app.websocket("/ws")
    async def ws(w: WebSocket):
        await w.accept()
        await w.send_text("hi")
        await w.close()
    lan.install_lan_guard(app, code)
    return app


def test_certificate_san_reuse_regen(tmp_path):
    from cryptography import x509
    c1, k1 = lan.ensure_certificate(tmp_path, ["192.168.1.5"])
    san = x509.load_pem_x509_certificate(c1.read_bytes()).extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert {str(i) for i in san.get_values_for_type(x509.IPAddress)} == {"192.168.1.5", "127.0.0.1"}
    assert "localhost" in san.get_values_for_type(x509.DNSName)
    before = c1.read_bytes()
    lan.ensure_certificate(tmp_path, ["192.168.1.5"])
    assert c1.read_bytes() == before
    lan.ensure_certificate(tmp_path, ["10.0.0.9"])
    assert c1.read_bytes() != before
    assert k1.is_file()


def test_lan_ips_do_not_include_loopback():
    assert all(not ip.startswith("127.") for ip in lan.lan_ipv4_addresses())


def test_loopback_passes():
    c = TestClient(peer(build(), "127.0.0.1"))
    assert c.get("/").status_code == 200
    c6 = TestClient(peer(build(), "::1"))
    assert c6.get("/").status_code == 200


def test_pairing_flow_and_lockout():
    c = TestClient(peer(build(), "192.168.1.50"), follow_redirects=False)
    r = c.get("/")
    assert r.status_code == 403 and "This bench is paired" in r.text
    r = c.get("/pair/123456")
    assert r.status_code == 303 and r.headers["location"] == "/?ws=live"
    sc = r.headers["set-cookie"]
    assert "irsp_pair=123456" in sc and "HttpOnly" in sc and "Secure" in sc and "SameSite=strict" in sc.replace("Strict", "strict")
    c2 = TestClient(peer(build(), "192.168.1.50"), follow_redirects=False, base_url="https://testserver")
    c2.cookies.set("irsp_pair", "123456")
    assert c2.get("/").status_code == 200
    c3 = TestClient(peer(build(), "192.168.1.51"), follow_redirects=False)
    for _ in range(10):
        assert c3.get("/pair/000000").status_code == 403
    assert c3.get("/pair/123456").status_code == 403  # locked out even with the right code


def test_lockout_expires():
    t = [0.0]
    inner = FastAPI()
    inner.get("/")(lambda: {"ok": True})
    g = lan.LanGuard(inner, "123456", clock=lambda: t[0])
    c = TestClient(peer(g, "192.168.1.60"), follow_redirects=False)
    for _ in range(10):
        c.get("/pair/1")
    assert c.get("/pair/123456").status_code == 403
    t[0] = 61
    assert c.get("/pair/123456").status_code == 303


def test_websocket_rules():
    c = TestClient(peer(build(), "192.168.1.50"))
    host = "bench.lan:8765"
    good = {"host": host, "origin": f"https://{host}", "cookie": "irsp_pair=123456"}
    with pytest.raises(WebSocketDisconnect):  # no cookie
        with c.websocket_connect("/ws", headers={k: v for k, v in good.items() if k != "cookie"}):
            pass
    with pytest.raises(WebSocketDisconnect):  # cookie, mismatched origin
        with c.websocket_connect("/ws", headers=dict(good, origin="https://evil.example")):
            pass
    with pytest.raises(WebSocketDisconnect):  # cookie, no origin
        with c.websocket_connect("/ws", headers={k: v for k, v in good.items() if k != "origin"}):
            pass
    with c.websocket_connect("/ws", headers=good) as w:
        assert w.receive_text() == "hi"
    loop = TestClient(peer(build(), "127.0.0.1"))
    with loop.websocket_connect("/ws") as w:
        assert w.receive_text() == "hi"


def test_api_lan_hides_code(monkeypatch):
    from irsp.server import app as appmod
    monkeypatch.setattr(lan.STATE, "enabled", True)
    monkeypatch.setattr(lan.STATE, "code", "987654")
    monkeypatch.setattr(lan.STATE, "urls", ["https://1.2.3.4:1/pair/987654"])
    r = TestClient(peer(appmod.app, "192.168.1.9")).get("/api/lan")
    assert r.json() == {"lan": True} and "987654" not in r.text
    r = TestClient(peer(appmod.app, "127.0.0.1")).get("/api/lan").json()
    assert r["code"] == "987654" and r["lan"] is True
    monkeypatch.setattr(lan.STATE, "enabled", False)
    assert TestClient(peer(appmod.app, "127.0.0.1")).get("/api/lan").json() == {"lan": False}


def test_live_status_is_host_only():
    """GET /api/sandbox/live (headset-session monitor) answers loopback callers only."""
    from irsp.server.app import app as real
    assert TestClient(peer(real, "127.0.0.1")).get("/api/sandbox/live").json() == {"sessions": []}
    assert TestClient(peer(real, "10.0.0.7")).get("/api/sandbox/live").status_code == 403
