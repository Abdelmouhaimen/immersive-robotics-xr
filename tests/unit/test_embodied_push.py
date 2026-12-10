"""M-05 embodied push (ADR-0005): contact mapping, proxies, guard rails, journal replay. Headless, CPU, no headset.

These are the automated parts of E-1..E-7 and E-9 run against synthetic input streams; the on-device part (E-8) needs
a Quest and is NOT covered here.
"""
from __future__ import annotations

import numpy as np
import pytest

mujoco = pytest.importorskip("mujoco")

from irsp.interaction import xr_input  # noqa: E402
from irsp.interaction.proxies import ProxyBank, TargetLatch, load_mapping  # noqa: E402
from irsp.robots import microduck as robot  # noqa: E402

CDT = robot.TIMESTEP * robot.DECIMATION
MAP = load_mapping()
REF = f"{MAP['contact_mapping_id']}@{MAP['version']}"
FMAX = MAP["coupling"]["max_force_n"]
RIGHT_CTRL = 3      # index of right-controller-tip in the mapping
CAL = "0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e02"


def _robot(proxies: bool, policy="velstand"):
    sim = robot.build_sim(robot.robot_manifest()["mjcf_entry"], "bam", proxies=MAP if proxies else None)
    if not proxies:
        sim.model.opt.jacobian = mujoco.mjtJacobian.mjJAC_SPARSE
    duck = robot.Microduck(sim, policy)
    duck.reset()
    bank = ProxyBank(sim.model, sim.data, MAP, CDT, robot.DECIMATION) if proxies else None
    return sim, duck, bank


def _step(duck, bank, targets, cmd=(0.0, 0.0, 0.0)):
    duck.set_command(*cmd)
    duck.policy_step()
    if bank is not None:
        bank.set_targets(targets)
    for j in range(robot.DECIMATION):
        if bank is not None:
            bank.before_substep(j)
        duck.physics_step()
        if bank is not None:
            bank.after_substep()
    if bank is not None:
        bank.after_control_step()


def _side_press(speed, depth, hold, k=RIGHT_CTRL, steps=200):
    sim, duck, bank = _robot(True)
    t0, forces, sat = None, [], []
    for n in range(steps):
        tg = [None] * bank.n
        if n >= 25:
            if t0 is None:
                p = sim.data.xpos[duck.trunk].copy()
                t0 = np.array([p[0] - 0.006, p[1] - 0.10, p[2]])
            if n < 25 + hold:
                tg[k] = t0 + np.array([0.0, min(0.10 + depth, (n - 25) * CDT * speed), 0.0])
        _step(duck, bank, tg)
        forces.append(bank.contact_force[k].copy())
        sat.append(bool(bank.saturated[k]))
    return np.array(forces), np.array(sat), duck


def test_mapping_is_schema_valid_and_versioned():
    assert MAP["contact_mapping_id"] == "bench-push" and MAP["method"] == "virtual_coupled_proxy"
    assert MAP["version"].count(".") == 2


def test_identity_idle_proxies_do_not_change_walking():
    """E-4: with proxies parked, the modified model reproduces the unmodified one bit for bit."""
    sa, da, _ = _robot(False)
    sb, db, bb = _robot(True)
    for _ in range(300):
        _step(da, None, None, cmd=(0.2, 0.0, 0.3))
        _step(db, bb, [None] * bb.n, cmd=(0.2, 0.0, 0.3))
    nq, nv = sa.model.nq, sa.model.nv
    assert np.array_equal(sa.data.qpos, sb.data.qpos[:nq]) and np.array_equal(sa.data.qvel, sb.data.qvel[:nv])
    assert np.array_equal(sa.model.body_mass, sb.model.body_mass[:sa.model.nbody])


