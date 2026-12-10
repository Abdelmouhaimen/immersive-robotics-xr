"""M-13 opt-in motion capture (specs/dataset-recording, DEC-024): scopes, refusals, gap masks, manifest, export, delete."""
from __future__ import annotations

import io
import json
import zipfile

import numpy as np
import pytest

pytest.importorskip("mujoco")

from irsp.contracts import validate  # noqa: E402

CAL = "0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e02"


def _pose(p):
    return {"position_m": [float(x) for x in p], "orientation_wxyz": [1.0, 0.0, 0.0, 0.0]}


def _sample(sid, seq, hand="tracked", drop_joint=None, ctrl=False):
    s = {"schema_version": "1.0.0", "session_id": sid, "seq": seq, "t_xr_ms": 1000.0 + seq * 13.9, "calibration_id": CAL,
         "source_device": "quest3", "head": {"tracking": "tracked", "pose": _pose([0.5, 0.0, 1.2 + 0.001 * seq])},
         "left": {"mode": "none"}, "right": {"mode": "none"}, "consent": {"capture": True}}
    jp = [[0.3, -0.2, 0.9 + 0.002 * i] for i in range(25)]
    jo = [[1.0, 0.0, 0.0, 0.0]] * 25
    if drop_joint is not None:
        jp[drop_joint] = None
        jo = list(jo)
        jo[drop_joint] = None
    s["right"] = {"mode": "hand", "hand": {"tracking": hand, "joint_positions_m": jp, "joint_orientations_wxyz": jo, "pinch": False}}
    if ctrl:
        s["left"] = {"mode": "controller", "controller": {"tracking": "tracked", "grip": _pose([0.1, 0.2, 0.9]), "aim": _pose([0.1, 0.25, 0.9]),
                                                           "buttons": [0.0, 1.0, 0.0, 0.0, 1.0], "axes": [0.0, 0.0, 0.3, -0.2]}}
    return s


@pytest.fixture
def sess(tmp_path, monkeypatch):
    from irsp.interaction import capture as cap
    from irsp.server import sandbox
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    monkeypatch.setattr(cap, "CAPTURES", tmp_path / "captures")
    s = sandbox.SandboxSession(["velstand"])
    s.on_message({"type": "command", "forward_mps": 0.0, "yaw_rate_radps": 0.0})
    for _ in range(5):
        s.step()
    return sandbox, cap, s


def test_only_granted_scopes_are_recorded_and_gaps_stay_gaps(sess):
    sandbox, cap, s = sess
    r = s.on_message({"type": "capture_start", "scopes": ["head_pose", "hand_joints"], "subject_ref": "p1"})
    assert r["type"] == "capture_started" and r["notice_version"] == cap.NOTICE_VERSION
    assert s.snapshot()["capture"]["recording"]
    seq = 0
    for i in range(30):
        seq += 1
        hand = "lost" if 10 <= i < 13 else "tracked"
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, hand=hand, drop_joint=9 if i == 20 else None, ctrl=True)})
        s.step()
    out = s.on_message({"type": "capture_stop"})
    assert out["type"] == "capture_saved" and out["ended_by"] == "user"
    d = cap.CAPTURES / out["capture_id"]
    m = json.loads((d / "manifest.json").read_text())
    validate(m, "motion-capture-session")
    assert m["consent"]["scopes"] == ["head_pose", "hand_joints"] and m["consent"]["subject_ref"] == "p1"
    assert {st["scope"] for st in m["streams"]} == {"head_pose", "hand_joints"}            # AC-REC-001A: no controller stream
    assert m["retention"] == {"storage": "local_only", "delete_after": "manual"} and "export_license" not in m["retention"]
    assert not list(d.glob("controller_pose*")) and not list(d.glob("*video*")) and not list(d.glob("*audio*"))
    hj = np.load(d / "hand_joints.npz")
    mk = np.load(d / "hand_joints.mask.npz")["right"]
    assert hj["right_joint_positions_m"].shape == (30, 25, 3)
    assert not mk[10:13].any() and mk[:10].all() and mk[13:20].all()                        # tracking lost: whole hand masked
    assert not mk[20, 9] and mk[20, :9].all()                                                 # one missing joint: only that joint
    assert np.isnan(hj["right_joint_positions_m"][11]).all() and np.isnan(hj["right_joint_positions_m"][20, 9]).all()
    assert not np.isnan(hj["right_joint_positions_m"][21]).any()                              # nothing interpolated, nothing lost
    assert np.load(d / "hand_joints.mask.npz")["left"].sum() == 0                             # left was a controller, not a hand
    hp = np.load(d / "head_pose.npz")
    assert np.all(np.diff(hp["t_xr_ms"]) > 0) and np.all(np.diff(hp["sim_step"]) >= 0) and hp["t_host_ns"].dtype == np.int64
    hst = next(st for st in m["streams"] if st["scope"] == "head_pose")
    assert hst["sample_count"] == 30 and hst["missing_fraction"] == 0.0 and hst["measured_rate_hz"] == pytest.approx(1000 / 13.9, rel=1e-3)


