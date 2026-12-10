"""M-01 spike: run every feasibility check and write results/m01_results.json.

    uv run python spikes/m01_microduck_cpu/run_m01.py

Checks map to MILESTONES.md M-01 acceptance criteria A-1..A-7 plus a first push sweep (input to M-03).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import multiprocessing as mp
import os
import platform
import sys
import time
from importlib import metadata
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import duck as D  # noqa: E402

EVAL_SCENE = "scene_backlash.xml"   # the variant the walking policies were trained on ("...-Rough-Backlash-...")
RESULTS = HERE / "results"


def yaw_of(q):
    return float(np.arctan2(2 * (q[0] * q[3] + q[1] * q[2]), 1 - 2 * (q[2] ** 2 + q[3] ** 2)))


# ---------------------------------------------------------------- A-1 model facts
def model_facts(scene: str) -> dict:
    sim = D.build_sim(scene, "bam")
    m = sim.model
    coll = {}
    for g in range(m.ngeom):
        if m.geom_contype[g] or m.geom_conaffinity[g]:
            b = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g])
            coll.setdefault(b, []).append([int(m.geom_contype[g]), int(m.geom_conaffinity[g])])
    return {
        "scene": scene, "nbody": m.nbody, "njnt": m.njnt, "nu": m.nu,
        "total_mass_kg": round(float(m.body_mass.sum()), 4),
        "timestep_s": m.opt.timestep, "integrator": int(m.opt.integrator),
        "actuated_joints": [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, m.actuator_trnid[i, 0]) for i in range(m.nu)],
        "passive_joints": [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, j) for j in range(m.njnt)
                           if mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, j) not in D.JOINTS
                           and m.jnt_type[j] != mujoco.mjtJoint.mjJNT_FREE],
        "sensors": [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_SENSOR, s) for s in range(m.nsensor)],
        "keyframes": [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_KEY, k) for k in range(m.nkey)],
        "collision_geoms_by_body_[contype,conaffinity]": coll,
    }


# ---------------------------------------------------------------- A-3 adapter vs upstream reference
def adapter_vs_reference(steps: int = 500) -> dict:
    spec = importlib.util.spec_from_file_location("upstream_infer", str(D.UPSTREAM / "microduck_rl/scripts/infer_policy.py"))
    up = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(up)
    with contextlib.redirect_stdout(io.StringIO()):
        bm = up.load_bam_model(up.BAM_KP_FW, D.BAM_VIN, None)
        model, data, bctrl, _ = up.load_mujoco_with_bam(str(D.MODEL_DIR / EVAL_SCENE), bm, D.TIMESTEP,
                                                         D.BAM_VIN_DROP_GAIN, up.BAM_VIN_MIN)
        ref = up.PolicyInference(model, data, walking_onnx_path=str(D.POLICIES["velstand"]), bam_ctrl=bctrl,
                                 use_projected_gravity=True, new_cmd_obs=True)
    dk = D.Duck(D.Sim(model, data, bctrl, EVAL_SCENE, "bam (upstream builder)"), "velstand")
    dk.reset()
    ref.last_action[:] = 0
    ref.vel_cmd = np.array([0.2, 0.0, 0.0], dtype=np.float32)
    ref._update_command()
    dk.set_command(0.2, 0.0, 0.0)
    max_do = max_da = 0.0
    for _ in range(steps):
        o_ref = ref.get_observations()
        a_ref = ref.infer()
        o_us = dk.observation()
        a_us = dk.infer(o_us)
        dk.last_action = a_us
        max_do = max(max_do, float(np.abs(o_ref - o_us).max()))
        max_da = max(max_da, float(np.abs(a_ref - a_us).max()))
        ref.apply_action(a_ref)
        for _ in range(D.DECIMATION):
            bctrl.update()
            mujoco.mj_step(model, data)
    # builder equivalence: our build_sim vs upstream builder, same closed loop, same final digest?
    digests = {}
    for name in ("ours", "upstream"):
        if name == "ours":
            sim = D.build_sim(EVAL_SCENE, "bam")
        else:
            with contextlib.redirect_stdout(io.StringIO()):
                bm = up.load_bam_model(up.BAM_KP_FW, D.BAM_VIN, None)
                mm, dd, cc, _ = up.load_mujoco_with_bam(str(D.MODEL_DIR / EVAL_SCENE), bm, D.TIMESTEP,
                                                        D.BAM_VIN_DROP_GAIN, up.BAM_VIN_MIN)
            sim = D.Sim(mm, dd, cc, EVAL_SCENE, "upstream")
        d2 = D.Duck(sim, "velstand")
        d2.reset()
        d2.set_command(0.2, 0, 0)
        for _ in range(250):
            d2.control_step()
        digests[name] = d2.state_digest()
    return {"control_steps": steps, "max_abs_obs_diff": max_do, "max_abs_action_diff": max_da,
            "pass_threshold": 1e-5, "pass": max_da <= 1e-5,
            "builder_final_digest_ours": digests["ours"], "builder_final_digest_upstream": digests["upstream"],
            "builder_equivalent": digests["ours"] == digests["upstream"]}


# ---------------------------------------------------------------- A-2 / A-7 walking, with and without BAM
def walk(policy: str, actuator: str, cmd=(0.2, 0.0, 0.0), secs: float = 20.0, scene: str = EVAL_SCENE) -> dict:
    sim = D.build_sim(scene, actuator)
    dk = D.Duck(sim, policy)
    dk.reset()
    dk.set_command(*cmd)
    a = dk.root_qpos
    log, fell_at, max_tilt, min_z = [], None, 0.0, 9.0
    t0 = time.perf_counter()
    for _ in range(int(secs * 50)):
        dk.control_step()
        q = sim.data.qpos
        log.append((sim.data.time, q[a], q[a + 1], yaw_of(q[a + 3:a + 7])))
        max_tilt, min_z = max(max_tilt, dk.tilt()), min(min_z, dk.base_height())
        if fell_at is None and dk.fallen_now():
            fell_at = round(float(sim.data.time), 3)
    wall = time.perf_counter() - t0
    L = np.array(log)
    w = L[:, 0] >= secs - 6.0
    vx, vy = np.polyfit(L[w, 0], L[w, 1], 1)[0], np.polyfit(L[w, 0], L[w, 2], 1)[0]
    h = float(np.unwrap(L[w, 3]).mean())
    return {"policy": policy, "actuator": actuator, "scene": scene, "command": list(cmd), "sim_s": secs,
            "fell": fell_at is not None, "fell_at_s": fell_at,
            "max_tilt_deg": round(float(np.degrees(max_tilt)), 2), "min_base_z_m": round(min_z, 4),
            "steady_forward_mps": round(float(np.cos(h) * vx + np.sin(h) * vy), 4),
            "steady_lateral_mps": round(float(-np.sin(h) * vx + np.cos(h) * vy), 4),
            "steady_yaw_rate_radps": round(float(np.polyfit(L[w, 0], np.unwrap(L[w, 3]), 1)[0]), 4),
            "distance_m": round(float(np.hypot(L[-1, 1] - L[0, 1], L[-1, 2] - L[0, 2])), 3),
            "wall_s": round(wall, 3), "real_time_factor": round(secs / wall, 1)}


# ---------------------------------------------------------------- A-4 determinism (runs in separate processes)
def _digest_job(_):
    sim = D.build_sim(EVAL_SCENE, "bam")
    dk = D.Duck(sim, "velstand")
    dk.reset()
    dk.set_command(0.2, 0, 0)
    for k in range(1000):
        dk.control_step(np.array([0, 3.0, 0, 0, 0, 0]) if 150 <= k < 160 else None)
    return dk.state_digest()


# ---------------------------------------------------------------- push sweep (first envelope signal for M-03)
def _push_job(args):
    magnitude, side, seed = args
    rng = np.random.default_rng(seed)
    sim = D.build_sim(EVAL_SCENE, "bam")
    dk = D.Duck(sim, "velstand")
    dk.reset(yaw=float(rng.uniform(-np.pi, np.pi)))
    dk.set_command(0.2, 0, 0)
    start = int(round(rng.uniform(2.5, 3.5) * 50))       # gait phase varies with the seed
    dur = 10                                              # 0.2 s at 50 Hz
    fell_at = None
    for k in range(int(6.0 * 50)):
        f = None
        if start <= k < start + dur:
            R = sim.data.xmat[dk.trunk].reshape(3, 3)
            heading = np.arctan2(R[1, 0], R[0, 0])                       # body x axis projected on the floor
            left = np.array([-np.sin(heading), np.cos(heading), 0.0])     # robot-heading left
            f = np.concatenate([side * magnitude * left, np.zeros(3)])
        dk.control_step(f)
        if fell_at is None and dk.fallen_now():
            fell_at = float(sim.data.time)
            break
    return magnitude, side, seed, fell_at is not None


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round(c - h, 3), round(c + h, 3))


def main() -> int:
    RESULTS.mkdir(exist_ok=True)
    out = {"run_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "environment": {"os": platform.platform(), "cpu": platform.processor() or platform.machine(),
                           "cpu_count": os.cpu_count(), "python": platform.python_version(),
                           "mujoco": mujoco.__version__, "onnxruntime": metadata.version("onnxruntime"),
                           "numpy": np.__version__, "bam": metadata.version("better-actuator-models")},
           "eval_scene": EVAL_SCENE}
    print("A-1 model facts ...")
    out["A1_model_facts"] = [model_facts(s) for s in ("scene.xml", "scene_walk.xml", EVAL_SCENE)]
    print("A-3 adapter vs upstream reference ...")
    out["A3_adapter_vs_reference"] = adapter_vs_reference()
    print("A-2 / A-7 walking ...")
    out["A2_A7_walking"] = [walk(p, act) for p in ("velstand", "velstand_665ae4eb", "alpha_walking")
                            for act in ("bam", "native")]
    out["A2_standing_zero_command"] = walk("velstand", "bam", cmd=(0.0, 0.0, 0.0))
    out["A2_plain_scene_for_comparison"] = walk("velstand", "bam", scene="scene.xml")
    print("A-4 determinism across processes ...")
    with mp.get_context("spawn").Pool(2) as pool:
        d = pool.map(_digest_job, range(2))
    out["A4_determinism"] = {"digest_process_1": d[0], "digest_process_2": d[1], "identical": d[0] == d[1],
                             "note": "20 s walk with a 3 N lateral pulse, two separate processes"}
    print("Push sweep on worker processes ...")
    mags = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15]
    jobs = [(m, s, seed) for m in mags for s in (+1, -1) for seed in range(16)]
    workers = min(12, os.cpu_count() or 1)
    t0 = time.perf_counter()
    with mp.get_context("spawn").Pool(workers) as pool:
        res = pool.map(_push_job, jobs, chunksize=4)
    wall = time.perf_counter() - t0
    sweep = []
    for m in mags:
        for s, name in ((+1, "from_right_pushing_left"), (-1, "from_left_pushing_right")):
            fells = [r[3] for r in res if r[0] == m and r[1] == s]
            k = int(sum(fells))
            sweep.append({"force_n": m, "direction": name, "duration_s": 0.2, "impulse_n_s": round(0.2 * m, 2),
                          "trials": len(fells), "falls": k, "fall_rate": round(k / len(fells), 3),
                          "wilson95": wilson(k, len(fells))})
    out["push_sweep"] = {"policy": "velstand", "command": [0.2, 0, 0], "episode_s": 6.0,
                         "push": "world-frame force at trunk CoM, horizontal, perpendicular to heading, 0.2 s, start 2.5-3.5 s",
                         "seeds_vary": ["initial yaw", "push start time (gait phase)"],
                         "rollouts": len(jobs), "workers": workers, "wall_s": round(wall, 2),
                         "rollouts_per_s": round(len(jobs) / wall, 1), "results": sweep}
    (RESULTS / "m01_results.json").write_text(json.dumps(out, indent=2))
    print(f"wrote {RESULTS / 'm01_results.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