def test_sustained_force_ceiling():
    """E-1: a press driven far into the robot never delivers more than max_force_n (sustained, 0.1 s mean)."""
    F, sat, _ = _side_press(speed=0.3, depth=0.10, hold=150)
    n = np.linalg.norm(F, axis=1)
    rolling = np.convolve(n, np.ones(5) / 5, mode="valid")
    assert n.max() > 2.0, "the press must actually touch the robot"
    assert sat.any(), "the coupling must reach its ceiling in this test"
    assert rolling.max() <= FMAX * 1.05
    assert (F[n > 0.05, 1] > 0).all(), "contact only pushes: force on the robot points away from the proxy"


def test_impact_bound_fast_jab():
    """E-2: a jab at the speed limit stays under ceiling + proxy momentum per control step."""
    F, _, _ = _side_press(speed=1.0, depth=0.10, hold=60)
    bound = FMAX + MAP["proxies"][RIGHT_CTRL]["mass_kg"] * MAP["safety"]["max_target_speed_mps"] * 2 / CDT
    assert np.linalg.norm(F, axis=1).max() <= bound


def test_proxy_never_materialises_inside_robot():
    sim, duck, bank = _robot(True)
    _step(duck, bank, [None] * bank.n)
    inside = sim.data.xpos[duck.trunk].copy()
    tg = [None] * bank.n
    tg[RIGHT_CTRL] = inside
    _step(duck, bank, tg)
    assert not bank.engaged[RIGHT_CTRL] and bank.blocked[RIGHT_CTRL]
    assert np.linalg.norm(bank.contact_force[RIGHT_CTRL]) == 0.0


def test_guard_rails_fire_their_events():
    """E-3: rate limit, teleport, tracking loss and stale input each produce their event and no target spike."""
    lt = TargetLatch(MAP, CDT)
    k = RIGHT_CTRL
    t = 100.0
    lt.offer(k, np.zeros(3), True, t)
    out, ev = lt.latch(t)
    assert out[k] is not None and ev == []
    lt.offer(k, np.array([0.1, 0.0, 0.0]), True, t + 0.02)          # 5 m/s: rate limited to 1 m/s
    out, ev = lt.latch(t + 0.02)
    assert [e["event"] for e in ev] == ["rate_limited"]
    assert np.linalg.norm(out[k]) == pytest.approx(MAP["safety"]["max_target_speed_mps"] * CDT)
    lt.offer(k, np.array([1.0, 0.0, 0.0]), True, t + 0.04)          # 0.9 m jump: teleport
    out, ev = lt.latch(t + 0.04)
    assert out[k] is None and ev[0]["event"] == "disengaged_teleport"
    lt.offer(k, np.array([1.0, 0.0, 0.0]), True, t + 0.06)
    out, _ = lt.latch(t + 0.06)
    assert out[k] is not None                                         # re-engages from the new place
    lt.offer(k, None, False, t + 0.08)                                # tracking lost: held, then dropped
    out, ev = lt.latch(t + 0.08)
    assert out[k] is not None and ev == []
    out, ev = lt.latch(t + 0.08 + MAP["safety"]["tracking_loss_hold_s"] + 0.01)
    assert out[k] is None and ev[0]["event"] == "disengaged_tracking_lost"
    lt.offer(k, np.zeros(3), True, t + 1.0)
    lt.latch(t + 1.0)
    out, ev = lt.latch(t + 1.0 + MAP["safety"]["stale_input_s"] + 0.01)   # no new sample: stale
    assert out[k] is None and ev[0]["event"] == "disengaged_stale_input"


