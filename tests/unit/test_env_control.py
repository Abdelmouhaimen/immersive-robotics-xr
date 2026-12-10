"""M-08 live edits: spoken/typed environment changes are validated (rejected, never clamped), applied at a step boundary
after an explicit accept, journalled, and replayed bit for bit."""
import math

import numpy as np
import pytest

pytest.importorskip("mujoco")

from irsp.interaction import env_control  # noqa: E402

CUR = {"gravity_mps2": 9.81, "friction_mu": 1.0, "slope_pitch_rad": 0.0, "slope_roll_rad": 0.0}
BOUNDS = {"gravity_magnitude_range_mps2": [1.0, 15.0], "ground_friction_mu_range": [0.05, 1.5], "max_slope_rad": 0.3}


def test_parse_and_check():
    assert env_control.parse("moon gravity", CUR)["change"] == {"gravity_mps2": 1.62}
    assert env_control.parse("lower the gravity", CUR)["change"] == {"gravity_mps2": 4.905}
    assert env_control.parse("make the floor slippery", CUR)["change"] == {"friction_mu": 0.3}         # owner, 2026-12-05
    assert "warning" not in env_control.parse("make the floor slippery", CUR)["summary"]
    vs = env_control.parse("a very slippery floor", CUR)
    assert vs["change"] == {"friction_mu": 0.2} and "warning: below 0.3" in vs["summary"]
    assert env_control.parse("an icy floor", CUR)["change"] == {"friction_mu": 0.05}
    assert env_control.parse("slippery floor, friction 0.5", CUR)["change"] == {"friction_mu": 0.5}       # a number wins
    assert env_control.parse("a 10 degree uphill", CUR)["change"] == {"slope_pitch_rad": round(math.radians(10), 4)}
    assert env_control.parse("reset the environment", CUR)["change"]["gravity_mps2"] == 9.81
    assert env_control.parse("sing a song", CUR)["change"] is None
    assert env_control.check({"gravity_mps2": 24.79}, BOUNDS)[0].startswith("gravity 24.79")
    assert env_control.check({"slope_pitch_rad": 0.5}, BOUNDS) and env_control.check({"friction_mu": 0.2}, BOUNDS) == []
    assert env_control.is_env_text("jupiter gravity please") and not env_control.is_env_text("a ball in my hand")


def test_live_edit_accept_apply_replay(tmp_path, monkeypatch):
    from irsp.server import sandbox
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    s = sandbox.SandboxSession(["velstand"])
    for _ in range(10):
        s.step()
    bad = s.on_message({"type": "say", "text": "jupiter gravity"})
    assert bad["type"] == "env_proposal" and bad["status"] == "rejected" and "outside" in bad["problems"][0]
    assert s.on_message({"type": "proposal_accept"})["type"] == "refused"
    ok = s.on_message({"type": "say", "text": "mars gravity and a slippery floor"})
    assert ok["status"] == "valid" and ok["change"] == {"gravity_mps2": 3.71, "friction_mu": 0.3}
    assert s.snapshot()["proposal"]["kind"] == "env"
    m = s.robots[0].sim.model
    assert m.opt.gravity[2] == pytest.approx(-9.81)                        # nothing changes before accept
    assert s.on_message({"type": "proposal_accept"})["type"] == "env_queued"
    s.step()
    assert m.opt.gravity[2] == pytest.approx(-3.71) and m.geom_friction[s.robots[0].sim.foot_geoms[0], 0] == pytest.approx(0.3)
    assert s.snapshot()["env"]["gravity_mps2"] == 3.71 and s.snapshot()["proposal"] is None
    obj = s.on_message({"type": "say", "text": "a ball in front of the robot"})
    assert obj["type"] == "object_proposal" and s.snapshot()["proposal"]["kind"] == "object"
    for _ in range(40):
        s.step()
    rec = s.save()
    assert sandbox.replay_session(rec["session_id"])["identical"]
    e = next(e for e in s.journal if e["type"] == "env_changed")
    assert np.allclose(e["gravity_vector_mps2"], [0, 0, -3.71])
