"""M-09 object workspace (specs/object-authoring): offline author, bounds (rejected, never clamped), spawn, in-hand retry,
force-limited grasp, release with the proxy's velocity, launch limits, impacts labelled ESTIMATED, exact replay."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("mujoco")

from irsp.authors import objects as author  # noqa: E402
from irsp.interaction.objects import OBJECT_LIMITS, check_object  # noqa: E402
from irsp.robots import microduck as robot  # noqa: E402

CDT = robot.TIMESTEP * robot.DECIMATION
CAL = "0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e02"
ROBOT = {"position_m": [0.0, 0.0, 0.15], "heading_rad": 0.0}


def test_author_templates():
    p = author.propose("a ball in my right hand", [], ROBOT)
    assert p["op"] == "spawn" and p["object"]["shape"] == "sphere" and p["object"]["placement"] == {"kind": "in_hand", "side": "right"}
    p = author.propose("a red 200 g box 20 cm in front of the robot", [], ROBOT)
    o = p["object"]
    assert o["shape"] == "box" and o["mass_kg"] == 0.2 and o["rgba"][0] > 0.8
    assert o["placement"]["kind"] == "world" and o["placement"]["pose"]["position_m"][0] == pytest.approx(0.2)
    live = [{"object_id": "ball", "shape": "sphere", "spec": author.propose("a ball", [], ROBOT)["object"]}]
    e = author.propose("make the ball heavier", live, ROBOT)
    assert e["op"] == "edit" and e["object"]["mass_kg"] == pytest.approx(0.1)
    assert author.propose("remove everything", live, ROBOT)["op"] == "clear"
    assert author.propose("delete the ball", live, ROBOT) == {"op": "remove", "object_id": "ball", "summary": "remove ball"}
    assert author.propose("os.system('rm -rf /')", [], ROBOT)["op"] == "none"
    assert author.propose("another ball", live, ROBOT)["object"]["id"] == "ball-2"


def test_bounds_reject_never_clamp():
    ok = {"id": "b", "shape": "sphere", "size_m": [0.03], "mass_kg": 0.05, "placement": {"kind": "in_hand", "side": "left"}}
    assert check_object(ok) == []
    big = dict(ok, size_m=[0.5], mass_kg=1.0)
    why = check_object(big)
    assert any("size_m[0] = 0.5" in w for w in why) and any("mass_kg = 1.0" in w for w in why)
    assert check_object(dict(ok, shape="box"))[0].startswith("size_m for a box needs 3")
    assert "schema" in check_object(dict(ok, script="x"))[0]
    assert check_object(dict(ok, friction_mu=0.01))[0].startswith("friction_mu")


def _pose(p):
    return {"position_m": [float(x) for x in p], "orientation_wxyz": [1.0, 0.0, 0.0, 0.0]}


def _sample(sid, seq, right_ctrl=None, grip=0.0, right_hand=None, pinch=False):
    s = {"schema_version": "1.0.0", "session_id": sid, "seq": seq, "t_xr_ms": 1000.0 + seq * 16.7, "calibration_id": CAL,
         "source_device": "desktop_emulator", "head": {"tracking": "tracked", "pose": _pose([0.5, 0.0, 0.45])},
         "left": {"mode": "none"}, "right": {"mode": "none"}, "consent": {"capture": False}}
    if right_ctrl is not None:
        s["right"] = {"mode": "controller", "controller": {"tracking": "tracked", "grip": _pose(right_ctrl), "aim": _pose(right_ctrl),
                                                            "buttons": [0.0, grip], "axes": [0.0] * 4}}
    if right_hand is not None:
        c = np.asarray(right_hand, dtype=float)
        jp = [list(c + np.array([0.0, 0.0, 0.002 * i])) for i in range(25)]
        s["right"] = {"mode": "hand", "hand": {"tracking": "tracked", "joint_positions_m": jp,
                                               "joint_orientations_wxyz": [[1.0, 0.0, 0.0, 0.0]] * 25, "pinch": pinch}}
    return s


def _session(tmp_path, monkeypatch):
    from irsp.server import sandbox
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    s = sandbox.SandboxSession(["velstand"])
    s.on_message({"type": "command", "forward_mps": 0.0, "yaw_rate_radps": 0.0})
    for _ in range(20):
        s.step()
    return sandbox, s


def _accept(s, text):
    p = s.on_message({"type": "object_propose", "text": text})
    assert p["type"] == "object_proposal" and p["status"] == "valid", p
    assert s.on_message({"type": "object_accept", "proposal_id": p["proposal_id"]})["type"] == "object_queued"
    s.step()
    return p


def test_spawn_grab_throw_impact_and_replay(tmp_path, monkeypatch):
    sandbox, s = _session(tmp_path, monkeypatch)
    assert "objects:bench-objects@" in s.model_variant
    _accept(s, "a 100 g ball 25 cm to the right of the robot")
    objs = s.snapshot()["objects"]["objects"]
    assert len(objs) == 1 and objs[0]["object_id"] == "ball"
    for _ in range(40):                                                      # it settles on the bench top
        s.step()
    bank = s.robots[0].objects
    n = bank.slot_of("ball")
    ball = bank.position(n)
    assert abs(ball[2] - 0.03) < 0.005
    seq = 0
    tip = ball + np.array([0.0, 0.0, 0.03])                                  # controller tip touching the top of the ball
    for g in (0.0, 1.0):
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_ctrl=tip, grip=g)})
        s.step()
    assert bank.held and s.journal[-1]["type"] in ("grab", "proxy_targets") or any(e["type"] == "grab" for e in s.journal)
    trunk = s.robots[0].sim.data.xpos[s.robots[0].duck.trunk].copy()
    for i in range(30):                                                      # lift 10 cm
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_ctrl=tip + [0, 0, min(0.10, i * 0.006)], grip=1.0)})
        s.step()
        f = s.robots[0].sim.data.xfrc_applied[bank.slots[n]["body"], :3]
        assert np.linalg.norm(f) <= bank.fmax + 1e-9                          # grasp ceiling never exceeded
    assert bank.position(n)[2] > 0.09, "the held ball follows the hand up"
    start = tip + np.array([0, 0, 0.10])
    toward = (trunk - start) / np.linalg.norm(trunk - start)
    for i in range(8):                                                       # swing toward the robot, release mid-swing
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_ctrl=start + toward * 0.03 * i, grip=1.0 if i < 6 else 0.0)})
        s.step()
    rel = [e for e in s.journal if e["type"] == "release"]
    assert rel and rel[-1]["velocity_mps"] is not None
    v = np.array(rel[-1]["velocity_mps"])
    assert np.linalg.norm(v) <= OBJECT_LIMITS["max_launch_speed_mps"]
    seq += 1
    s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq)})
    for _ in range(150):
        s.step()
    imps = s.objects.impacts
    assert imps and imps[0]["label"] == "ESTIMATED" and imps[0]["method"] == "solver_contact_force" and imps[0]["object_id"] == "ball"
    rec = s.save()
    out = sandbox.replay_session(rec["session_id"])
    assert out["identical"], out


def test_in_hand_spawn_waits_for_a_tracked_palm(tmp_path, monkeypatch):
    sandbox, s = _session(tmp_path, monkeypatch)
    _accept(s, "a ball in my right hand")
    assert "not tracked" in s.snapshot()["objects"]["message"] and not s.robots[0].objects.active()
    seq, palm = 0, np.array([0.25, -0.25, 0.25])
    for _ in range(3):
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_hand=palm)})
        s.step()
    bank = s.robots[0].objects
    assert bank.active() and bank.held, "spawned at the palm and held"
    spawn = next(e for e in s.journal if e["type"] == "object_spawn")
    assert spawn["grab"]["proxy"] == s.proxy_index["right-hand-tip"]
    for i in range(20):                                                      # stays with the hand while it is not pinched
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_hand=palm)})
        s.step()
    assert bank.held
    for pinch in (True, False):                                              # a pinch cycle lets go
        for _ in range(3):
            seq += 1
            s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_hand=palm, pinch=pinch)})
            s.step()
    assert not bank.held and any(e["type"] == "release" for e in s.journal)


def test_limits_overlap_count_and_energy(tmp_path, monkeypatch):
    sandbox, s = _session(tmp_path, monkeypatch)
    p = s.on_message({"type": "object_propose", "text": "a 2 kg box in front of the robot"})
    assert p["status"] == "rejected" and "mass_kg" in p["problems"][0]
    assert s.on_message({"type": "object_accept", "proposal_id": p["proposal_id"]})["type"] == "refused"
    trunk = s.robots[0].sim.data.xpos[s.robots[0].duck.trunk]
    inside = {"id": "box", "shape": "box", "size_m": [0.03, 0.03, 0.03], "mass_kg": 0.1,
              "placement": {"kind": "world", "pose": {"position_m": [float(trunk[0]), float(trunk[1]), float(trunk[2])], "orientation_wxyz": [1, 0, 0, 0]}}}
    q = s.on_message({"type": "object_propose_spec", "object": inside})
    s.on_message({"type": "object_accept", "proposal_id": q["proposal_id"]})
    s.step()
    assert not s.robots[0].objects.active() and "overlap" in s.objects.message
    for i in range(3):
        _accept(s, f"a box {20 + 6 * i} cm behind the robot")
    p = s.on_message({"type": "object_propose", "text": "a box to the left of the robot"})
    assert p["status"] == "rejected" and "no free box slot" in p["problems"][0]
    # kinetic-energy limit: a 0.3 kg ball released at about 2.5 m/s (> 0.5 J) is refused and stays held
    s.on_message({"type": "object_quick", "what": "clear"})
    s.step()
    _accept(s, "a 300 g ball 25 cm to the right of the robot")
    for _ in range(40):
        s.step()
    bank = s.robots[0].objects
    n = bank.slot_of("ball")
    tip = bank.position(n) + np.array([0.0, 0.0, 0.04])
    seq = 0
    for g in (0.0, 1.0, 1.0):
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_ctrl=tip, grip=g)})
        s.step()
    assert bank.held
    away = np.array([0.0, -1.0, 0.0])
    for i in range(14):
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_ctrl=tip + away * 0.05 * i + [0, 0, 0.1], grip=1.0 if i < 12 else 0.0)})
        s.step()
    assert s.event_counts.get("release_refused", 0) >= 1 and bank.held


def test_held_spin_is_damped_in_the_world_frame(tmp_path, monkeypatch):
    """bench-objects 1.1.0: a held, rotated, spinning ball settles. (1.0.0 used the body-frame spin as a world torque;
    a held ball blew up in the first Quest session. 1.0.0 behaviour is kept only to replay sessions recorded with it.)"""
    import mujoco
    sandbox, s = _session(tmp_path, monkeypatch)
    _accept(s, "a ball 25 cm to the right of the robot")
    for _ in range(30):
        s.step()
    bank = s.robots[0].objects
    assert bank.limits_version != "1.0.0"
    n = bank.slot_of("ball")
    tip = bank.position(n) + np.array([0.0, 0.0, 0.03])
    seq = 0
    for g in (0.0, 1.0):
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_ctrl=tip, grip=g)})
        s.step()
    assert bank.held
    sl, d = bank.slots[n], s.robots[0].sim.data
    q = np.zeros(4); mujoco.mju_axisAngle2Quat(q, np.array([1.0, 1.0, 0.0]) / np.sqrt(2), 2.0)
    d.qpos[sl["qadr"] + 3:sl["qadr"] + 7] = q                        # rotated, so body and world frames differ
    d.qvel[sl["dadr"] + 3:sl["dadr"] + 6] = [5.0, -3.0, 8.0]
    spins = []
    for _ in range(100):
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_ctrl=tip + [0, 0, 0.05], grip=1.0)})
        s.step()
        spins.append(float(np.linalg.norm(d.qvel[sl["dadr"] + 3:sl["dadr"] + 6])))
    assert max(spins) < 10.0 and spins[-1] < 1.0, spins[::10]


def test_real_object_twin_needs_two_hand_confirm_and_stays_disclosed(tmp_path, monkeypatch):
    """M-16 first deliverable (REQ-MRO-007/008): a twin of a real held object, hand-relative, disclosed, confirmed with
    both hands; never released by a pinch; removed (not dropped) when hand tracking is lost."""
    sandbox, s = _session(tmp_path, monkeypatch)
    p = s.on_message({"type": "say", "text": "my real ball is in my right hand"})
    assert p["status"] == "valid" and p["association"]["method"] == "hand_relative_fixed_offset" and p["object"]["id"] == "real-ball"
    r = s.on_message({"type": "object_accept", "proposal_id": p["proposal_id"]})
    assert r["type"] == "refused" and "two-hand confirm" in r["message"]
    assert s.on_message({"type": "proposal_accept", "proposal_id": p["proposal_id"], "via": "two_hand_confirm"})["type"] == "object_queued"
    seq, palm = 0, np.array([0.25, -0.25, 0.25])
    for pinch in (False, False, True, True, False, False):
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right_hand=palm, pinch=pinch)})
        s.step()
    bank = s.robots[0].objects
    assert bank.held, "a pinch cycle does not release a real-object twin"
    tw = s.snapshot()["objects"]["twins"]
    assert tw and "not tracked itself" in tw[0]["notice"] and "not measured" in tw[0]["notice"]
    spawn = next(e for e in s.journal if e["type"] == "object_spawn")
    assert spawn["association"]["kind"] == "real_object_twin"
    for _ in range(30):                                                   # hand disappears: the twin is removed, not dropped
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq)})
        s.step()
    assert not bank.active() and any(e["type"] == "object_despawn" and "twin removed" in e["reason"] for e in s.journal)
    assert not any(e["type"] == "release" for e in s.journal)
    rec = s.save()
    assert sandbox.replay_session(rec["session_id"])["identical"]


def test_edit_of_a_resting_object_respawns_it_clear_of_the_floor(tmp_path, monkeypatch):
    """Found 2026-12-01: an edit respawned the object in floor contact, the overlap check refused it and it vanished."""
    sandbox, s = _session(tmp_path, monkeypatch)
    _accept(s, "a 100 g ball 25 cm to the right of the robot")
    for _ in range(40):                                                      # settled: resting on the bench top
        s.step()
    _accept(s, "make the ball heavier")
    objs = {o["object_id"]: o for o in s.objects.listing()}
    assert "ball" in objs and objs["ball"]["spec"]["mass_kg"] == pytest.approx(0.2), s.objects.message
    rec = s.save()
    assert sandbox.replay_session(rec["session_id"])["identical"]