# ---------------------------------------------------------------------------------- XR samples and sessions
def test_rate_limit_applies_near_the_robot_only():
    """bench-push 1.1.0: 1 m/s within rate_limit_zone_m of the robot (flagged); free_space speed elsewhere (not flagged)."""
    s = MAP["safety"]
    lt = TargetLatch(MAP, CDT)
    k, t = RIGHT_CTRL, 50.0
    dist = lambda p: abs(float(p[0]) - 1.0)                            # robot surface at x = 1 m
    lt.offer(k, np.zeros(3), True, t)
    lt.latch(t, dist)
    lt.offer(k, np.array([0.05, 0.0, 0.0]), True, t + 0.02)            # 2.5 m/s far away: under the free-space limit
    out, ev = lt.latch(t + 0.02, dist)
    assert out[k][0] == pytest.approx(0.05) and ev == []
    lt.offer(k, np.array([0.20, 0.0, 0.0]), True, t + 0.04)            # 7.5 m/s far away: capped at free-space speed, silent
    out, ev = lt.latch(t + 0.04, dist)
    assert out[k][0] == pytest.approx(0.05 + s["free_space_target_speed_mps"] * CDT) and ev == []
    lt.clear()
    lt.offer(k, np.array([0.90, 0.0, 0.0]), True, t + 1.0)             # 0.10 m from the robot: inside the zone
    lt.latch(t + 1.0, dist)
    lt.offer(k, np.array([0.95, 0.0, 0.0]), True, t + 1.02)            # 2.5 m/s near the robot: limited and flagged
    out, ev = lt.latch(t + 1.02, dist)
    assert out[k][0] == pytest.approx(0.90 + s["max_target_speed_mps"] * CDT)
    assert [e["event"] for e in ev] == ["rate_limited"]
    lt.clear()
    lt.offer(k, np.array([0.80, 0.0, 0.0]), True, t + 2.0)             # starts outside the zone, would end inside it
    lt.latch(t + 2.0, dist)
    lt.offer(k, np.array([0.86, 0.0, 0.0]), True, t + 2.02)
    out, ev = lt.latch(t + 2.02, dist)
    assert out[k][0] == pytest.approx(0.80 + s["max_target_speed_mps"] * CDT) and ev[0]["event"] == "rate_limited"


def test_near_miss_event_without_force():
    """TEST_STRATEGY section 7: a proxy that comes within near_miss_distance_m and leaves without contact logs near_miss."""
    sim, duck, bank = _robot(True)
    _step(duck, bank, [None] * bank.n)
    p = sim.data.xpos[duck.trunk].copy()
    k = RIGHT_CTRL
    y, forces, held, phase = p[1] - 0.10, [], 0, "in"
    for _ in range(400):                                               # closed-loop approach to a gap of about 5 mm
        tg = [None] * bank.n
        tg[k] = np.array([p[0] - 0.006, y, p[2]])
        _step(duck, bank, tg)
        forces.append(float(np.linalg.norm(bank.contact_force[k])))
        gap = bank._surface_distance(k, 0.05)
        if phase == "in":
            y += 0.001
            if gap <= 0.006:
                phase = "hold"
        elif phase == "hold":
            held += 1
            if held >= 10:
                phase = "out"
        else:
            y -= 0.003
            if y < p[1] - 0.12:
                break
    assert max(forces) == 0.0, "the approach must not touch"
    ev = [e for e in bank.events if e["event"] == "near_miss"]
    assert len(ev) == 1 and ev[0]["proxy_id"] == "right-controller-tip"
    assert 0.0 < ev[0]["min_gap_m"] <= MAP["safety"]["near_miss_distance_m"]


def test_earlier_mapping_versions_stay_loadable():
    from irsp.interaction.proxies import load_mapping_ref, mapping_ref
    old = load_mapping_ref("bench-push@1.0.0")
    assert old is not None and old["version"] == "1.0.0" and old["coupling"] == MAP["coupling"]
    assert load_mapping_ref(mapping_ref(MAP)) is MAP
    assert load_mapping_ref("bench-push@9.9.9") is None and load_mapping_ref("../x@1") is None


