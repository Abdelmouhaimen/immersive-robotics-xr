"""M-21 robot adapter contract: every robot (Microduck, Unitree G1, Unitree Go2) passes the same tests. Skipped for a
robot whose assets are not fetched (scripts/fetch_assets.py --robots, scripts/convert_g1_policy.py)."""
from __future__ import annotations

import copy

import numpy as np
import pytest

mujoco = pytest.importorskip("mujoco")

from irsp.robots import registry  # noqa: E402
from irsp.scenario import ScenarioRejected, compile_plan, load_scenario  # noqa: E402

ROBOTS = list(registry.MODULES)
WALK = {"microduck": 0.2, "unitree_g1": 0.5, "unitree_go2": 0.5}
MIN_TRAVEL = {"microduck": 0.15, "unitree_g1": 1.2, "unitree_go2": 1.2}       # metres in 4 s at WALK speed


def _robot(rid):
    R = registry.get(rid)
    try:
        R.verify_assets()
        R.verify_policy(R.DEFAULT_POLICY)
    except (RuntimeError, FileNotFoundError, OSError) as e:
        pytest.skip(f"{rid} not fetched: {e}")
    return R


def _run(R, cmd, steps, policy=None):
    sim = R.build_sim(R.robot_manifest()["mjcf_entry"], R.DEFAULT_ACTUATOR)
    r = R.Robot(sim, policy or R.DEFAULT_POLICY)
    r.reset()
    r.set_command(*cmd)
    for _ in range(steps):
        r.policy_step()
        for _ in range(R.DECIMATION):
            r.physics_step()
    return r


@pytest.mark.parametrize("rid", ROBOTS)
def test_manifests_and_interface(rid):
    R = _robot(rid)
    man = R.robot_manifest()
    assert man["robot_model_id"] == rid and abs(R.TIMESTEP * R.DECIMATION - 0.02) < 1e-12
    for name in ("Robot", "build_sim", "policy_manifest", "verify_policy", "JOINTS", "TRUNK", "OBS_SLICES", "NUM_ACTIONS",
                 "DEFAULT_ACTUATOR", "DEFAULT_POLICY", "STAGE", "PAIR_OFFSET", "VISUAL_GROUP"):
        assert hasattr(R, name), name
    assert R.policy_manifest(R.DEFAULT_POLICY)["robot_model_id"] == rid
    assert R.TRUNK in man["collision"]["pushable_bodies"]
    assert len(R.JOINTS) == R.NUM_ACTIONS == R.policy_manifest(R.DEFAULT_POLICY)["action"]["dim"]


@pytest.mark.parametrize("rid", ROBOTS)
def test_stands_walks_and_is_deterministic(rid):
    R = _robot(rid)
    fd = R.robot_manifest()["fall_detector"]
    s = _run(R, (0.0, 0.0, 0.0), 100)                                   # 2 s standing
    assert s.tilt() < fd["max_tilt_rad"] and s.base_height() > fd["min_base_height_m"]
    a = _run(R, (WALK[rid], 0.0, 0.0), 200)                             # 4 s walking
    b = _run(R, (WALK[rid], 0.0, 0.0), 200)
    assert a.state_digest() == b.state_digest()
    assert a.base_pos()[0] > MIN_TRAVEL[rid], f"{rid} walked only {a.base_pos()[0]:.2f} m"
    assert a.tilt() < fd["max_tilt_rad"]


@pytest.mark.parametrize("rid", ROBOTS)
def test_scenarios_run_and_bounds_reject(rid):
    from irsp.sim.runtime import run_trial
    R = _robot(rid)
    b = R.robot_manifest()["bounds_profile"]
    spec = {"schema_version": "1.0.0", "scenario_id": f"contract-{rid.replace('_', '-')}", "title": "contract",
            "generated_by": {"author_kind": "human", "author_id": "test", "created_at": "2026-12-01T00:00:00Z"},
            "robot": {"robot_model_id": rid, "policy_id": R.DEFAULT_POLICY, "task": "walk",
                      "command": {"forward_mps": WALK[rid], "lateral_mps": 0.0, "yaw_rate_radps": 0.0}},
            "environment": {"ground": {"friction_mu": 1.0}},
            "perturbations": [{"id": "p", "type": "force_pulse", "label": "small push", "body": R.TRUNK, "direction": [0, 1, 0],
                               "direction_frame": "robot_heading", "magnitude_n": b["max_external_force_n"] * 0.05, "start_s": 1.0, "duration_s": 0.1}],
            "duration_s": 3.0, "outcome": {"stop_on_fall": False}}
    ok = load_scenario(copy.deepcopy(spec))
    r1, r2 = run_trial(compile_plan(ok, 3), record_trace=False), run_trial(compile_plan(ok, 3), record_trace=False)
    assert r1.final_state_digest == r2.final_state_digest and r1.outcome["status"] != "error"
    bad = copy.deepcopy(spec)
    bad["perturbations"][0]["magnitude_n"] = b["max_external_force_n"] * 2
    with pytest.raises(ScenarioRejected):
        load_scenario(bad)
    other = next(x for x in ROBOTS if x != rid)
    wrong = copy.deepcopy(spec)
    wrong["robot"]["policy_id"] = registry.get(other).DEFAULT_POLICY
    with pytest.raises(ScenarioRejected, match="drives|not registered"):
        load_scenario(wrong)


