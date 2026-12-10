"""M-01 spike: an independent, minimal Microduck adapter for CPU MuJoCo + ONNX + BAM actuators.

Disposable feasibility code (ADR-0010: spikes are never imported by product code). Written from the
upstream behaviour documented in pollen-robotics/microduck_rl (Apache-2.0) - scripts/infer_policy.py and
robot/microduck_constants.py at commit 0daab16 - without importing that code. run_m01.py compares this
adapter against the upstream script step by step.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import mujoco
import numpy as np
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / "assets" / "upstream"
MODEL_DIR = UPSTREAM / "microduck_rl" / "src" / "mjlab_microduck" / "robot" / "microduck"
POLICIES = {
    "velstand": UPSTREAM / "policies" / "236d1835" / "velstand.onnx",
    "velstand_665ae4eb": UPSTREAM / "policies" / "665ae4eb" / "velstand.onnx",
    "alpha_walking": UPSTREAM / "policies" / "236d1835" / "alpha_walking.onnx",
}

# Policy joint order (ONNX metadata `joint_names`) and training default pose (HOME_FRAME in
# microduck_constants.py; the ONNX metadata stores the same values rounded to 3 decimals).
JOINTS = ["left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
          "neck_pitch", "head_pitch", "head_yaw", "head_roll",
          "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle"]
DEFAULT_POSE = np.array([0.0, -0.0873, -0.4579, -0.0049, 0.4530,
                         0.3491, 0.3491, 0.0, 0.0,
                         0.0, 0.0873, 0.4579, 0.0049, -0.4530], dtype=np.float32)
ACTION_SCALE = 1.0
TIMESTEP = 0.005
DECIMATION = 4                    # 50 Hz control
SPAWN_Z = 0.125                   # trunk height at reset (upstream inference script)

# BAM (XL330, model m6) settings used by upstream inference; training samples vin per env.
BAM_KP_FW = 200.0
BAM_VIN = 7.4
BAM_VIN_DROP_GAIN = 0.1
BAM_VIN_MIN = 6.0
BAM_SOLREF_FRICTION = (-5.0e4, -2.0e2)
BAM_SOLIMP_FRICTION = (0.99, 0.9999, 0.001, 0.5, 2.0)

# Upstream stand-and-walk fall thresholds (VelStand cfg): fallen if z < 0.08 m or tilt > 40 deg.
FALL_TILT_RAD = np.deg2rad(40.0)
FALL_Z_M = 0.08


@dataclass
class Sim:
    model: mujoco.MjModel
    data: mujoco.MjData
    bam: object | None                       # bam.mujoco.MujocoController or None (native actuators)
    scene: str
    actuator: str
    act_names: list[str] = field(default_factory=list)


def build_sim(scene: str = "scene.xml", actuator: str = "bam") -> Sim:
    """Compile the scene. actuator='bam': torque motors driven by the BAM XL330 model, as in training.
    actuator='native': the MJCF's own position actuators (NOT what the policies were trained with)."""
    path = MODEL_DIR / scene
    if actuator == "native":
        model = mujoco.MjModel.from_xml_path(str(path))
        model.opt.timestep = TIMESTEP
        data = mujoco.MjData(model)
        return Sim(model, data, None, scene, actuator)

    from bam.model import load_model
    from bam.mujoco import MujocoController

    bam_model = load_model(motor_name="xl330", model="m6")
    bam_model.actuator.kp = BAM_KP_FW
    bam_model.actuator.vin = BAM_VIN
    bam_model.actuator.max_current = None
    force_limit = bam_model.actuator.vin * bam_model.kt.value / bam_model.R.value

    spec = mujoco.MjSpec.from_file(str(path))
    joint_by_name = {j.name: j for j in spec.joints}
    names = []
    for act in spec.actuators:
        target = act.target if isinstance(act.target, str) else getattr(act.target, "name", str(act.target))
        if target.startswith("passive_"):
            continue
        act.set_to_motor()
        act.forcelimited = True
        act.forcerange = (-force_limit, force_limit)
        act.ctrllimited = False
        act.gear = [1.0, 0, 0, 0, 0, 0]
        names.append(act.name)
        j = joint_by_name[target]
        j.damping = np.zeros((3, 1))
        j.frictionloss = 0.0
        j.solref_friction = BAM_SOLREF_FRICTION
        j.solimp_friction = BAM_SOLIMP_FRICTION
    model = spec.compile()
    model.opt.timestep = TIMESTEP
    data = mujoco.MjData(model)
    ctrl = MujocoController(bam_model, names, model, data, vin_drop_gain=BAM_VIN_DROP_GAIN, vin_min=BAM_VIN_MIN)
    return Sim(model, data, ctrl, scene, actuator, names)