def _sample(session_id, seq, right=None, device="desktop_emulator", tracking="tracked"):
    pose = lambda p: {"position_m": [float(x) for x in p], "orientation_wxyz": [1.0, 0.0, 0.0, 0.0]}
    s = {"schema_version": "1.0.0", "session_id": session_id, "seq": seq, "t_xr_ms": 1000.0 + seq * 16.7,
         "calibration_id": CAL, "source_device": device,
         "head": {"tracking": "tracked", "pose": pose([0.5, 0.0, 0.45])}, "left": {"mode": "none"},
         "right": {"mode": "none"}, "consent": {"capture": False}}
    if right is not None:
        s["right"] = {"mode": "controller", "controller": {"tracking": tracking, "grip": pose(right), "aim": pose(right),
                                                            "buttons": [0.0, 0.0], "axes": [0.0, 0.0, 0.0, 0.0]}}
    return s


def test_xr_sample_checks():
    s = _sample("0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e01", 1, right=[0.1, 0.2, 0.3])
    assert xr_input.quick_check(s) is None
    assert xr_input.schema_problems(s) == []
    bad = _sample("0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e01", 2, right=[0.1, 0.2, 0.3])
    bad["right"]["controller"]["grip"]["orientation_wxyz"] = [1.0, 1.0, 0.0, 0.0]
    assert "pose invalid" in xr_input.quick_check(bad)
    hand = _sample("0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e01", 3)
    hand["left"] = {"mode": "hand", "hand": {"tracking": "tracked", "joint_positions_m": [[0, 0, 1]] * 24, "joint_orientations_wxyz": [[1, 0, 0, 0]] * 24}}
    assert "25 joint" in xr_input.quick_check(hand)
    hand["left"]["hand"]["joint_positions_m"].append([0.0, 0.0, 1.0])
    hand["left"]["hand"]["joint_orientations_wxyz"].append([1.0, 0.0, 0.0, 0.0])
    assert xr_input.quick_check(hand) is None and xr_input.schema_problems(hand) == []
    assert xr_input.tracked_points(hand)["left-hand-tip"] == ([0.0, 0.0, 1.0], True)


def test_session_push_journal_replay_and_estop(tmp_path, monkeypatch):
    """E-5 / E-6 / E-7 through the live-bench session: an emulated controller push is recorded with the ESTIMATED label
    and mapping id, the session re-executes bit for bit from its journal, and an estop disengages every proxy."""
    from irsp.server import sandbox

    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    s = sandbox.SandboxSession(["velstand"])
    s.on_message({"type": "command", "forward_mps": 0.0, "yaw_rate_radps": 0.0})
    for _ in range(20):
        s.step()
    trunk = s.robots[0].sim.data.xpos[s.robots[0].duck.trunk].copy()
    start = trunk + np.array([-0.006, -0.10, 0.0])
    seq = 0
    for n in range(60):                                                    # 0.3 m/s press from the robot's right
        seq += 1
        assert s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right=start + [0, min(0.16, n * CDT * 0.3), 0])}) is None
        s.step()
    snap = s.snapshot()
    assert snap["embodied"]["contact_mapping"] == REF and snap["embodied"]["force_label"] == "ESTIMATED"
    assert snap["embodied"]["ack_seq"] == seq and snap["embodied"]["schema_failed"] == 0
    assert "MOCK input" in snap["input"]
    assert any(p["engaged"] for p in snap["robots"][0]["proxies"])
    s.on_message({"type": "estop", "reason": "user_button"})
    assert not any(r.bank.engaged.any() for r in s.robots)
    assert s.paused and s.event_counts.get("estop") == 1
    s.on_message({"type": "resume"})
    for _ in range(10):
        s.step()
    assert s.pushes and s.pushes[0]["label"] == "ESTIMATED" and s.pushes[0]["contact_mapping"] == REF
    assert s.pushes[0]["peak_force_est_n"] <= FMAX * 1.25
    rec = s.save()
    out = sandbox.replay_session(rec["session_id"])
    assert out["identical"], out