@pytest.mark.parametrize("rid", ROBOTS)
def test_live_bench_identity_replay_and_push_ceiling(rid, tmp_path, monkeypatch):
    R = _robot(rid)
    from irsp.interaction.proxies import ProxyBank, mapping_for_robot
    from irsp.server import sandbox
    mp = mapping_for_robot(rid)
    # identity: idle proxies and parked object slots do not change the robot (sparse Jacobian)
    plain = R.build_sim(R.robot_manifest()["mjcf_entry"], R.DEFAULT_ACTUATOR)
    plain.model.opt.jacobian = mujoco.mjtJacobian.mjJAC_SPARSE
    prox = R.build_sim(R.robot_manifest()["mjcf_entry"], R.DEFAULT_ACTUATOR, proxies=mp)
    ra, rb = R.Robot(plain, R.DEFAULT_POLICY), R.Robot(prox, R.DEFAULT_POLICY)
    bank = ProxyBank(prox.model, prox.data, mp, 0.02, R.DECIMATION)
    for r in (ra, rb):
        r.reset(); r.set_command(WALK[rid], 0, 0)
    for _ in range(100):
        for r, bk in ((ra, None), (rb, bank)):
            r.policy_step()
            if bk is not None:
                bk.set_targets([None] * bk.n)
            for j in range(R.DECIMATION):
                if bk is not None:
                    bk.before_substep(j)
                r.physics_step()
    nq = plain.model.nq
    assert np.array_equal(plain.data.qpos, prox.data.qpos[:nq]), f"{rid}: idle proxies changed the robot"
    # a live session (standing), a controller press into the trunk side, ceiling respected, bit-for-bit replay
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    s = sandbox.SandboxSession([R.DEFAULT_POLICY])
    assert s.robot_model_id == rid
    s.on_message({"type": "command", "forward_mps": 0.0, "yaw_rate_radps": 0.0})
    for _ in range(20):
        s.step()
    rob = s.robots[0]
    trunk = rob.sim.data.xpos[rob.duck.trunk].copy()
    start = trunk + np.array([0.0, -0.5, 0.0])
    pose = lambda p: {"position_m": [float(x) for x in p], "orientation_wxyz": [1.0, 0.0, 0.0, 0.0]}
    peak = []
    for n in range(80):
        p = start + [0, min(0.6, n * 0.02 * 0.4), 0]
        samp = {"schema_version": "1.0.0", "session_id": s.session_id, "seq": n + 1, "t_xr_ms": 1000.0 + n * 16.7,
                "calibration_id": "0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e02", "source_device": "desktop_emulator",
                "head": {"tracking": "tracked", "pose": pose([1.0, 0, 1.5])}, "left": {"mode": "none"},
                "right": {"mode": "controller", "controller": {"tracking": "tracked", "grip": pose(p), "aim": pose(p), "buttons": [0.0, 0.0], "axes": [0.0] * 4}},
                "consent": {"capture": False}}
        s.on_message({"type": "xr_input", "sample": samp})
        s.step()
        peak.append(float(np.linalg.norm(rob.bank.contact_force[3])))
    roll = np.convolve(peak, np.ones(5) / 5, mode="valid")
    assert max(peak) > 1.0, f"{rid}: the press never touched the robot"
    assert roll.max() <= mp["coupling"]["max_force_n"] * 1.05
    rec = s.save()
    assert sandbox.replay_session(rec["session_id"])["identical"]
