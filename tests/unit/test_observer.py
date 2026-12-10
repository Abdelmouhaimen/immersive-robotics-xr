"""M-21 observer view (DATA-11): a second socket watches an open live session read-only."""
from __future__ import annotations

import pytest

pytest.importorskip("mujoco")

from fastapi import FastAPI, WebSocket  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from irsp.server import sandbox  # noqa: E402


def _app():
    app = FastAPI()

    @app.websocket("/ws/sandbox")
    async def ws(w: WebSocket):
        await sandbox.run_socket(w)
    return app


def test_observer_sees_state_and_cannot_act(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    with TestClient(_app()) as c:
        with c.websocket_connect("/ws/sandbox") as w:            # no session yet: refused with a reason
            w.send_json({"type": "observe"})
            assert w.receive_json()["code"] == "no_session"
        with c.websocket_connect("/ws/sandbox") as owner:
            owner.send_json({"type": "start", "policies": ["velstand"], "snapshot_hz": 10})
            welcome = owner.receive_json()
            assert welcome["type"] == "welcome"
            with c.websocket_connect("/ws/sandbox") as obs:
                obs.send_json({"type": "observe", "session_id": welcome["session_id"]})
                hello = obs.receive_json()
                assert hello["type"] == "observing" and hello["read_only"] and hello["robot_model_id"] == "microduck"
                st = obs.receive_json()
                assert st["type"] == "state" and st["robots"][0]["policy_id"] == "velstand"
                obs.send_json({"type": "quick_push", "side": "left", "magnitude_n": 5.0, "duration_s": 0.2})
                for _ in range(20):
                    m = obs.receive_json()
                    if m["type"] == "refused":
                        break
                assert m["type"] == "refused" and "read-only" in m["message"]
                sess = sandbox.LIVE[welcome["session_id"]]
                assert not sess.pulses and all(e.get("type") != "quick_push" for e in sess.journal)