def test_guided_trials_register_time_out_and_replay(tmp_path, monkeypatch):
    """TEST_STRATEGY 5.2 blocks D/E: reset per trial, first push of the block's source registered with its measures,
    no push = not registered after the timeout; the session (with in-step resets) re-executes bit for bit."""
    from irsp.server import sandbox

    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    s = sandbox.SandboxSession(["velstand"])
    s.on_message({"type": "command", "forward_mps": 0.0, "yaw_rate_radps": 0.0})
    for _ in range(20):
        s.step()
    assert s.on_message({"type": "protocol_start", "block": "X"})["type"] == "refused"
    assert s.on_message({"type": "protocol_start", "block": "E", "trials": 2}) is None
    assert s.protocol_state()["phase"] == "waiting" and s.protocol_state()["i"] == 1
    for _ in range(25):
        s.step()
    trunk = s.robots[0].sim.data.xpos[s.robots[0].duck.trunk].copy()
    start = trunk + np.array([-0.006, -0.10, 0.0])
    seq = 0
    for n in range(50):                                                    # trial 1: a controller press
        seq += 1
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq, right=start + [0, min(0.13, n * CDT * 0.3), 0])})
        s.step()
    seq += 1
    s.on_message({"type": "xr_input", "sample": _sample(s.session_id, seq)})     # controller put down: proxy released
    for _ in range(800):
        s.step()
        if s.protocol_state()["i"] == 2:
            break
    assert s.protocol_state()["i"] == 2 and s.protocol_trials[0]["registered"]
    p = next(p for p in s.pushes if p["push_id"] == s.protocol_trials[0]["push_id"])
    assert p["trial"] == "E1" and p["source"] == "controller" and p["label"] == "ESTIMATED"
    for key in ("mean_force_est_n", "sustained_peak_est_n", "input_age_ms_mean", "rate_limited_steps", "tracking_gap_steps"):
        assert p[key] is not None, key
    assert p["sustained_peak_est_n"] <= FMAX * 1.05 and p["mean_force_est_n"] <= p["peak_force_est_n"]
    assert p["recovery"] in ("done", "not_within_10s")
    for _ in range(int(sandbox.PROTOCOL_TRIAL_TIMEOUT_S / CDT) + 80):    # trial 2: nobody pushes
        s.step()
    st = s.protocol_state()
    assert st["phase"] == "done" and st["registered"] == 1
    assert [t["registered"] for t in s.protocol_trials] == [True, False] and s.protocol_trials[1].get("timeout")
    rec = s.save()
    out = sandbox.replay_session(rec["session_id"])
    assert out["identical"], out


def test_session_rejects_wrong_session_and_bad_samples():
    from irsp.server import sandbox

    s = sandbox.SandboxSession(["velstand"])
    r = s.on_message({"type": "xr_input", "sample": _sample("0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e09", 1, right=[0, 0, 0.1])})
    assert r["code"] == "invalid_xr_input" and "session_id" in r["message"]
    r = s.on_message({"type": "xr_input", "sample": {"seq": 1}})
    assert r["code"] == "invalid_xr_input"
    assert s.xr["rejected"] == 2 and s.xr["received"] == 0
    assert s.on_message({"type": "calibration", "calibration_id": CAL, "T_W_X": {"yaw_rad": 0.1, "translation_m": [0, 0, -0.75], "scale": 2.0}})["type"] == "refused"


def test_socket_welcome_time_sync_and_rate():
    from fastapi.testclient import TestClient
    from irsp.server.app import app

    with TestClient(app) as c, c.websocket_connect("/ws/sandbox") as ws:
        ws.send_json({"type": "start", "policies": ["velstand"], "snapshot_hz": 50})
        w = ws.receive_json()
        assert w["type"] == "welcome" and w["contact_mapping"] == REF and w["snapshot_hz"] == 50
        ws.send_json({"type": "time_sync", "t_client_ms": 123.5})
        for _ in range(50):
            m = ws.receive_json()
            if m["type"] == "time_sync":
                assert m["t_client_ms"] == 123.5 and m["t_host_ms"] > 0
                break
        else:
            raise AssertionError("no time_sync reply")
        ws.send_json({"type": "set_rate", "snapshot_hz": 7})
        for _ in range(50):
            m = ws.receive_json()
            if m["type"] == "refused":
                break
        else:
            raise AssertionError("bad rate not refused")


