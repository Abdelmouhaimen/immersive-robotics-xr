"""Opt-in LAN mode (ADR-0004): HTTPS with a local self-signed certificate plus a short-lived pairing code.

OS-neutral: stdlib `socket`, `cryptography`, `pathlib`. Nothing here contacts an external service.
"""
from __future__ import annotations

import datetime as dt
import hmac
import ipaddress
import os
import secrets
import socket
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs

from ..paths import ROOT

LAN_DIR = ROOT / ".local" / "lan"
COOKIE = "irsp_pair"
MAX_BAD = 10
LOCKOUT_S = 60.0


@dataclass
class LanState:
    enabled: bool = False
    https: bool = False
    code: str = ""
    urls: list[str] = field(default_factory=list)


STATE = LanState()


def new_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def lan_ipv4_addresses() -> list[str]:
    """Non-loopback IPv4 addresses of this machine. Sends no packets."""
    found: list[str] = []

    def add(a: str) -> None:
        try:
            ip = ipaddress.IPv4Address(a)
        except ValueError:
            return
        if not (ip.is_loopback or ip.is_unspecified or ip.is_link_local or ip.is_multicast) and a not in found:
            found.append(a)

    try:  # UDP connect only selects a route; no traffic is sent (TEST-NET-1 address)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 9))
            add(s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            add(info[4][0])
    except OSError:
        pass
    return found


def _cert_ok(cert_path: Path, ips: list[str]) -> bool:
    from cryptography import x509
    try:
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        have = {str(i) for i in san.get_values_for_type(x509.IPAddress)}
        want = set(ips) | {"127.0.0.1"}
        if have != want:
            return False
        expires = cert.not_valid_after_utc
        return expires - dt.datetime.now(dt.timezone.utc) > dt.timedelta(days=7)
    except Exception:
        return False


def ensure_certificate(directory: Path | None = None, ips: list[str] | None = None) -> tuple[Path, Path]:
    """Return (certfile, keyfile); regenerate when the LAN IP set changed or expiry is within 7 days."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    directory = Path(directory) if directory is not None else LAN_DIR
    ips = list(lan_ipv4_addresses() if ips is None else ips)
    directory.mkdir(parents=True, exist_ok=True)
    cert_path, key_path = directory / "bench.pem", directory / "bench.key"
    if cert_path.is_file() and key_path.is_file() and _cert_ok(cert_path, ips):
        return cert_path, key_path

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "irsp local bench")])
    now = dt.datetime.now(dt.timezone.utc)
    sans: list[x509.GeneralName] = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.IPv4Address("127.0.0.1"))]
    sans += [x509.IPAddress(ipaddress.IPv4Address(i)) for i in ips if i != "127.0.0.1"]
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=5)).not_valid_after(now + dt.timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName(sans), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    key_bytes = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption())
    # owner-only key file where the OS supports it (no-op semantics on Windows)
    if key_path.exists():
        key_path.unlink()
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key_bytes)
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def is_loopback(host: str | None) -> bool:
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_loopback


_FORBIDDEN = (b"<!doctype html><meta charset=utf-8><title>Bench paired</title>"
              b"<p style='font-family:sans-serif;padding:2em'>This bench is paired. "
              b"Open the pairing link shown in the host terminal.</p>")


def _headers(scope) -> dict[str, str]:
    return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def _cookie_value(headers: dict[str, str], name: str) -> str:
    for part in headers.get("cookie", "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == name:
            return v
    return ""


class LanGuard:
    """Pure ASGI middleware covering http and websocket scopes."""

    def __init__(self, app, code: str, clock: Callable[[], float] = time.monotonic):
        self.app, self.code, self.clock = app, code, clock
        self.bad: dict[str, list[float]] = {}  # ip -> [count, locked_until]

    def _paired(self, headers: dict[str, str]) -> bool:
        return hmac.compare_digest(_cookie_value(headers, COOKIE).encode(), self.code.encode())

    async def _respond(self, send, status: int, body: bytes, extra: list[tuple[bytes, bytes]] | None = None,
                       ctype: bytes = b"text/html; charset=utf-8"):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", ctype), (b"content-length", str(len(body)).encode()),
                                (b"cache-control", b"no-store")] + (extra or [])})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        client = scope.get("client")
        ip = client[0] if client else ""
        if is_loopback(ip):
            return await self.app(scope, receive, send)
        headers = _headers(scope)

        if scope["type"] == "websocket":
            origin = headers.get("origin", "")
            origin_host = origin.split("://", 1)[-1].split("/", 1)[0] if origin else ""
            if not self._paired(headers) or not origin_host or origin_host != headers.get("host", None):
                await receive()  # websocket.connect
                return await send({"type": "websocket.close", "code": 1008})
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if path.startswith("/pair/"):
            now = self.clock()
            rec = self.bad.get(ip)
            if rec and rec[1] > now:
                return await self._respond(send, 403, _FORBIDDEN)
            if rec and rec[1] and rec[1] <= now:
                self.bad.pop(ip, None)
            if hmac.compare_digest(path[len("/pair/"):].encode(), self.code.encode()):
                self.bad.pop(ip, None)
                cookie = f"{COOKIE}={self.code}; HttpOnly; Secure; SameSite=Strict; Path=/".encode()
                return await self._respond(send, 303, b"", [(b"location", b"/?ws=live"), (b"set-cookie", cookie)])
            rec = self.bad.setdefault(ip, [0, 0.0])
            rec[0] += 1
            if rec[0] >= MAX_BAD:
                rec[1] = now + LOCKOUT_S
                rec[0] = 0
            return await self._respond(send, 403, _FORBIDDEN)
        if not self._paired(headers):
            return await self._respond(send, 403, _FORBIDDEN)
        return await self.app(scope, receive, send)


def install_lan_guard(app, code: str) -> None:
    app.add_middleware(LanGuard, code=code)


def pairing_urls(ips: list[str], port: int, code: str) -> list[str]:
    return [f"https://{ip}:{port}/pair/{code}" for ip in ips]


def instructions(port: int, ips: list[str], code: str) -> str:
    lines = [f"Local address:  https://127.0.0.1:{port}/"]
    if ips:
        lines += [f"Quest address:  {u}" for u in pairing_urls(ips, port, code)]
    else:
        lines.append("No LAN IPv4 address found: check that this machine is on Wi-Fi/Ethernet.")
    lines += [
        "",
        "On the Quest: open Browser, type the Quest address above including https://,",
        "accept the certificate warning once (Advanced -> Proceed), then press 'Enter VR' in the Live bench.",
        "",
        "WARNING: the bench is reachable by anyone on this network who has the pairing code,",
        "and hosted model features (OpenAI, Deepgram) spend the owner's API credits.",
        "The code changes at every server start.",
    ]
    return "\n".join(lines)
