"""Shared adapter for robots driven by a policy through Python PD torque (M-21): Unitree G1 and Go2 so far.

Each robot module (g1.py, go2.py) gives a LeggedSpec: model files at a pinned upstream revision, joint order of the
policy, default pose, PD gains, action scale, timing, observation builder, and its bounds and fall detector. This file
turns it into the same module-level API as robots/microduck.py (manifests, build_sim, a Robot class with reset /
policy_step / physics_step / measurements), so the evaluation kernel, the live bench and the web lab use any robot
the same way. Behaviour follows the authors' own MuJoCo deploy loops (see each module); nothing here is trained.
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
from .microduck import Sim


@dataclass
class LeggedSpec:
    robot_id: str
    display_name: str
    model_dir: Path                      # directory holding the MJCF entry and meshes (fetched, git-ignored)
    mjcf_entry: str
    source: dict                         # url, revision, license_spdx, notes
    asset_licenses: list[dict]
    timestep: float
    decimation: int
    joints: list[str]                    # policy joint order
    actuators: list[str]                 # actuator names in the same order
    default_q: np.ndarray
    kp: np.ndarray
    kd: np.ndarray
    action_scale: float
    trunk: str
    spawn_z: float
    foot_bodies: list[str]
    visual_group: int
    obs_channels: list[tuple[str, int, str]]
    obs_builder: Callable                # (robot) -> np.ndarray
    torque_limit: Callable | None = None # (tau, qd) -> clipped tau
    zero_joint_damping: bool = False
    recurrent: tuple[int, int] | None = None        # LSTM (layers, hidden) when the policy carries state
    bounds_profile: dict = field(default_factory=dict)
    fall_detector: dict = field(default_factory=dict)
    physical_note: str = ""
    collision: dict = field(default_factory=dict)
    stage: dict = field(default_factory=dict)       # how the headset places it: {"kind": "floor"|"bench", "distance_m"}
    author_scale: str = ""
    policies: dict = field(default_factory=dict)    # policy_id -> {file (rel. UPSTREAM), display_name, source, io_note}
    default_policy: str = ""

    @property
    def obs_slices(self) -> dict[str, slice]:
        out, i = {}, 0
        for name, n, _ in self.obs_channels:
            out[name] = slice(i, i + n)
            i += n
        return out

    # ---- manifests -----------------------------------------------------------------------------------------
    def manifest_path(self) -> Path:
        return MANIFESTS / f"{self.robot_id}.robot.json"

    def robot_manifest(self) -> dict:
        return _robot_manifest(self.robot_id, str(self.manifest_path()))

    def policy_manifest(self, policy_id: str) -> dict:
        from ..robots.microduck import policy_manifest
        return policy_manifest(policy_id)

    def policy_file(self, policy_id: str) -> Path:
        return UPSTREAM / self.policy_manifest(policy_id)["file"]

    def verify_assets(self) -> str:
        man = self.robot_manifest()
        bad = [a["path"] for a in man["assets"] if not (self.model_dir / a["path"]).is_file()
               or digest_file(self.model_dir / a["path"]) != a["digest"]]
        if bad:
            raise RuntimeError(f"{self.robot_id} assets missing or modified ({len(bad)}): {bad[:5]} - run scripts/fetch_assets.py --robots")
        return man["model_digest"]

    def verify_policy(self, policy_id: str) -> str:
        man = self.policy_manifest(policy_id)
        got = digest_file(self.policy_file(policy_id))
        if got != man["digest"]:
            raise RuntimeError(f"policy {policy_id}: digest {got} != manifest {man['digest']}")
        return got

    def build_manifests(self) -> list[Path]:
        """(Re)generate the robot and policy manifests from the fetched files (run after scripts/fetch_assets.py --robots)."""
        files = sorted(p for p in self.model_dir.rglob("*") if p.is_file() and p.suffix.lower() in (".xml", ".stl", ".obj", ".png"))
        assets = [{"path": p.relative_to(self.model_dir).as_posix(), "digest": digest_file(p)} for p in files]
        h = hashlib.sha256()
        for a in assets:
            h.update(f"{a['path']}={a['digest']}\n".encode())
        sim = self.build_sim()
        m = sim.model
        man = {
            "schema_version": "1.0.0", "robot_model_id": self.robot_id, "display_name": self.display_name,
            "source": {**self.source, "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
            "asset_licenses": self.asset_licenses, "mjcf_entry": self.mjcf_entry, "assets": assets,
            "model_digest": "sha256:" + h.hexdigest(),
            "local_modifications": [{"path": self.mjcf_entry, "reason": "At compile time (not on disk): timestep set to the policy's; "
                                     + ("hinge damping and friction loss zeroed, as in the authors' matched MuJoCo loop; " if self.zero_joint_damping else "")
                                     + "PD torque computed in Python each physics step, as in the authors' deploy loop"}],
            "actuation": {"model": "external_actuator_model", "library": "PD torque in Python (numpy), as in the authors' MuJoCo deploy loop", "matches_policy_training": "UNVERIFIED",
                          "notes": f"kp {self.kp.tolist()}, kd {self.kd.tolist()}, action scale {self.action_scale}; sim-to-sim from the authors' trainer"},
            "frames": {"root_body": self.trunk, "forward_axis": "+x", "up_axis": "+z"},
            "timing": {"physics_timestep_s": self.timestep, "control_decimation": self.decimation},
            "joints": [{"name": j, "range_rad": [round(float(x), 4) for x in m.jnt_range[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, j)]]} for j in self.joints],
            "actuators": [{"name": a, "joint": j, "kind": "torque"} for a, j in zip(self.actuators, self.joints)],
            "sensors": [], "reset_poses": {"default": {"source": "explicit_qpos"}},
            "physical": {"total_mass_kg": round(float(m.body_subtreemass[1]), 4), "nominal_base_height_m": self.spawn_z,
                         "measured_from": self.physical_note or "total mass from the compiled model"},
            "collision": self.collision, "bounds_profile": self.bounds_profile, "fall_detector": self.fall_detector,
        }
        validate(man, "robot-model")
        out = [self.manifest_path()]
        self.manifest_path().write_text(json.dumps(man, indent=2) + "\n")
        _robot_manifest.cache_clear()
        for pid, p in self.policies.items():
            f = UPSTREAM / p["file"]
            pm = {"schema_version": "1.0.0", "policy_id": pid, "display_name": p["display_name"], "robot_model_id": self.robot_id,
                  "format": "onnx", "file": p["file"], "digest": digest_file(f),
                  "origin": {"kind": "upstream_pretrained", "source": {**p["source"], "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}},
                  "control_hz": round(1.0 / (self.timestep * self.decimation), 3),
                  "observation": {"total_dim": sum(n for _, n, _ in self.obs_channels), "history_length": 1,
                                  "channels": [{"name": n, "dim": d, "unit": u} for n, d, u in self.obs_channels],
                                  "normalizer": "none"},
                  "action": {"dim": len(self.joints), "kind": "joint_position_offset", "joint_order": list(self.joints),
                             "scale": self.action_scale, "default_joint_pos_rad": [round(float(x), 4) for x in self.default_q]},
                  "io_verification": {"status": "UNVERIFIED", "evidence": p["io_note"]}}
            validate(pm, "policy-artifact")
            path = MANIFESTS / f"{pid}.policy.json"
            path.write_text(json.dumps(pm, indent=2) + "\n")
            out.append(path)
        return out

    # ---- model ------------------------------------------------------------------------------------------------
    def build_sim(self, scene: str | None = None, actuator: str = "pd", feet_priority: bool = True, terrain: list[dict] | None = None,
                  proxies: dict | None = None, objects: list[dict] | None = None) -> Sim:
        if actuator not in ("pd", "bam"):        # "bam" is the Microduck's name for its default; accepted here as the default
            raise ValueError(f"unknown actuator model {actuator!r}")
        spec = mujoco.MjSpec.from_file(str(self.model_dir / (scene or self.mjcf_entry)))
        spec.option.timestep = self.timestep
        if self.zero_joint_damping:
            for j in spec.joints:
                if j.type == mujoco.mjtJoint.mjJNT_HINGE:
                    j.damping[:] = 0.0
                    j.frictionloss = 0.0
        for i, g in enumerate(terrain or []):
            geom = spec.worldbody.add_geom()
            geom.name = f"terrain_{i}"
            geom.type = mujoco.mjtGeom.mjGEOM_BOX
            geom.size, geom.pos, geom.quat = g["size"], g["pos"], g["quat"]
            geom.rgba = [0.78, 0.74, 0.66, 1.0]
            geom.friction = [1.0, 0.005, 0.0001]
        if objects:
            from ..interaction.objects import add_scenario_objects
            add_scenario_objects(spec, objects)
        if proxies is not None:
            from ..interaction.proxies import add_proxies, measure_push_targets
            add_proxies(spec, proxies, targets=measure_push_targets(self.model_dir / (scene or self.mjcf_entry), self.timestep,
                                                                     self.visual_group, None))
            if "grasp" in proxies:
                from ..interaction.objects import add_object_slots
                add_object_slots(spec)
        model = spec.compile()
        model.opt.timestep = self.timestep
        if proxies is not None:
            from ..interaction.proxies import configure_model
            configure_model(model)
        data = mujoco.MjData(model)
        foot_b = {mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, b) for b in self.foot_bodies}
        feet = [g for g in range(model.ngeom) if model.geom_bodyid[g] in foot_b and (model.geom_contype[g] or model.geom_conaffinity[g])]
        floor = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, "floor")
        return Sim(model, data, None, scene or self.mjcf_entry, feet, floor)


@lru_cache(maxsize=None)
def _robot_manifest(robot_id: str, path: str) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    validate(doc, "robot-model")
    return doc


def _session(path: Path) -> ort.InferenceSession:
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1
    so.inter_op_num_threads = 1
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    return ort.InferenceSession(str(path), sess_options=so, providers=["CPUExecutionProvider"])


class LeggedRobot:
    """One simulated PD-controlled robot under one policy (same interface as robots.microduck.Microduck)."""
    spec: LeggedSpec

    def __init__(self, sim: Sim, policy_id: str):
        sp = self.spec
        self.sim, self.policy_id = sim, policy_id
        m = sim.model
        self.session = _session(sp.policy_file(policy_id))
        self.in_names = [i.name for i in self.session.get_inputs()]
        jids = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n) for n in sp.joints]
        if min(jids) < 0:
            raise ValueError(f"{sp.robot_id}: joint missing from the model")
        self.qpos_idx = np.array([m.jnt_qposadr[j] for j in jids])
        self.qvel_idx = np.array([m.jnt_dofadr[j] for j in jids])
        self.act_idx = np.array([mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_ACTUATOR, a) for a in sp.actuators])
        self.trunk = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, sp.trunk)
        fj = next(j for j in range(m.njnt) if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_FREE and m.jnt_bodyid[j] == self.trunk)
        self.root_qpos, self.root_qvel = m.jnt_qposadr[fj], m.jnt_dofadr[fj]
        n = len(sp.joints)
        self.command = np.zeros(3, dtype=np.float32)
        self.last_action = np.zeros(n, dtype=np.float32)
        self.target = sp.default_q.copy()
        self.obs_hook: Callable[[np.ndarray], np.ndarray] | None = None
        self.torque_scale = np.ones(m.nu)
        self.friction_scale = np.ones(m.nu)
        self.action_delay_steps = 0
        self._action_queue: list[np.ndarray] = []
        self.physics_steps = 0
        self.h = self.c = None
        if sp.recurrent:
            self.h = np.zeros((sp.recurrent[0], 1, sp.recurrent[1]), np.float32)
            self.c = np.zeros_like(self.h)

    def reset(self, x: float = 0.0, y: float = 0.0, yaw: float = 0.0) -> None:
        sp, m, d = self.spec, self.sim.model, self.sim.data
        mujoco.mj_resetData(m, d)
        a = self.root_qpos
        d.qpos[a:a + 3] = [x, y, sp.spawn_z]
        d.qpos[a + 3:a + 7] = [np.cos(yaw / 2), 0.0, 0.0, np.sin(yaw / 2)]
        d.qpos[self.qpos_idx] = sp.default_q
        self.target = sp.default_q.copy()
        self.last_action[:] = 0.0
        self._action_queue = []
        self.physics_steps = 0
        if self.h is not None:
            self.h[:] = 0.0
            self.c[:] = 0.0
        mujoco.mj_forward(m, d)

    def set_command(self, vx: float = 0.0, vy: float = 0.0, wz: float = 0.0) -> None:
        self.command[:] = (vx, vy, wz)

    def projected_gravity(self) -> np.ndarray:
        R = self.sim.data.xmat[self.trunk].reshape(3, 3)
        return R.T @ np.array([0.0, 0.0, -1.0])

    def observation(self) -> np.ndarray:
        obs = self.spec.obs_builder(self).astype(np.float32)
        return self.obs_hook(obs) if self.obs_hook is not None else obs

    def policy_step(self) -> np.ndarray:
        sp = self.spec
        obs = self.observation().reshape(1, -1)
        if self.h is not None:
            a, self.h, self.c = self.session.run(None, {self.in_names[0]: obs, self.in_names[1]: self.h, self.in_names[2]: self.c})
        else:
            a = self.session.run(None, {self.in_names[0]: obs})[0]
        action = np.asarray(a[0], dtype=np.float32)
        self.last_action = action
        applied = action
        if self.action_delay_steps > 0:
            self._action_queue.append(action)
            applied = (self._action_queue.pop(0) if len(self._action_queue) > self.action_delay_steps
                       else np.zeros_like(action))
        self.target = sp.default_q + sp.action_scale * applied
        return action

    def physics_step(self) -> None:
        sp, m, d = self.spec, self.sim.model, self.sim.data
        q, qd = d.qpos[self.qpos_idx], d.qvel[self.qvel_idx]
        tau = sp.kp * (self.target - q) - sp.kd * qd
        if sp.torque_limit is not None:
            tau = sp.torque_limit(tau, qd)
        if not np.all(self.torque_scale == 1.0):
            tau = tau * self.torque_scale[: len(tau)]
        d.ctrl[self.act_idx] = tau
        mujoco.mj_step(m, d)
        self.physics_steps += 1

    # measurements (same as Microduck) ---------------------------------------------------------------------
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


def module_api(sp: LeggedSpec, ns: dict) -> None:
    """Populate a robot module's namespace with the microduck-compatible API."""
    class Robot(LeggedRobot):
        spec = sp
    Robot.__name__ = f"{sp.robot_id.title().replace('_', '')}Robot"
    ns.update(ROBOT_ID=sp.robot_id, TIMESTEP=sp.timestep, DECIMATION=sp.decimation, JOINTS=list(sp.joints), TRUNK=sp.trunk,
              SPAWN_Z=sp.spawn_z, OBS_CHANNELS=sp.obs_channels, OBS_SLICES=sp.obs_slices, NUM_ACTIONS=len(sp.joints),
              DEFAULT_ACTUATOR="pd", VISUAL_GROUP=sp.visual_group, STAGE=sp.stage, AUTHOR_SCALE=sp.author_scale,
              PAIR_OFFSET=float(sp.stage.get("pair_offset_m", 0.6)),
              DEFAULT_POLICY=sp.default_policy, POLICY_IDS=list(sp.policies), MODEL_DIR=sp.model_dir, EVAL_SCENE=sp.mjcf_entry,
              robot_manifest=sp.robot_manifest, robot_manifest_path=sp.manifest_path, policy_manifest=sp.policy_manifest,
              policy_file=sp.policy_file, verify_assets=sp.verify_assets, verify_policy=sp.verify_policy,
              build_manifests=sp.build_manifests, build_sim=sp.build_sim, Robot=Robot, SPEC=sp)