def quat_conj_rotate(q_wxyz: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Rotate v by the inverse of unit quaternion q = [w, x, y, z]."""
    out = np.zeros(3)
    qc = np.array([q_wxyz[0], -q_wxyz[1], -q_wxyz[2], -q_wxyz[3]], dtype=np.float64)
    mujoco.mju_rotVecQuat(out, np.asarray(v, dtype=np.float64), qc)
    return out


class Duck:
    """Observation assembly, policy inference and action application for one Microduck."""

    def __init__(self, sim: Sim, policy: str | Path):
        self.sim = sim
        m = sim.model
        path = POLICIES.get(policy, policy) if isinstance(policy, str) else policy
        so = ort.SessionOptions()
        so.intra_op_num_threads = 1
        so.inter_op_num_threads = 1
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self.session = ort.InferenceSession(str(path), sess_options=so, providers=["CPUExecutionProvider"])
        self.in_name = self.session.get_inputs()[0].name
        self.out_name = self.session.get_outputs()[0].name
        jids = [mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n) for n in JOINTS]
        if min(jids) < 0:
            raise ValueError(f"joint missing in model: {[n for n, j in zip(JOINTS, jids) if j < 0]}")
        self.qpos_idx = np.array([m.jnt_qposadr[j] for j in jids])
        self.qvel_idx = np.array([m.jnt_dofadr[j] for j in jids])
        # actuator order must equal policy joint order (actions are written in actuator order)
        act_joints = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_JOINT, m.actuator_trnid[i, 0]) for i in range(m.nu)]
        act_joints = [n for n in act_joints if not n.startswith("passive_")]
        if act_joints != JOINTS:
            raise ValueError(f"actuator order {act_joints} != policy joint order")
        sid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SENSOR, "imu_ang_vel")
        self.gyro_adr = m.sensor_adr[sid]
        self.trunk = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "trunk_base")
        fj = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, "trunk_base_freejoint")
        self.root_qpos = m.jnt_qposadr[fj]
        self.root_qvel = m.jnt_dofadr[fj]
        self.command = np.zeros(13, dtype=np.float32)   # [vx, vy, wz, head(4), body pose(6)]
        self.last_action = np.zeros(14, dtype=np.float32)

    # ---- state -------------------------------------------------------------------------------
    def reset(self, x: float = 0.0, y: float = 0.0, yaw: float = 0.0) -> None:
        m, d = self.sim.model, self.sim.data
        mujoco.mj_resetData(m, d)
        a = self.root_qpos
        d.qpos[a:a + 3] = [x, y, SPAWN_Z]
        d.qpos[a + 3:a + 7] = [np.cos(yaw / 2), 0.0, 0.0, np.sin(yaw / 2)]
        d.qpos[self.qpos_idx] = DEFAULT_POSE
        if self.sim.bam is not None:
            self.sim.bam.reset(d.qpos)
        self.set_targets(DEFAULT_POSE)
        self.last_action[:] = 0.0
        mujoco.mj_forward(m, d)

    def set_command(self, vx: float = 0.0, vy: float = 0.0, wz: float = 0.0) -> None:
        self.command[:] = 0.0
        self.command[0:3] = (vx, vy, wz)

    def set_targets(self, q: np.ndarray) -> None:
        if self.sim.bam is not None:
            self.sim.bam.q_target[:] = q
        else:
            self.sim.data.ctrl[:] = q

    # ---- policy I/O ----------------------------------------------------------------------------
    def observation(self) -> np.ndarray:
        d = self.sim.data
        gyro = d.sensordata[self.gyro_adr:self.gyro_adr + 3]
        grav = quat_conj_rotate(d.xquat[self.trunk], np.array([0.0, 0.0, -1.0]))
        jp = d.qpos[self.qpos_idx] - DEFAULT_POSE
        jv = d.qvel[self.qvel_idx]
        return np.concatenate([gyro, grav, jp, jv, self.last_action, self.command]).astype(np.float32)

    def infer(self, obs: np.ndarray) -> np.ndarray:
        return self.session.run([self.out_name], {self.in_name: obs.reshape(1, -1)})[0][0].astype(np.float32)

    def control_step(self, xfrc_trunk: np.ndarray | None = None) -> np.ndarray:
        """One 50 Hz control step: observe, infer, set targets, then DECIMATION physics steps.
        xfrc_trunk: optional world-frame [fx, fy, fz, tx, ty, tz] applied at the trunk CoM during this step."""
        action = self.infer(self.observation())
        self.last_action = action
        self.set_targets(DEFAULT_POSE + action * ACTION_SCALE)
        m, d = self.sim.model, self.sim.data
        if xfrc_trunk is not None:
            d.xfrc_applied[self.trunk] = xfrc_trunk
        for _ in range(DECIMATION):
            if self.sim.bam is not None:
                self.sim.bam.update()
            mujoco.mj_step(m, d)
        if xfrc_trunk is not None:
            d.xfrc_applied[self.trunk] = 0.0
        return action

    # ---- measurements --------------------------------------------------------------------------
    def tilt(self) -> float:
        """Angle between trunk up axis (+z body) and world +z, rad."""
        zz = self.sim.data.xmat[self.trunk].reshape(3, 3)[2, 2]
        return float(np.arccos(np.clip(zz, -1.0, 1.0)))

    def base_pos(self) -> np.ndarray:
        return self.sim.data.qpos[self.root_qpos:self.root_qpos + 3].copy()

    def base_height(self) -> float:
        return float(self.sim.data.qpos[self.root_qpos + 2])

    def fallen_now(self) -> bool:
        return self.tilt() > FALL_TILT_RAD or self.base_height() < FALL_Z_M or not np.isfinite(self.sim.data.qpos).all()

    def state_digest(self) -> str:
        d = self.sim.data
        h = hashlib.sha256()
        for arr in (d.qpos, d.qvel, d.act, np.array([d.time])):
            h.update(np.ascontiguousarray(arr, dtype=np.float64).tobytes())
        return "sha256:" + h.hexdigest()
