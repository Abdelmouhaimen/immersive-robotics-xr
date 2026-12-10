"""Scenario compiler: ScenarioSpec -> validated spec + executable Plan.

Three layers (ADR-0006, specs/scenario-engine): JSON Schema, robot bounds, semantics. Out-of-range values are
REJECTED with path, value and limit - never clamped (deliberate difference from Nemesis, dsl.py:463,469).
Only data reaches the simulator; nothing in a scenario is executed.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from . import __version__
from .contracts import ContractError, digest_doc, problems, problems_at
from .robots import microduck as robot          # default robot; per-spec lookups use robots.registry (M-21)
from .robots import registry

COMPILER_VERSION = f"irsp-scenario-compiler/{__version__}"
# Robot-specific limits not (yet) in RobotModel.bounds_profile - Nemesis-envelope equivalents (study 01 §2).
MAX_NOISE_STD = 0.3
MAX_BIAS = 0.3
MIN_STRENGTH = 0.3
MAX_ACTION_DELAY_STEPS = 2
MAX_DURATION_S = 120.0
MAX_IMU_BIAS_RAD = 0.08          # Nemesis envelope: IMU bias +-0.08 rad
MAX_ENCODER_OFFSET_RAD = 0.05    # Nemesis envelope: encoder offset +-0.05 rad
JOINT_FRICTION_RANGE = (1.0, 4.0)  # Nemesis envelope: joint friction x1-4
MAX_PATCH_DISTANCE_M = 6.0
SUPPORTED_PERTURBATIONS = {"force_pulse", "force_profile", "friction_change", "payload", "gravity_change", "command_change", "path_follow",
                           "sensor_noise", "actuator_scale", "action_delay", "ice_patch", "joint_friction",
                           "imu_bias", "encoder_offset"}


class ScenarioRejected(ValueError):
    def __init__(self, messages: list[dict]):
        self.messages = messages
        errs = [m for m in messages if m["severity"] == "error"]
        super().__init__("; ".join(f"{m['path']}: {m['message']}" for m in errs[:4]))


@dataclass
class Event:
    kind: str
    start_step: int                    # physics step at which it takes effect
    end_step: int | None               # exclusive; None = until end of run
    params: dict
    pid: str


@dataclass
class Plan:
    spec: dict
    spec_digest: str
    policy_id: str
    duration_s: float
    n_control_steps: int
    command: tuple[float, float, float]
    gravity: np.ndarray
    ground_mu: float
    events: list[Event] = field(default_factory=list)
    stop_on_fall: bool = False
    seed: int = 0
    initial_yaw: float = 0.0


def _msg(sev, code, path, message, limit=None, value=None):
    m = {"severity": sev, "code": code, "path": path, "message": message}
    if limit is not None:
        m["limit"] = float(limit)
    if value is not None:
        m["value"] = float(value)
    return m


def spec_digest(spec: dict) -> str:
    body = {k: v for k, v in spec.items() if k != "validation"}
    return digest_doc(body)


def validate_scenario(spec: dict) -> dict:
    """Return a copy of the spec with a compiler-written `validation` block, or raise ScenarioRejected."""
    spec = copy.deepcopy(spec)
    spec.pop("validation", None)                  # author-supplied validation is discarded
    msgs: list[dict] = []
    # layer 1: schema (perturbations re-checked against their own definition for specific messages)
    DEFS = {"force_pulse": "ForcePulse", "force_profile": "ForceProfile", "friction_change": "FrictionChange",
            "payload": "Payload", "gravity_change": "GravityChange", "command_change": "CommandChange",
            "sensor_noise": "SensorNoise", "actuator_scale": "ActuatorScale", "action_delay": "ActionDelay",
            "ice_patch": "IcePatch", "joint_friction": "JointFriction", "imu_bias": "ImuBias", "encoder_offset": "EncoderOffset",
            "path_follow": "PathFollow"}
    for path, message in problems(spec, "scenario"):
        parts = path.strip("/").split("/")
        if len(parts) == 2 and parts[0] == "perturbations" and "any of the given schemas" in message:
            pert = spec["perturbations"][int(parts[1])]
            d = DEFS.get(pert.get("type")) if isinstance(pert, dict) else None
            sub = problems_at(pert, "perturbation", d) if d else []
            if sub:
                for sp, sm in sub:
                    msgs.append(_msg("error", "schema", path + (sp if sp != "/" else ""), sm))
                continue
        msgs.append(_msg("error", "schema", path, message))
    if msgs:
        raise ScenarioRejected(msgs)
    r = spec["robot"]
    try:
        robot = registry.get(r["robot_model_id"])
        man = robot.robot_manifest()
    except (KeyError, FileNotFoundError, OSError):
        raise ScenarioRejected([_msg("error", "unknown_robot", "/robot/robot_model_id", f"robot {r['robot_model_id']!r} is not available "
                                     f"(known: {sorted(registry.MODULES)}; fetch with scripts/fetch_assets.py --robots)")])
    b = man["bounds_profile"]
    # layer 2/3: robot bounds and semantics
    policy_id = r.get("policy_id", getattr(robot, "DEFAULT_POLICY", "velstand"))
    try:
        robot.policy_manifest(policy_id)
        if registry.robot_of_policy(policy_id) != r["robot_model_id"]:
            msgs.append(_msg("error", "wrong_robot", "/robot/policy_id", f"policy {policy_id!r} drives {registry.robot_of_policy(policy_id)!r}, not {r['robot_model_id']!r}"))
    except FileNotFoundError:
        msgs.append(_msg("error", "unknown_policy", "/robot/policy_id", f"policy {policy_id!r} is not registered"))
    cmd = r.get("command", {"forward_mps": 0.0, "lateral_mps": 0.0, "yaw_rate_radps": 0.0})
    for k in ("forward_mps", "lateral_mps", "yaw_rate_radps"):
        lim = b["max_command"][k]
        if abs(cmd[k]) > lim:
            msgs.append(_msg("error", "out_of_bounds", f"/robot/command/{k}", f"|{k}| above this robot's limit", lim, cmd[k]))
    dur = spec["duration_s"]
    if dur > MAX_DURATION_S:
        msgs.append(_msg("error", "out_of_bounds", "/duration_s", "duration above the batch limit", MAX_DURATION_S, dur))
    env = spec["environment"]
    lo, hi = b["ground_friction_mu_range"]
    mu = env["ground"]["friction_mu"]
    if not lo <= mu <= hi:
        msgs.append(_msg("error", "out_of_bounds", "/environment/ground/friction_mu", f"friction outside [{lo}, {hi}]", hi if mu > hi else lo, mu))
    for k in ("slope_pitch_rad", "slope_roll_rad"):
        v = env["ground"].get(k, 0.0)
        if abs(v) > b["max_slope_rad"]:
            msgs.append(_msg("error", "out_of_bounds", f"/environment/ground/{k}", "slope above this robot's limit", b["max_slope_rad"], v))
    g = np.array(env.get("gravity_mps2", [0, 0, -9.81]), dtype=float)
    glo, ghi = b.get("gravity_magnitude_range_mps2", [1.0, 15.0])
    if not glo <= np.linalg.norm(g) <= ghi:
        msgs.append(_msg("error", "out_of_bounds", "/environment/gravity_mps2", f"gravity magnitude outside [{glo}, {ghi}]", None, float(np.linalg.norm(g))))
    if env.get("terrain"):
        from .sim.terrain import check as terrain_check
        for path, message, limit, value in terrain_check(env["terrain"]):
            msgs.append(_msg("error", "out_of_bounds" if limit is not None else "terrain", path, message, limit, value))
    if env.get("objects"):
        from .interaction.objects import OBJECT_LIMITS, check_object
        objs = env["objects"]
        if len(objs) > OBJECT_LIMITS["max_objects"]:
            msgs.append(_msg("error", "too_many", "/environment/objects", "too many objects", OBJECT_LIMITS["max_objects"], len(objs)))
        ids = [o.get("id") for o in objs]
        if len(set(ids)) != len(ids):
            msgs.append(_msg("error", "duplicate", "/environment/objects", "object ids must be unique"))
        for i, o in enumerate(objs):
            for why in check_object(o):
                msgs.append(_msg("error", "out_of_bounds", f"/environment/objects/{i}", why))
            if o.get("placement", {}).get("kind") != "world":
                msgs.append(_msg("error", "unsupported", f"/environment/objects/{i}/placement", "in-hand objects need the live bench and a tracked hand"))
            else:
                z = o["placement"]["pose"]["position_m"][2]
                if not 0.0 <= z <= 2.0:
                    msgs.append(_msg("error", "out_of_bounds", f"/environment/objects/{i}/placement/pose/position_m/2", "height must be 0-2 m", 2.0, z))
    if spec.get("embodied", {}).get("enabled"):
        msgs.append(_msg("error", "unsupported", "/embodied/enabled", "live embodied input is not available in batch evaluation"))
    rnd = spec.get("randomization", {})
    if "ground_friction_mu_range" in rnd:
        a, c = rnd["ground_friction_mu_range"]
        if not (lo <= a <= c <= hi):
            msgs.append(_msg("error", "out_of_bounds", "/randomization/ground_friction_mu_range", f"range must lie within [{lo}, {hi}] and be ordered"))
    pushes = 0
    for i, p in enumerate(spec.get("perturbations", [])):
        base = f"/perturbations/{i}"
        t = p["type"]
        if t not in SUPPORTED_PERTURBATIONS:
            msgs.append(_msg("error", "unsupported", f"{base}/type", f"{t} is not supported in this build"))
            continue
        start = p.get("start_s", 0.0)
        if start >= dur:
            msgs.append(_msg("error", "outside_run", f"{base}/start_s", "starts after the run ends", dur, start))
        if t == "force_pulse":
            pushes += 1
            if p["body"] not in man["collision"]["pushable_bodies"]:
                msgs.append(_msg("error", "unknown_body", f"{base}/body", f"body {p['body']!r} cannot be pushed; allowed: {man['collision']['pushable_bodies']}"))
            if p["magnitude_n"] > b["max_external_force_n"]:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/magnitude_n", "force above this robot's limit", b["max_external_force_n"], p["magnitude_n"]))
            imp = p["magnitude_n"] * p["duration_s"]
            if imp > b["max_impulse_n_s"]:
                msgs.append(_msg("error", "out_of_bounds", f"{base}", "impulse (force x duration) above this robot's limit", b["max_impulse_n_s"], imp))
            if np.linalg.norm(p["direction"]) < 1e-9:
                msgs.append(_msg("error", "zero_direction", f"{base}/direction", "direction must be non-zero"))
            if start + p["duration_s"] > dur:
                msgs.append(_msg("error", "outside_run", f"{base}/duration_s", "push extends past the end of the run", dur - start, p["duration_s"]))
        elif t == "force_profile":                      # a captured embodied push, replayed open-loop (ADR-0005)
            pushes += 1
            if p["body"] not in man["collision"]["pushable_bodies"]:
                msgs.append(_msg("error", "unknown_body", f"{base}/body", f"body {p['body']!r} cannot be pushed; allowed: {man['collision']['pushable_bodies']}"))
            per = float(p["sample_period_s"])
            sub = per / robot.TIMESTEP
            if abs(sub - round(sub)) > 1e-9 or round(sub) < 1:
                msgs.append(_msg("error", "bad_period", f"{base}/sample_period_s", f"sample period must be a whole number of physics steps ({robot.TIMESTEP} s)", None, per))
            mags = [float(np.linalg.norm(x["force_n"])) for x in p["samples"]]
            worst = int(np.argmax(mags))
            if mags[worst] > b["max_external_force_n"]:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/samples/{worst}/force_n", "force above this robot's limit", b["max_external_force_n"], round(mags[worst], 4)))
            imp = sum(mags) * per
            if imp > b["max_impulse_n_s"]:
                msgs.append(_msg("error", "out_of_bounds", f"{base}", "impulse (sum of |force| x period) above this robot's limit", b["max_impulse_n_s"], round(imp, 4)))
            if any(np.linalg.norm(x["point_body_m"]) > 0.3 for x in p["samples"]):
                msgs.append(_msg("error", "out_of_bounds", f"{base}/samples", "application point more than 0.3 m from the body frame", 0.3, None))
            if start + len(p["samples"]) * per > dur + 1e-9:
                msgs.append(_msg("error", "outside_run", f"{base}/samples", "profile extends past the end of the run", dur - start, len(p["samples"]) * per))
        elif t == "friction_change":
            if not lo <= p["friction_mu"] <= hi:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/friction_mu", f"friction outside [{lo}, {hi}]", None, p["friction_mu"]))
        elif t == "payload":
            if p["mass_kg"] > b["max_payload_kg"]:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/mass_kg", "payload above this robot's limit", b["max_payload_kg"], p["mass_kg"]))
            if p["body"] != robot.TRUNK:
                msgs.append(_msg("error", "unknown_body", f"{base}/body", f"payload can only be attached to {robot.TRUNK!r} in this build"))
        elif t == "gravity_change":
            gm = float(np.linalg.norm(p["gravity_mps2"]))
            if not glo <= gm <= ghi:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/gravity_mps2", f"gravity magnitude outside [{glo}, {ghi}]", None, gm))
        elif t == "command_change":
            for k in ("forward_mps", "lateral_mps", "yaw_rate_radps"):
                if abs(p["command"][k]) > b["max_command"][k]:
                    msgs.append(_msg("error", "out_of_bounds", f"{base}/command/{k}", "command above this robot's limit", b["max_command"][k], p["command"][k]))
        elif t == "path_follow":
            names = ("forward_mps", "lateral_mps", "yaw_rate_radps")
            for j, sg in enumerate(p["segments"]):
                for k, v in zip(names, sg["command"]):
                    if abs(v) > b["max_command"][k]:
                        msgs.append(_msg("error", "out_of_bounds", f"{base}/segments/{j}/command", f"{k} above this robot's limit", b["max_command"][k], v))
            if p["start_s"] >= dur:
                msgs.append(_msg("error", "outside_run", f"{base}/start_s", "path starts after the run ends", dur, p["start_s"]))
        elif t == "sensor_noise":
            if p["channel"] not in robot.OBS_SLICES or p["channel"] in ("actions", "command"):
                msgs.append(_msg("error", "unknown_channel", f"{base}/channel", f"channel must be one of base_ang_vel, projected_gravity, joint_pos, joint_vel"))
            if p["std"] > MAX_NOISE_STD:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/std", "noise std above limit", MAX_NOISE_STD, p["std"]))
            if abs(p.get("bias", 0.0)) > MAX_BIAS:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/bias", "bias above limit", MAX_BIAS, p.get("bias", 0.0)))
        elif t == "actuator_scale":
            if p["strength_scale"] < MIN_STRENGTH:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/strength_scale", "motor strength below limit", MIN_STRENGTH, p["strength_scale"]))
            unknown = [a for a in p["actuators"] if a not in robot.JOINTS and a != "all"]
            if unknown:
                msgs.append(_msg("error", "unknown_actuator", f"{base}/actuators", f"unknown actuators {unknown}; use joint names or 'all'"))
        elif t == "action_delay":
            if p["delay_control_steps"] > MAX_ACTION_DELAY_STEPS:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/delay_control_steps", "latency above limit (20 ms per step)", MAX_ACTION_DELAY_STEPS, p["delay_control_steps"]))
        elif t == "ice_patch":
            if not lo <= p["friction_mu"] <= hi:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/friction_mu", f"friction outside [{lo}, {hi}]", None, p["friction_mu"]))
            if float(np.hypot(*p["center_m"])) > MAX_PATCH_DISTANCE_M:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/center_m", "patch must be within 6 m of the start", MAX_PATCH_DISTANCE_M, float(np.hypot(*p["center_m"]))))
            if max(p["size_m"]) > 4.0:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/size_m", "patch larger than 4 m", 4.0, max(p["size_m"])))
        elif t == "joint_friction":
            a, c = JOINT_FRICTION_RANGE
            if not a <= p["scale"] <= c:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/scale", f"joint friction scale outside [{a}, {c}]", c if p["scale"] > c else a, p["scale"]))
            bad = [j for j in p.get("joints", ["all"]) if j != "all" and j not in robot.JOINTS]
            if bad:
                msgs.append(_msg("error", "unknown_joint", f"{base}/joints", f"unknown joints {bad}"))
        elif t == "imu_bias":
            for k in ("roll_rad", "pitch_rad"):
                if abs(p[k]) > MAX_IMU_BIAS_RAD:
                    msgs.append(_msg("error", "out_of_bounds", f"{base}/{k}", "orientation bias above limit", MAX_IMU_BIAS_RAD, p[k]))
        elif t == "encoder_offset":
            if abs(p["offset_rad"]) > MAX_ENCODER_OFFSET_RAD:
                msgs.append(_msg("error", "out_of_bounds", f"{base}/offset_rad", "encoder offset above limit", MAX_ENCODER_OFFSET_RAD, p["offset_rad"]))
            bad = [j for j in p["joints"] if j != "all" and j not in robot.JOINTS]
            if bad:
                msgs.append(_msg("error", "unknown_joint", f"{base}/joints", f"unknown joints {bad}"))
    terrain_like = sum(1 for p in spec.get("perturbations", []) if p["type"] == "ice_patch")
    if terrain_like > 2:
        msgs.append(_msg("error", "too_many", "/perturbations", "at most 2 low-friction patches per scenario", 2, terrain_like))
    if pushes > 2:
        msgs.append(_msg("error", "too_many", "/perturbations", "at most 2 pushes per scenario", 2, pushes))
    if any(m["severity"] == "error" for m in msgs):
        raise ScenarioRejected(msgs)
    spec["validation"] = {"status": "valid", "compiler_version": COMPILER_VERSION,
                          "bounds_profile_digest": digest_doc(b), "spec_digest": spec_digest(spec),
                          "messages": msgs}
    return spec


def load_scenario(path_or_doc: str | Path | dict) -> dict:
    doc = path_or_doc if isinstance(path_or_doc, dict) else json.loads(Path(path_or_doc).read_text(encoding="utf-8"))
    return validate_scenario(doc)


def _rot_gravity(g: np.ndarray, pitch: float, roll: float) -> np.ndarray:
    """Tilting gravity is how a slope is applied (as in Nemesis): rotate g about y (pitch) then x (roll)."""
    cp, sp, cr, sr = np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    return Rx @ Ry @ g


def compile_plan(spec: dict, seed: int) -> Plan:
    """Turn a VALIDATED spec and a seed into a deterministic plan. Seeds vary only declared randomisation."""
    if spec.get("validation", {}).get("status") != "valid":
        raise ValueError("compile_plan requires a validated scenario")
    robot = registry.get(spec["robot"]["robot_model_id"])
    rng = np.random.default_rng(seed)
    rnd = spec.get("randomization", {})
    yaw = float(rng.uniform(*rnd["initial_yaw_rad_range"])) if "initial_yaw_rad_range" in rnd else 0.0
    env = spec["environment"]
    mu = float(rng.uniform(*rnd["ground_friction_mu_range"])) if "ground_friction_mu_range" in rnd else env["ground"]["friction_mu"]
    jitter = float(rnd.get("perturbation_start_jitter_s", 0.0))
    g = _rot_gravity(np.array(env.get("gravity_mps2", [0, 0, -9.81]), dtype=float),
                     env["ground"].get("slope_pitch_rad", 0.0), env["ground"].get("slope_roll_rad", 0.0))
    dt = robot.TIMESTEP
    c = spec["robot"].get("command", {"forward_mps": 0.0, "lateral_mps": 0.0, "yaw_rate_radps": 0.0})
    events = []
    for p in spec.get("perturbations", []):
        start = p.get("start_s", 0.0)
        if jitter and p["type"] == "force_pulse":
            start = float(np.clip(start + rng.uniform(-jitter, jitter), 0.0, spec["duration_s"] - p["duration_s"]))
        s0 = int(round(start / dt))
        if p["type"] == "force_pulse":
            e = s0 + int(round(p["duration_s"] / dt))
        elif p["type"] == "force_profile":
            e = s0 + len(p["samples"]) * int(round(p["sample_period_s"] / dt))
        elif p["type"] == "friction_change" and "end_s" in p:
            e = int(round(p["end_s"] / dt))
        else:
            e = None
        events.append(Event(p["type"], s0, e, p, p["id"]))
    return Plan(spec=spec, spec_digest=spec["validation"]["spec_digest"],
                policy_id=spec["robot"].get("policy_id", getattr(robot, "DEFAULT_POLICY", "velstand")), duration_s=spec["duration_s"],
                n_control_steps=int(round(spec["duration_s"] / (dt * robot.DECIMATION))),
                command=(c["forward_mps"], c["lateral_mps"], c["yaw_rate_radps"]), gravity=g, ground_mu=mu,
                events=events, stop_on_fall=spec.get("outcome", {}).get("stop_on_fall", False),
                seed=seed, initial_yaw=yaw)