def test_push_capture_replays_the_recorded_force_history(tmp_path, monkeypatch):
    """E-9: a captured push, replayed as a force_profile, applies the recorded force history exactly."""
    from irsp.scenario import compile_plan, load_scenario
    from irsp.server import sandbox
    from irsp.sim.runtime import run_trial

    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    s = sandbox.SandboxSession(["velstand"])
    s.on_message({"type": "command", "forward_mps": 0.0, "yaw_rate_radps": 0.0})
    for _ in range(20):
        s.step()
    trunk = s.robots[0].sim.data.xpos[s.robots[0].duck.trunk].copy()
    start = trunk + np.array([-0.006, -0.10, 0.0])
    for n in range(50):
        s.on_message({"type": "xr_input", "sample": _sample(s.session_id, n + 1, right=start + [0, min(0.14, n * CDT * 0.3), 0])})
        s.step()
    for _ in range(10):
        s.step()
    assert s.pushes, "the press must be recorded as a push"
    push = s.pushes[0]
    spec = load_scenario(sandbox.capture_spec(s.session_id, push))
    assert spec["generated_by"]["author_kind"] == "captured_interaction"
    prof = spec["perturbations"][0]
    assert prof["type"] == "force_profile" and prof["origin"]["contact_mapping_id"] == "bench-push"
    res = run_trial(compile_plan(spec, seed=3))
    begin = next(e for e in res.journal if e["type"] == "perturbation_begin" and e["kind"] == "force_profile")
    h = begin["heading_rad"]
    k0 = int(round(prof["start_s"] / CDT))
    F = np.asarray(res.trace["force_world_n"] if isinstance(res.trace["force_world_n"], np.ndarray) else res.trace["force_world_n"])
    applied = F.reshape(-1, 3)[k0:k0 + len(prof["samples"])]
    c, sn = np.cos(h), np.sin(h)
    want = np.array([[c * x[0] - sn * x[1], sn * x[0] + c * x[1], x[2]] for x in (smp["force_n"] for smp in prof["samples"])])
    assert np.allclose(applied, want, atol=1e-5), "the replay must apply the recorded forces sample for sample"
    end = next(e for e in res.journal if e["type"] == "perturbation_end" and e["kind"] == "force_profile")
    assert end["impulse_n_s"] == pytest.approx(sum(np.linalg.norm(x["force_n"]) for x in prof["samples"]) * CDT, rel=1e-6)


def test_calibration_records_the_bench_anchor(tmp_path, monkeypatch):
    """REQ-MRO-002: the anchor kind and height travel with every calibration change; bad anchors are not recorded."""
    from irsp.server import sandbox

    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    s = sandbox.SandboxSession(["velstand"])
    T = {"yaw_rad": 0.3, "translation_m": [0.1, 0.2, -0.74], "scale": 1.0}
    assert s.on_message({"type": "calibration", "calibration_id": CAL, "T_W_X": T, "anchor": {"kind": "surface_hit_test", "height_m": 0.74}}) is None
    s.on_message({"type": "calibration", "calibration_id": CAL, "T_W_X": T, "anchor": {"kind": "my_table", "height_m": 9}})
    cal = [e for e in s.journal if e["type"] == "calibration_changed"]
    assert cal[0]["anchor"] == {"kind": "surface_hit_test", "height_m": 0.74} and "anchor" not in cal[1]
    s.step()
    assert s.save() and s.anchor == {"kind": "surface_hit_test", "height_m": 0.74}
