"""Microduck robot adapter: model build (BAM actuators, as trained), observation, policy, action, measurements.

Behaviour reproduced from pollen-robotics/microduck_rl (Apache-2.0) @ 0daab16 and verified in spike M-01
(adapter actions match the upstream script within 4e-7; our scene builder is bitwise-equivalent).
Requirements: specs/robot-microduck/requirements.md.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Callable

import mujoco
import numpy as np
import onnxruntime as ort

from ..contracts import digest_file, validate
from ..paths import MANIFESTS, UPSTREAM

ROBOT_ID = "microduck"
REPO_DIR = UPSTREAM / "microduck_rl"
MODEL_DIR = REPO_DIR / "src" / "mjlab_microduck" / "robot" / "microduck"
EVAL_SCENE = "scene_backlash.xml"       # the variant the walking policies were trained on (M-01 finding 1)

JOINTS = ["left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
          "neck_pitch", "head_pitch", "head_yaw", "head_roll",
          "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle"]
# Training default pose (HOME_FRAME, microduck_constants.py).
DEFAULT_POSE = np.array([0.0, -0.0873, -0.4579, -0.0049, 0.4530,
                         0.3491, 0.3491, 0.0, 0.0,
                         0.0, 0.0873, 0.4579, 0.0049, -0.4530], dtype=np.float32)
FOOT_GEOMS = ("left_foot_collision", "right_foot_collision")
TRUNK = "trunk_base"
FREEJOINT = "trunk_base_freejoint"
SPAWN_Z = 0.125
TIMESTEP = 0.005
DECIMATION = 4
OBS_CHANNELS = [("base_ang_vel", 3, "rad/s"), ("projected_gravity", 3, "unit vector"),
                ("joint_pos", 14, "rad rel. default"), ("joint_vel", 14, "rad/s"),
                ("actions", 14, "policy output"), ("command", 13, "twist(3) head(4) body(6)")]
OBS_SLICES = {}
_i = 0
for _n, _d, _ in OBS_CHANNELS:
    OBS_SLICES[_n] = slice(_i, _i + _d)
    _i += _d

# BAM XL330 m6 settings used by upstream inference (training samples vin 6.5-8.2 V per env).
BAM = dict(kp_fw=200.0, vin=7.4, vin_drop_gain=0.1, vin_min=6.0,
           solref_friction=(-5.0e4, -2.0e2), solimp_friction=(0.99, 0.9999, 0.001, 0.5, 2.0))


# ------------------------------------------------------------------------------------- manifests
def robot_manifest_path() -> Path:
    return MANIFESTS / "microduck.robot.json"


@lru_cache(maxsize=1)
def robot_manifest() -> dict:
    doc = json.loads(robot_manifest_path().read_text(encoding="utf-8"))
    validate(doc, "robot-model")
    return doc


@lru_cache(maxsize=None)
def policy_manifest(policy_id: str) -> dict:
    from ..policies import manifest_path
    doc = json.loads(manifest_path(policy_id).read_text(encoding="utf-8"))
    validate(doc, "policy-artifact")
    return doc


def policy_file(policy_id: str) -> Path:
    man = policy_manifest(policy_id)
    if man["origin"]["kind"] == "trained_here":
        from ..policies import STORE
        return STORE / policy_id / "policy.onnx"
    return UPSTREAM / man["file"]


def verify_assets() -> str:
    """Check every robot asset against the manifest digest. Returns the model digest. Raises on mismatch."""
    man = robot_manifest()
    bad = []
    for a in man["assets"]:
        p = MODEL_DIR / a["path"]
        if not p.is_file() or digest_file(p) != a["digest"]:
            bad.append(a["path"])
    if bad:
        raise RuntimeError(f"robot assets missing or modified ({len(bad)}): {bad[:5]} - run scripts/fetch_assets.py")
    return man["model_digest"]


def verify_policy(policy_id: str) -> str:
    man = policy_manifest(policy_id)
    got = digest_file(policy_file(policy_id))
    if got != man["digest"]:
        raise RuntimeError(f"policy {policy_id}: digest {got} != manifest {man['digest']}")
    return got


# ------------------------------------------------------------------------------------- model build
@dataclass
class Sim:
    model: mujoco.MjModel
    data: mujoco.MjData
    bam: object | None
    scene: str
    foot_geoms: list[int] = field(default_factory=list)
    floor_geom: int = -1


def _configure(model: mujoco.MjModel, proxies: dict | None) -> None:
    if proxies is not None:
        from ..interaction.proxies import configure_model
        configure_model(model)


def build_sim(scene: str = EVAL_SCENE, actuator: str = "bam", feet_priority: bool = True, terrain: list[dict] | None = None,
              proxies: dict | None = None, objects: list[dict] | None = None) -> Sim:
    """Compile the scene. actuator='bam' (training configuration) or 'native' (MJCF position actuators).
    feet_priority: foot geoms get contact priority 1 so their friction governs foot-floor contacts, as in
    training (microduck_constants.py); identical behaviour while friction is unchanged (tested).
    proxies: a contact mapping; adds its push proxies as extra bodies (robot behaviour unchanged while parked, tested)."""
    spec = mujoco.MjSpec.from_file(str(MODEL_DIR / scene))
    for i, g in enumerate(terrain or []):          # static terrain boxes (scenario courses), world frame
        geom = spec.worldbody.add_geom()
        geom.name = f"terrain_{i}"
        geom.type = mujoco.mjtGeom.mjGEOM_BOX
        geom.size = g["size"]
        geom.pos = g["pos"]
        geom.quat = g["quat"]
        geom.rgba = [0.78, 0.74, 0.66, 1.0]
        geom.friction = [1.0, 0.005, 0.0001]
    if objects:                                     # scripted-run objects (M-09), appended after the robot
        from ..interaction.objects import add_scenario_objects
        add_scenario_objects(spec, objects)
    if proxies is not None:                         # embodied-push proxies (ADR-0005); appended after the robot
        from ..interaction.proxies import add_proxies
        add_proxies(spec, proxies)
        if "grasp" in proxies:                       # mappings >= 1.2.0: parked object pool (M-09), after the proxies.
            from ..interaction.objects import add_object_slots   # Older mappings rebuild exactly the model their sessions ran on.
            add_object_slots(spec)
    if feet_priority:
        for g in spec.geoms:
            if g.name in FOOT_GEOMS:
                g.priority = 1
    ctrl = None
    if actuator == "bam":
        from bam.model import load_model

        bm = load_model(motor_name="xl330", model="m6")
        bm.actuator.kp, bm.actuator.vin, bm.actuator.max_current = BAM["kp_fw"], BAM["vin"], None
        force_limit = bm.actuator.vin * bm.kt.value / bm.R.value
        joints = {j.name: j for j in spec.joints}
        names = []
        for act in spec.actuators:
            target = act.target if isinstance(act.target, str) else getattr(act.target, "name", str(act.target))
            if target.startswith("passive_"):
                continue
            act.set_to_motor()
            act.forcelimited, act.forcerange, act.ctrllimited = True, (-force_limit, force_limit), False
            act.gear = [1.0, 0, 0, 0, 0, 0]
            names.append(act.name)
            j = joints[target]
            j.damping, j.frictionloss = np.zeros((3, 1)), 0.0
            j.solref_friction, j.solimp_friction = BAM["solref_friction"], BAM["solimp_friction"]
        model = spec.compile()
        model.opt.timestep = TIMESTEP
        _configure(model, proxies)
        data = mujoco.MjData(model)
        from bam.mujoco import MujocoController

        ctrl = MujocoController(bm, names, model, data, vin_drop_gain=BAM["vin_drop_gain"], vin_min=BAM["vin_min"])
    elif actuator == "native":
        model = spec.compile()
        model.opt.timestep = TIMESTEP
        _configure(model, proxies)
        data = mujoco.MjData(model)
    else:
        raise ValueError(f"unknown actuator model {actuator!r}")
    feet = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, n) for n in FOOT_GEOMS]
    floor = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "floor")
    return Sim(model, data, ctrl, scene, feet, floor)


def _session(path: Path) -> ort.InferenceSession:
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1          # deterministic, and parallelism comes from worker processes
    so.inter_op_num_threads = 1
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    return ort.InferenceSession(str(path), sess_options=so, providers=["CPUExecutionProvider"])


# ------------------------------------------------------------------------------------- robot
class Microduck:
    """One simulated Microduck under one policy."""

    def __init__(self, sim: Sim, policy_id: str):
        self.sim, self.policy_id = sim, policy_id
        m = sim.model
        self.session = _session(policy_file(policy_id))
        self.in_name = self.session.get_inputs()[0].name
        self.out_name = self.session.get_outputs()[0].name
        jids = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n) for n in JOINTS]
        self.qpos_idx = np.array([m.jnt_qposadr[j] for j in jids])
        self.qvel_idx = np.array([m.jnt_dofadr[j] for j in jids])
        acts = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, m.actuator_trnid[i, 0]) for i in range(m.nu)]
        if [a for a in acts if not a.startswith("passive_")] != JOINTS:
            raise ValueError("actuator order differs from policy joint order")
        self.gyro_adr = m.sensor_adr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SENSOR, "imu_ang_vel")]
        self.trunk = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, TRUNK)
        fj = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, FREEJOINT)
        self.root_qpos, self.root_qvel = m.jnt_qposadr[fj], m.jnt_dofadr[fj]
        self.command = np.zeros(13, dtype=np.float32)
        self.last_action = np.zeros(14, dtype=np.float32)
        # hooks set by the runtime (perturbations); identity by default
        self.obs_hook: Callable[[np.ndarray], np.ndarray] | None = None
        self.torque_scale = np.ones(m.nu)
        self.friction_scale = np.ones(m.nu)          # scales the actuator model's joint friction (per actuated joint)
        self.action_delay_steps = 0
        self._action_queue: list[np.ndarray] = []

    def reset(self, x: float = 0.0, y: float = 0.0, yaw: float = 0.0) -> None:
        m, d = self.sim.model, self.sim.data
        mujoco.mj_resetData(m, d)
        a = self.root_qpos
        d.qpos[a:a + 3] = [x, y, SPAWN_Z]
        d.qpos[a + 3:a + 7] = [np.cos(yaw / 2), 0.0, 0.0, np.sin(yaw / 2)]
        d.qpos[self.qpos_idx] = DEFAULT_POSE
        if self.sim.bam is not None:
            self.sim.bam.reset(d.qpos)
        self._set_targets(DEFAULT_POSE)
        self.last_action[:] = 0.0
        self._action_queue = []
        mujoco.mj_forward(m, d)

    def set_command(self, vx: float = 0.0, vy: float = 0.0, wz: float = 0.0) -> None:
        self.command[:] = 0.0
        self.command[0:3] = (vx, vy, wz)

    def _set_targets(self, q: np.ndarray) -> None:
        if self.sim.bam is not None:
            self.sim.bam.q_target[:] = q
        else:
            self.sim.data.ctrl[:] = q

    def observation(self) -> np.ndarray:
        d = self.sim.data
        out = np.zeros(3)
        q = d.xquat[self.trunk]
        mujoco.mju_rotVecQuat(out, np.array([0.0, 0.0, -1.0]), np.array([q[0], -q[1], -q[2], -q[3]]))
        obs = np.concatenate([d.sensordata[self.gyro_adr:self.gyro_adr + 3], out,
                              d.qpos[self.qpos_idx] - DEFAULT_POSE, d.qvel[self.qvel_idx],
                              self.last_action, self.command]).astype(np.float32)
        return self.obs_hook(obs) if self.obs_hook is not None else obs

    def policy_step(self) -> np.ndarray:
        """Observe, infer and set joint targets (honouring an action delay). Returns the fresh action."""
        obs = self.observation()
        action = self.session.run([self.out_name], {self.in_name: obs.reshape(1, -1)})[0][0].astype(np.float32)
        self.last_action = action
        applied = action
        if self.action_delay_steps > 0:
            self._action_queue.append(action)
            applied = (self._action_queue.pop(0) if len(self._action_queue) > self.action_delay_steps
                       else np.zeros(14, dtype=np.float32))
        self._set_targets(DEFAULT_POSE + applied)
        return action

    def physics_step(self) -> None:
        if self.sim.bam is not None:
            self.sim.bam.update()
            if not np.all(self.torque_scale == 1.0):
                self.sim.data.ctrl[:] *= self.torque_scale
            if not np.all(self.friction_scale == 1.0):
                idx = self.sim.bam.dof_indexes
                self.sim.model.dof_frictionloss[idx] *= self.friction_scale
        mujoco.mj_step(self.sim.model, self.sim.data)

    # measurements -------------------------------------------------------------------------
    def tilt(self) -> float:
        zz = self.sim.data.xmat[self.trunk].reshape(3, 3)[2, 2]
        return float(np.arccos(np.clip(zz, -1.0, 1.0)))

    def heading(self) -> float:
        R = self.sim.data.xmat[self.trunk].reshape(3, 3)
        return float(np.arctan2(R[1, 0], R[0, 0]))

    def base_pos(self) -> np.ndarray:
        return self.sim.data.qpos[self.root_qpos:self.root_qpos + 3].copy()

    def base_height(self) -> float:
        return float(self.sim.data.qpos[self.root_qpos + 2])

    def state_finite(self) -> bool:
        d = self.sim.data
        return bool(np.isfinite(d.qpos).all() and np.isfinite(d.qvel).all())

    def state_digest(self) -> str:
        d = self.sim.data
        h = hashlib.sha256()
        for arr in (d.qpos, d.qvel, d.act, np.array([d.time])):
            h.update(np.ascontiguousarray(arr, dtype=np.float64).tobytes())
        return "sha256:" + h.hexdigest()


# ------------------------------------------------------------------------------------- manifest generation
def build_manifests() -> list[Path]:
    """(Re)generate assets/manifests/*.json from the fetched upstream files. Run after fetch_assets.py."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    sim = build_sim(EVAL_SCENE, "bam")
    m = sim.model
    files = sorted(p for p in MODEL_DIR.rglob("*") if p.is_file() and p.suffix.lower() in (".xml", ".stl", ".json"))
    assets = [{"path": p.relative_to(MODEL_DIR).as_posix(), "digest": digest_file(p)} for p in files]
    model_digest = "sha256:" + hashlib.sha256("".join(a["digest"] for a in assets).encode()).hexdigest()
    jids = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n) for n in JOINTS]
    duck = None
    robot = {
        "schema_version": "1.0.0",
        "robot_model_id": ROBOT_ID,
        "display_name": "Microduck (Pollen Robotics), simulated",
        "source": {"url": "https://github.com/pollen-robotics/microduck_rl", "revision": "0daab160d3fb1c2cbaba16a4a19052f36709dd9e",
                   "license_spdx": "Apache-2.0", "retrieved_at": now,
                   "notes": "MJCF and code Apache-2.0; STL meshes CC-BY-NC-SA-4.0 (see asset_licenses)"},
        "asset_licenses": [{"pattern": "assets/*.stl", "license_spdx": "CC-BY-NC-SA-4.0",
                            "obligations": "Attribute Pollen Robotics with a link to the source; non-commercial; share-alike for adaptations"}],
        "mjcf_entry": EVAL_SCENE,
        "assets": assets,
        "model_digest": model_digest,
        "local_modifications": [{"path": EVAL_SCENE, "reason": "At compile time (not on disk): actuators replaced by BAM XL330 torque motors as in training; foot geoms given contact priority 1 as in training"}],
        "actuation": {"model": "external_actuator_model", "library": "better-actuator-models 1.0.1 (Rhoban/bam @ 62bd8ce, Apache-2.0), XL330 m6, vin 7.4 V",
                      "matches_policy_training": "yes", "notes": "Training samples vin 6.5-8.2 V per env; inference uses 7.4 V like upstream's inference script"},
        "frames": {"root_body": TRUNK, "forward_axis": "+x", "up_axis": "+z"},
        "timing": {"physics_timestep_s": TIMESTEP, "control_decimation": DECIMATION},
        "joints": [{"name": n, "range_rad": [round(float(m.jnt_range[j, 0]), 4), round(float(m.jnt_range[j, 1]), 4)]} for n, j in zip(JOINTS, jids)],
        "actuators": [{"name": mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_ACTUATOR, i), "joint": JOINTS[i], "kind": "torque"} for i in range(m.nu)],
        "sensors": [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_SENSOR, s) for s in range(m.nsensor)],
        "reset_poses": {"default": {"source": "explicit_qpos"}, "stand": {"source": "mjcf_keyframe", "keyframe": "STAND"}},
        "physical": {"total_mass_kg": round(float(m.body_mass.sum()), 4), "nominal_base_height_m": 0.117,
                     "measured_from": "total mass from compiled model; base height = settled STAND height (upstream velstand cfg comment)"},
        "collision": {"pushable_bodies": [TRUNK], "foot_bodies": ["ankle_left", "ankle_right"],
                      "notes": "Evaluation variant has collision geoms on trunk, hips, legs, head (jaw_soft) and feet"},
        "bounds_profile": {"max_external_force_n": 15.0, "max_impulse_n_s": 3.0, "ground_friction_mu_range": [0.05, 1.5],
                           "max_payload_kg": 0.3, "max_slope_rad": 0.3, "gravity_magnitude_range_mps2": [1.0, 15.0],
                           "max_command": {"forward_mps": 0.4, "lateral_mps": 0.3, "yaw_rate_radps": 1.0},
                           "rationale": "PLACEHOLDERS (M-03). Force: M-01 sweep shows falls from 2 N and ~100 % at >= 4 N for 0.2 s, so 15 N spans well past fall-always. Command limits = upstream training ranges. Payload ~40 % of mass, by Nemesis's Go1 ratio."},
        "fall_detector": {"fall_detector_id": "microduck-default-v1", "max_tilt_rad": 0.6981, "min_base_height_m": 0.08,
                          "illegal_contact_bodies": [], "confirm_time_s": 0.1, "recovery_stable_time_s": 0.5,
                          "recovery_tilt_rad": 0.4363, "recovery_min_base_height_m": 0.09,
                          "threshold_source": "Tilt/height and recovery thresholds: upstream VelStand cfg (fallen z<0.08 or tilt>40 deg; recovered tilt<25 deg and z>0.09). Confirm and stable times: PLACEHOLDERS chosen in M-03. Illegal contact unused: the policy falls protectively and gets up (M-01)."},
    }
    validate(robot, "robot-model")
    out = [robot_manifest_path()]
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    out[0].write_text(json.dumps(robot, indent=2) + "\n")
    channels = [{"name": n, "dim": d, "unit": u} for n, d, u in OBS_CHANNELS]
    channels[2]["joint_order"] = JOINTS
    channels[3]["joint_order"] = JOINTS
    policies = [
        ("velstand", "policies/236d1835/velstand.onnx", "236d1835b03ac7b45d962efbf2fe3a6940206112",
         "Current default walk (stands at zero command, falls protectively and gets up); manifest: run j4i6yoq2 @ 1250"),
        ("velstand_665ae4eb", "policies/665ae4eb/velstand.onnx", "665ae4eb20bfe13bca1ef4ea6d4bb6b4a096e448",
         "Older velstand export (Hub v8, run 0045i2si @ 2749); bit-exact with the public training checkpoint; better yaw tracking"),
        ("alpha_walking", "policies/236d1835/alpha_walking.onnx", "236d1835b03ac7b45d962efbf2fe3a6940206112",
         "Earlier walking policy (run 441tzs6d @ 3750)"),
    ]
    for pid, rel, rev, note in policies:
        doc = {"schema_version": "1.0.0", "policy_id": pid, "display_name": note, "robot_model_id": ROBOT_ID,
               "format": "onnx", "file": rel, "digest": digest_file(UPSTREAM / rel),
               "origin": {"kind": "upstream_pretrained",
                          "source": {"url": "https://huggingface.co/pollen-robotics/microduck-policies", "revision": rev,
                                     "license_spdx": "Apache-2.0", "retrieved_at": now}},
               "control_hz": 50.0,
               "observation": {"total_dim": 61, "history_length": 1, "channels": channels, "normalizer": "embedded_in_model"},
               "action": {"dim": 14, "kind": "joint_position_offset", "joint_order": JOINTS, "scale": 1.0,
                          "default_joint_pos_rad": [float(x) for x in DEFAULT_POSE]},
               "io_verification": {"status": "MATCHES_UPSTREAM_REFERENCE",
                                   "evidence": ".sdd/changes/CHG-20261122-m01-microduck-cpu/evidence.md (A-3, velstand)"}}
        validate(doc, "policy-artifact")
        p = MANIFESTS / f"{pid}.policy.json"
        p.write_text(json.dumps(doc, indent=2) + "\n")
        out.append(p)
    robot_manifest.cache_clear()
    policy_manifest.cache_clear()
    return out


# ---- registry API (M-21): the same names every robot module exposes ------------------------------------------
Robot = Microduck
DEFAULT_ACTUATOR = "bam"
NUM_ACTIONS = len(JOINTS)
VISUAL_GROUP = 2
STAGE = {"kind": "bench", "distance_m": 0.55, "label": "on a table-height bench in front of you"}
PAIR_OFFSET = 0.25         # two robots side by side in the live bench: +/- this, metres
DEFAULT_POLICY = "velstand"
POLICY_IDS = ["velstand", "velstand_665ae4eb", "alpha_walking"]          # the upstream policies this robot ships with
AUTHOR_SCALE = ""          # the authors' default prompt already describes this robot
