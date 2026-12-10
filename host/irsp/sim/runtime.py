"""Fixed-step simulation runtime for one trial (REQ-PHY-*).

One authoritative MuJoCo model per trial; every external influence takes effect at a physics-step boundary
and is journalled with its sim_step; the final-state digest makes re-execution checkable (ADR-0003, ADR-0008).
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

import mujoco
import numpy as np

from ..evaluation.detector import Detector, DetectorProfile
from ..robots import microduck as robot
from ..scenario import Plan


def uuid7() -> str:
    """Time-ordered UUIDv7 (CONVENTIONS §4)."""
    ms = int(time.time() * 1000)
    rnd = int.from_bytes(uuid.uuid4().bytes[:10], "big")
    v = (ms & ((1 << 48) - 1)) << 80 | (0x7 << 76) | ((rnd >> 62) & 0xFFF) << 64 | (0b10 << 62) | (rnd & ((1 << 62) - 1))
    return str(uuid.UUID(int=v))


@dataclass
class TrialResult:
    outcome: dict
    final_state_digest: str
    steps_executed: int
    journal: list[dict]
    trace: dict
    wall_s: float
    scripted_count: int
    disturbance_peak_n: float = 0.0
    body_names: list[str] = field(default_factory=list)


def _apply_payload(m: mujoco.MjModel, body: int, mass: float, offset: np.ndarray) -> None:
    """Add a point mass rigidly to a body: update mass, centre of mass and (diagonal) inertia."""
    m0, c0 = float(m.body_mass[body]), m.body_ipos[body].copy()
    mt = m0 + mass
    c = (m0 * c0 + mass * offset) / mt
    I = m.body_inertia[body].copy()
    d0, d1 = c0 - c, offset - c
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        I[i] += m0 * (d0[j] ** 2 + d0[k] ** 2) + mass * (d1[j] ** 2 + d1[k] ** 2)
    m.body_mass[body], m.body_ipos[body], m.body_inertia[body] = mt, c, I


def run_trial(plan: Plan, actuator: str | None = None, record_trace: bool = True, frame_cb=None) -> TrialResult:
    """frame_cb(sim, duck, k, force_world_n, status) is called after every control step (used for video export)."""
    from ..robots import registry
    robot = registry.get(plan.spec["robot"]["robot_model_id"])
    actuator = actuator or robot.DEFAULT_ACTUATOR
    t_wall = time.perf_counter()
    man = robot.robot_manifest()
    terrain_geoms, terrain_patches = [], []
    if plan.spec["environment"].get("terrain"):
        from .terrain import layout
        terrain_geoms, terrain_patches = layout(plan.spec["environment"]["terrain"], np.zeros(2), plan.initial_yaw)
    scen_objects = plan.spec["environment"].get("objects") or []
    sim = robot.build_sim(man["mjcf_entry"], actuator, terrain=terrain_geoms, objects=scen_objects or None)
    m, d = sim.model, sim.data
    obj_geom = {mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, f"sobj:{o['id']}:geom"): o["id"] for o in scen_objects}
    obj_bodies = {int(m.geom_bodyid[g]) for g in obj_geom}
    robot_body = np.array([b != 0 and b not in obj_bodies for b in range(m.nbody)])
    obj_contact: dict[str, dict] = {}
    f6 = np.zeros(6)

    def obj_contacts(step: int) -> None:
        """Object-to-robot contact episodes (solver contact force; scripted objects move only under physics)."""
        seen: dict[str, tuple[float, str]] = {}
        for i in range(d.ncon):
            c = d.contact[i]
            g1, g2 = int(c.geom1), int(c.geom2)
            if g1 in obj_geom and robot_body[m.geom_bodyid[g2]]:
                oid, rg = obj_geom[g1], g2
            elif g2 in obj_geom and robot_body[m.geom_bodyid[g1]]:
                oid, rg = obj_geom[g2], g1
            else:
                continue
            mujoco.mj_contactForce(m, d, i, f6)
            prev = seen.get(oid, (0.0, ""))
            seen[oid] = (prev[0] + float(np.linalg.norm(f6[:3])), mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, int(m.geom_bodyid[rg])) or "?")
        for oid, (fn, body) in seen.items():
            ep = obj_contact.get(oid)
            if ep is None:
                ep = obj_contact[oid] = {"peak": 0.0, "impulse": 0.0, "last": step, "bodies": set()}
                log(step, "object_contact_begin", object_id=oid, body=body)
            ep["peak"], ep["impulse"], ep["last"] = max(ep["peak"], fn), ep["impulse"] + fn * dt, step
            ep["bodies"].add(body)
        for oid in [o for o in obj_contact if o not in seen and step - obj_contact[o]["last"] > 20]:
            close_contact(oid, step)

    def close_contact(oid: str, step: int) -> None:
        ep = obj_contact.pop(oid)
        log(step, "object_contact_end", object_id=oid, peak_force_n=round(ep["peak"], 3), impulse_n_s=round(ep["impulse"], 4),
            bodies=sorted(ep["bodies"]), method="solver_contact_force")
    duck = robot.Robot(sim, plan.policy_id)
    dt = m.opt.timestep
    dec = robot.DECIMATION
    journal: list[dict] = []

    def log(step: int, etype: str, **kw):
        journal.append({"sim_step": step, "sim_time_s": round(step * dt, 6), "type": etype, **kw})

    # --- environment at t = 0 -------------------------------------------------------------------
    m.opt.gravity[:] = plan.gravity
    for g in sim.foot_geoms:
        m.geom_friction[g, 0] = plan.ground_mu
    for ev in plan.events:
        if ev.kind == "payload":
            off = np.array(ev.params.get("offset_body_m", [0.0, 0.0, 0.0]), dtype=float)
            _apply_payload(m, duck.trunk, ev.params["mass_kg"], off)
    mujoco.mj_setConst(m, d)
    duck.reset(yaw=plan.initial_yaw)
    duck.set_command(*plan.command)
    log(0, "run_start", seed=plan.seed, policy_id=plan.policy_id, spec_digest=plan.spec_digest, terrain=terrain_geoms,
        initial_yaw_rad=plan.initial_yaw, ground_mu=plan.ground_mu, gravity_mps2=[float(x) for x in plan.gravity])
    for ev in plan.events:
        if ev.kind == "payload":
            log(0, "perturbation_begin", perturbation_id=ev.pid, kind="payload", mass_kg=ev.params["mass_kg"])

    noise_rng = np.random.default_rng([plan.seed, 1])        # separate stream: noise never shifts other draws
    noise: list[tuple[slice, float, float]] = []
    imu_rot: list[np.ndarray] = []                     # rotation applied to the projected-gravity channel
    enc_offset = np.zeros(robot.NUM_ACTIONS, dtype=np.float32)

    def obs_hook(obs: np.ndarray) -> np.ndarray:
        if imu_rot:
            g = robot.OBS_SLICES["projected_gravity"]
            obs[g] = (imu_rot[0] @ obs[g].astype(np.float64)).astype(np.float32)
        if enc_offset.any():
            obs[robot.OBS_SLICES["joint_pos"]] += enc_offset
        for sl, std, bias in noise:
            obs[sl] += (noise_rng.normal(0.0, std, sl.stop - sl.start) if std > 0 else 0.0) + bias
        return obs

    # ice patches: rectangles in the start-heading frame, resolved to world at t = 0
    start_xy, yaw0 = duck.base_pos()[:2].copy(), plan.initial_yaw
    c0, s0 = np.cos(yaw0), np.sin(yaw0)
    patches = []
    for ev in plan.events + [type("E", (), {"kind": "ice_patch", "pid": f"terrain-patch-{i}", "params": tp})() for i, tp in enumerate(terrain_patches)]:
        if ev.kind == "ice_patch":
            cx, cy = ev.params["center_m"]
            patches.append((start_xy + np.array([c0 * cx - s0 * cy, s0 * cx + c0 * cy]), ev.params["size_m"][0] / 2,
                            ev.params["size_m"][1] / 2, float(ev.params["friction_mu"])))
            log(0, "perturbation_begin", perturbation_id=ev.pid, kind="ice_patch", center_world_m=[round(float(x), 4) for x in patches[-1][0]],
                size_m=ev.params["size_m"], friction_mu=ev.params["friction_mu"], yaw_rad=round(float(yaw0), 6))
    ground_mu_now = [plan.ground_mu]

    def foot_friction() -> None:
        for g in sim.foot_geoms:
            mu = ground_mu_now[0]
            if patches:
                p = d.geom_xpos[g][:2]
                for ctr, hl, hw, pmu in patches:
                    rel = p - ctr
                    along, across = c0 * rel[0] + s0 * rel[1], -s0 * rel[0] + c0 * rel[1]
                    if abs(along) <= hl and abs(across) <= hw:
                        mu = pmu
                        break
            m.geom_friction[g, 0] = mu

    prof = DetectorProfile.from_manifest(man["fall_detector"])
    det = Detector(prof)
    active_force: dict[str, np.ndarray] = {}
    pulse_impulse: dict[str, float] = {}
    active_profile: dict[str, dict] = {}            # force_profile replays: {pid: {ev, heading, impulse}}
    peak = 0.0
    n_ctrl = plan.n_control_steps
    nb = m.nbody
    if record_trace:
        tr_t = np.zeros(n_ctrl, dtype=np.float32)
        tr_xpos = np.zeros((n_ctrl, nb, 3), dtype=np.float32)
        tr_xquat = np.zeros((n_ctrl, nb, 4), dtype=np.float32)
        tr_act = np.zeros((n_ctrl, robot.NUM_ACTIONS), dtype=np.float32)
        tr_status = np.zeros(n_ctrl, dtype=np.int8)
        tr_force = np.zeros((n_ctrl, 3), dtype=np.float32)
    status_code = {"stable": 0, "disturbed": 1, "fallen": 2}
    v_err, status_prev = [], det.status
    start_xy = duck.base_pos()[:2].copy()
    hc, hs = np.cos(plan.initial_yaw), np.sin(plan.initial_yaw)
    best_progress = 0.0
    steps = 0
    abort = None
    follow_events = [ev for ev in plan.events if ev.kind == "path_follow"]
    followers: dict = {}
    follow_done: set = set()
    max_cmd = robot.robot_manifest()["bounds_profile"]["max_command"]
    for k in range(n_ctrl):
        if follow_events:                              # path following (2026-12-05): command set once per control step
            from .. import motion as motion_mod
            s_ctrl = k * dec
            for ev in follow_events:
                if ev.start_step <= s_ctrl and ev.pid not in followers and ev.pid not in follow_done:
                    p = ev.params
                    bp = duck.base_pos()
                    followers[ev.pid] = {"F": motion_mod.Follower(p["kind"], p["segments"], p["loops"], float(bp[0]), float(bp[1]),
                                                                  float(duck.heading()), max_cmd, p["lookahead_m"]), "off": []}
                    log(s_ctrl, "perturbation_begin", perturbation_id=ev.pid, kind="path_follow", follower=p["follower"],
                        path_kind=p["kind"], start_xy=[round(float(bp[0]), 6), round(float(bp[1]), 6)], heading_rad=round(float(duck.heading()), 9))
            for pid, fo in list(followers.items()):
                bp = duck.base_pos()
                cmd = fo["F"].step(float(bp[0]), float(bp[1]), float(duck.heading()))
                duck.set_command(*cmd)
                if k % 5 == 0:
                    fo["off"].append(fo["F"].offset(float(bp[0]), float(bp[1])))
                if fo["F"].done:
                    log(s_ctrl, "perturbation_end", perturbation_id=pid, kind="path_follow", reason="arrived",
                        off_path_mean_m=round(sum(fo["off"]) / max(1, len(fo["off"])), 4), off_path_max_m=round(max(fo["off"], default=0.0), 4))
                    follow_done.add(pid)
                    del followers[pid]
        action = duck.policy_step()
        force_this_ctrl = False
        f_ctrl = np.zeros(3)
        for j in range(dec):
            s = k * dec + j
            for ev in plan.events:
                p = ev.params
                if ev.start_step == s:
                    if ev.kind == "force_pulse":
                        dvec = np.array(p["direction"], dtype=float)
                        dvec /= np.linalg.norm(dvec)
                        if p["direction_frame"] == "robot_heading":
                            h = duck.heading()
                            c, sn = np.cos(h), np.sin(h)
                            dvec = np.array([c * dvec[0] - sn * dvec[1], sn * dvec[0] + c * dvec[1], dvec[2]])
                        active_force[ev.pid] = dvec * p["magnitude_n"]
                        pulse_impulse[ev.pid] = 0.0
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="force_pulse",
                            body=p["body"], force_world_n=[round(float(x), 6) for x in active_force[ev.pid]],
                            label="SCRIPTED_EXACT")
                    elif ev.kind == "force_profile":
                        active_profile[ev.pid] = {"ev": ev, "heading": duck.heading() if p["direction_frame"] == "robot_heading" else 0.0,
                                                  "impulse": 0.0, "per": int(round(p["sample_period_s"] / dt))}
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="force_profile", body=p["body"],
                            n_samples=len(p["samples"]), sample_period_s=p["sample_period_s"], direction_frame=p["direction_frame"],
                            heading_rad=round(active_profile[ev.pid]["heading"], 9), origin=p["origin"],
                            label="REPLAY_OF_ESTIMATED_CONTACT")
                    elif ev.kind == "friction_change":
                        ground_mu_now[0] = p["friction_mu"]
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="friction_change", friction_mu=p["friction_mu"])
                    elif ev.kind == "joint_friction":
                        idx = range(robot.NUM_ACTIONS) if "all" in p.get("joints", ["all"]) else [robot.JOINTS.index(j) for j in p["joints"]]
                        for i in idx:
                            duck.friction_scale[i] = p["scale"]
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="joint_friction", scale=p["scale"])
                    elif ev.kind == "imu_bias":
                        r, pt = float(p["roll_rad"]), float(p["pitch_rad"])
                        Rx = np.array([[1, 0, 0], [0, np.cos(r), -np.sin(r)], [0, np.sin(r), np.cos(r)]])
                        Ry = np.array([[np.cos(pt), 0, np.sin(pt)], [0, 1, 0], [-np.sin(pt), 0, np.cos(pt)]])
                        imu_rot[:] = [Rx @ Ry]
                        duck.obs_hook = obs_hook
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="imu_bias", roll_rad=r, pitch_rad=pt)
                    elif ev.kind == "encoder_offset":
                        idx = range(robot.NUM_ACTIONS) if "all" in p["joints"] else [robot.JOINTS.index(j) for j in p["joints"]]
                        for i in idx:
                            enc_offset[i] = p["offset_rad"]
                        duck.obs_hook = obs_hook
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="encoder_offset", joints=p["joints"], offset_rad=p["offset_rad"])
                    elif ev.kind == "gravity_change":
                        m.opt.gravity[:] = p["gravity_mps2"]
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="gravity_change", gravity_mps2=p["gravity_mps2"])
                    elif ev.kind == "command_change":
                        cc = p["command"]
                        duck.set_command(cc["forward_mps"], cc["lateral_mps"], cc["yaw_rate_radps"])
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="command_change", command=cc)
                    elif ev.kind == "sensor_noise":
                        noise.append((robot.OBS_SLICES[p["channel"]], float(p["std"]), float(p.get("bias", 0.0))))
                        duck.obs_hook = obs_hook
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="sensor_noise", channel=p["channel"], std=p["std"], bias=p.get("bias", 0.0))
                    elif ev.kind == "actuator_scale":
                        idx = range(m.nu) if "all" in p["actuators"] else [robot.JOINTS.index(a) for a in p["actuators"]]
                        for i in idx:
                            duck.torque_scale[i] = p["strength_scale"]
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="actuator_scale", actuators=p["actuators"], strength_scale=p["strength_scale"])
                    elif ev.kind == "action_delay":
                        duck.action_delay_steps = int(p["delay_control_steps"])
                        log(s, "perturbation_begin", perturbation_id=ev.pid, kind="action_delay", delay_control_steps=duck.action_delay_steps)
                if ev.end_step is not None and ev.end_step == s:
                    if ev.kind == "force_pulse" and ev.pid in active_force:
                        log(s, "perturbation_end", perturbation_id=ev.pid, kind="force_pulse",
                            impulse_n_s=round(pulse_impulse[ev.pid], 6))
                        del active_force[ev.pid]
                    elif ev.kind == "force_profile" and ev.pid in active_profile:
                        log(s, "perturbation_end", perturbation_id=ev.pid, kind="force_profile",
                            impulse_n_s=round(active_profile[ev.pid]["impulse"], 6))
                        del active_profile[ev.pid]
                    elif ev.kind == "friction_change":
                        ground_mu_now[0] = plan.ground_mu
                        log(s, "perturbation_end", perturbation_id=ev.pid, kind="friction_change")
            total = np.zeros(3)
            torque = np.zeros(3)
            for pid, f in active_force.items():
                total += f
                pulse_impulse[pid] += float(np.linalg.norm(f)) * dt
            for pid, ap in active_profile.items():
                smp = ap["ev"].params["samples"][(s - ap["ev"].start_step) // ap["per"]]
                c, sn = np.cos(ap["heading"]), np.sin(ap["heading"])
                fl = smp["force_n"]
                fw = np.array([c * fl[0] - sn * fl[1], sn * fl[0] + c * fl[1], fl[2]], dtype=float)
                R = d.xmat[duck.trunk].reshape(3, 3)
                pt = d.xpos[duck.trunk] + R @ np.array(smp["point_body_m"], dtype=float)
                total += fw
                torque += np.cross(pt - d.xipos[duck.trunk], fw)       # xfrc_applied acts at the body's centre of mass
                ap["impulse"] += float(np.linalg.norm(fw)) * dt
            foot_friction()
            d.xfrc_applied[duck.trunk, :3] = total
            d.xfrc_applied[duck.trunk, 3:] = torque
            if active_force or (active_profile and float(np.linalg.norm(total)) > 0):
                force_this_ctrl = True
                f_ctrl = total
                peak = max(peak, float(np.linalg.norm(total)))
            duck.physics_step()
            steps += 1
            if obj_geom:
                obj_contacts(steps)
        d.xfrc_applied[duck.trunk, :] = 0.0
        t = (k + 1) * dec * dt
        finite = duck.state_finite()
        tilt, z = (duck.tilt(), duck.base_height()) if finite else (np.pi, 0.0)
        det.update(t, tilt, z, finite, force_this_ctrl, dec * dt)
        if det.status != status_prev:
            log(steps, "status_change", from_status=status_prev, to_status=det.status)
            status_prev = det.status
        if finite and det.status == "stable":
            v = d.qvel[duck.root_qvel:duck.root_qvel + 2]
            h = duck.heading()
            v_err.append(float(np.cos(h) * v[0] + np.sin(h) * v[1]) - float(duck.command[0]))
        if record_trace:
            tr_t[k] = t
            tr_xpos[k], tr_xquat[k] = d.xpos, d.xquat
            tr_act[k], tr_status[k], tr_force[k] = action, status_code[det.status], f_ctrl
        if finite:
            dxy = duck.base_pos()[:2] - start_xy
            best_progress = max(best_progress, float(hc * dxy[0] + hs * dxy[1]))
        if frame_cb is not None:
            frame_cb(sim, duck, k, f_ctrl, det.status)
        if not finite:
            abort = "non_finite_state"
            break
        if plan.stop_on_fall and det.status == "fallen":
            abort = "stopped_on_fall"
            break
    for pid in list(active_force):
        log(steps, "perturbation_end", perturbation_id=pid, kind="force_pulse", impulse_n_s=round(pulse_impulse[pid], 6), truncated=True)
    finite = duck.state_finite()
    upright = bool(finite and det.upright(duck.tilt(), duck.base_height()))
    ran_s = steps * dt
    outcome = {
        "status": "error" if abort == "non_finite_state" else ("stopped_on_fall" if abort else "completed"),
        "fell": det.knockdowns > 0,
        "knockdowns": det.knockdowns,
        "got_up": det.got_up,
        "time_down_s": round(det.time_down_s, 4),
        "upright_at_end": upright,
        "max_tilt_rad": round(det.max_tilt, 5),
        "min_base_height_m": round(det.min_height, 5),
        "survived_s": round(det.first_fall_t if det.first_fall_t is not None else ran_s, 4),
        "fall_detector_id": prof.detector_id,
    }
    if finite:
        dxy = duck.base_pos()[:2] - start_xy
        outcome["progress_m"] = round(float(hc * dxy[0] + hs * dxy[1]), 4)
    if plan.spec["environment"].get("terrain"):
        from .terrain import route_length
        L = route_length(plan.spec["environment"]["terrain"])
        outcome["route_length_m"] = round(L, 4)
        outcome["route_completed"] = bool(best_progress >= L)
    T = plan.duration_s
    if det.knockdowns:
        score = -1.0 + float(det.first_fall_t or 0.0) / T
    else:
        score = float(np.clip(1.0 - det.max_tilt / prof.max_tilt_rad, 0.0, 1.0))
    outcome["robustness_score"] = round(score, 4)
    if abort == "non_finite_state":
        outcome["abort_reason"] = "non-finite simulation state"
    if det.first_fall_t is not None:
        outcome["fall_sim_time_s"] = round(det.first_fall_t, 4)
        outcome["fall_cause"] = det.first_fall_cause
    if det.get_up_time_s is not None:
        outcome["get_up_time_s"] = round(det.get_up_time_s, 4)
    if det.recovery_times and det.knockdowns == 0:
        outcome["recovered"] = True
        outcome["recovery_time_s"] = round(det.recovery_times[0], 4)
    elif any(e.kind == "force_pulse" for e in plan.events) and det.knockdowns == 0 and det.status != "stable":
        outcome["recovered"] = False
    if v_err:
        outcome["velocity_tracking_rmse_mps"] = round(float(np.sqrt(np.mean(np.square(v_err)))), 4)
    for oid in list(obj_contact):
        close_contact(oid, steps)
    log(steps, "run_end", status=outcome["status"], final_status=det.status)
    trace = {}
    if record_trace:
        n = k + 1
        trace = {"t": tr_t[:n], "body_xpos": tr_xpos[:n], "body_xquat": tr_xquat[:n], "actions": tr_act[:n],
                 "status": tr_status[:n], "force_world_n": tr_force[:n]}
    return TrialResult(outcome=outcome, final_state_digest=duck.state_digest(), steps_executed=steps,
                       journal=journal, trace=trace, wall_s=time.perf_counter() - t_wall,
                       scripted_count=sum(1 for e in plan.events), disturbance_peak_n=peak,
                       body_names=[mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, i) or f"body{i}" for i in range(nb)])