def test_controllers_and_simulation_events(sess):
    sandbox, cap, s = sess
    s.on_message({"type": "capture_start", "scopes": ["controller_pose", "sim_events"], "subject_ref": "op-2"})
    for seq in range(1, 11):
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, ctrl=True)})
        s.step()
    s.on_message({"type": "quick_push", "side": "left", "magnitude_n": 3.0, "duration_s": 0.1})
    for _ in range(10):
        s.step()
    out = s.capture_stop("disconnect")
    d = cap.CAPTURES / out["capture_id"]
    m = json.loads((d / "manifest.json").read_text())
    validate(m, "motion-capture-session")
    names = {st["name"] for st in m["streams"]}
    assert names == {"controller-pose", "sim-events", "robot-state"}
    c = np.load(d / "controller_pose.npz")
    assert c["left_buttons"].shape == (10, 16) and c["left_buttons"][0, 1] == 1.0 and np.isnan(c["left_buttons"][0, 5])
    assert np.load(d / "controller_pose.mask.npz")["left"].all() and not np.load(d / "controller_pose.mask.npz")["right"].any()
    ev = [json.loads(x) for x in (d / "sim_events.jsonl").read_text().splitlines()]
    assert ev[0]["type"] == "capture_started" and any(e["type"] == "force" for e in ev)
    rs = np.load(d / "robot_state.npz")
    assert len(rs["sim_step"]) == 20 and rs["robot0_trunk_position_m"].shape == (20, 3)
    assert json.loads((d / "capture_info.json").read_text())["ended_by"] == "disconnect"


def test_refusals_export_delete_and_replay(sess):
    sandbox, cap, s = sess
    assert "not offered" in s.on_message({"type": "capture_start", "scopes": ["head_pose", "passthrough_video"], "subject_ref": "p1"})["message"]
    assert "not offered" in s.on_message({"type": "capture_start", "scopes": ["audio"], "subject_ref": "p1"})["message"]
    assert "code" in s.on_message({"type": "capture_start", "scopes": ["head_pose"], "subject_ref": "someone@example.com"})["message"]
    assert s.on_message({"type": "capture_stop"})["type"] == "refused"
    assert not cap.CAPTURES.exists() or not any(cap.CAPTURES.iterdir())                       # refused: nothing created
    s.on_message({"type": "capture_start", "subject_ref": "p1"})
    assert s.on_message({"type": "capture_start", "subject_ref": "p1"})["message"] == "already recording"
    for seq in range(1, 6):
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq)})
        s.step()
    cid = s.on_message({"type": "capture_stop"})["capture_id"]
    assert [c["capture_id"] for c in cap.list_captures()] == [cid]
    z = zipfile.ZipFile(io.BytesIO(cap.export_zip(cid)))
    assert f"{cid}/manifest.json" in z.namelist()
    rec = s.save()
    assert sandbox.replay_session(rec["session_id"])["identical"]                             # capture never touches physics
    assert cap.delete(cid)["files"] >= 5 and not (cap.CAPTURES / cid).exists() and cap.list_captures() == []
    with pytest.raises(FileNotFoundError):
        cap.delete("../" + cid)
