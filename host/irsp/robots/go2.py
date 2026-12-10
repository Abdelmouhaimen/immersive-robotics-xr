"""Unitree Go2 quadruped under Helpforce AI's pre-trained Isaac Lab walking policies (M-21, DEC-025).

Source: Helpforce-AI/policy-crosscheck @ d871bd3 (Apache-2.0): policies/*.onnx and go2/ (a MuJoCo Menagerie Go2 copy,
BSD-3-Clause, Unitree Robotics). Control follows the authors' crosscheck/mujoco_engine.py: Isaac Lab joint order
(hips, thighs, calves; FL FR RL RR), 48-dim observation (base linear and angular velocity, projected gravity, command,
joint pos rel. default, joint vel, last action; no scaling), action x0.25 + default, PD kp 25 kd 0.5 with the
DC-motor torque-speed limit (23.5 N m, 30 rad/s), hinge damping and friction loss zeroed, 200 Hz physics, 50 Hz policy.
"""
from __future__ import annotations

import numpy as np

from ..paths import UPSTREAM
from .legged import LeggedSpec, module_api

REV = "d871bd3f11ef87ac963a8e4c51afa36c1d635d16"
REPO = UPSTREAM / "policy-crosscheck@d871bd3" / f"policy-crosscheck-{REV}"
JOINTS = [f"{l}_{j}_joint" for j in ("hip", "thigh", "calf") for l in ("FL", "FR", "RL", "RR")]
EFFORT, VLIM = 23.5, 30.0


def _default(n: str) -> float:
    if "hip" in n:
        return 0.1 if n[1] == "L" else -0.1
    if "thigh" in n:
        return 0.8 if n[0] == "F" else 1.0
    return -1.5


def _obs(r) -> np.ndarray:
    d, sp = r.sim.data, r.spec
    R = d.xmat[r.trunk].reshape(3, 3)
    return np.concatenate([R.T @ d.qvel[r.root_qvel:r.root_qvel + 3], d.qvel[r.root_qvel + 3:r.root_qvel + 6], r.projected_gravity(),
                           r.command, d.qpos[r.qpos_idx] - sp.default_q, d.qvel[r.qvel_idx], r.last_action])


def _limit(tau: np.ndarray, qd: np.ndarray) -> np.ndarray:
    hi = np.clip(EFFORT * (1 - qd / VLIM), 0, EFFORT)
    lo = np.clip(EFFORT * (-1 - qd / VLIM), -EFFORT, 0)
    return np.clip(tau, lo, hi)


SRC = {"url": "https://github.com/Helpforce-AI/policy-crosscheck", "revision": REV, "license_spdx": "Apache-2.0"}
SPEC = LeggedSpec(
    robot_id="unitree_go2", display_name="Unitree Go2 quadruped, simulated",
    model_dir=REPO / "go2", mjcf_entry="scene.xml",
    source={**SRC, "notes": "Policies and code Apache-2.0 (Helpforce AI). go2/ is a MuJoCo Menagerie Go2 description, BSD-3-Clause (Unitree Robotics), with its own LICENSE."},
    asset_licenses=[{"pattern": "assets/*", "license_spdx": "BSD-3-Clause", "obligations": "Keep Unitree's copyright notice and licence text (go2/LICENSE) with redistributions"}],
    timestep=0.005, decimation=4, joints=JOINTS, actuators=[j.replace("_joint", "") for j in JOINTS],
    default_q=np.array([_default(n) for n in JOINTS]), kp=np.full(12, 25.0), kd=np.full(12, 0.5), action_scale=0.25,
    trunk="base", spawn_z=0.4, foot_bodies=["FL_calf", "FR_calf", "RL_calf", "RR_calf"], visual_group=2,
    obs_channels=[("base_lin_vel", 3, "m/s, body frame"), ("base_ang_vel", 3, "rad/s"), ("projected_gravity", 3, "unit vector"),
                  ("command", 3, "vx, vy (m/s), wz (rad/s)"), ("joint_pos", 12, "rad rel. default"), ("joint_vel", 12, "rad/s"),
                  ("actions", 12, "policy output")],
    obs_builder=_obs, torque_limit=_limit, zero_joint_damping=True,
    bounds_profile={"max_external_force_n": 150.0, "max_impulse_n_s": 30.0, "ground_friction_mu_range": [0.05, 1.5], "max_payload_kg": 6.0,
                    "max_slope_rad": 0.3, "gravity_magnitude_range_mps2": [1.0, 15.0],
                    "max_command": {"forward_mps": 1.0, "lateral_mps": 0.6, "yaw_rate_radps": 1.0},
                    "rationale": "PLACEHOLDERS (M-21). Commands within the Isaac Lab velocity task's range. Force scaled to a 15 kg quadruped "
                                 "(150 N); payload up to the 6 kg the authors tested. Re-measure with a margin scan."},
    fall_detector={"fall_detector_id": "unitree-go2-v1", "max_tilt_rad": 1.0472, "min_base_height_m": 0.12, "illegal_contact_bodies": [],
                   "confirm_time_s": 0.1, "recovery_stable_time_s": 0.5, "recovery_tilt_rad": 0.5236, "recovery_min_base_height_m": 0.2,
                   "threshold_source": "PLACEHOLDERS (M-21): base nominally 0.32 m standing; 60 deg roll/pitch or base below 0.12 m = down "
                                       "(the authors' loop ends an episode on body-ground contact or up-axis below 0.5)."},
    collision={"pushable_bodies": ["base"], "foot_bodies": ["FL_calf", "FR_calf", "RL_calf", "RR_calf"], "notes": "Menagerie collision primitives; foot spheres FL FR RL RR"},
    stage={"kind": "floor", "distance_m": 1.1, "label": "on the floor, 1.1 m in front of you"},
    author_scale=("Scale for this robot (Unitree Go2 quadruped, 15 kg): light shove 20-30 N, firm push 40-70 N, hard shove 90-140 N, "
                  "0.1-0.3 s, starting after about 3 s. Trots at up to 1 m/s. Payload: light 2 kg, heavy 5 kg. It does not get back up after rolling over."),
    policies={
        "go2_helpforce_v2": {"file": f"policy-crosscheck@d871bd3/policy-crosscheck-{REV}/policies/helpforce_go2_v2.onnx",
                             "display_name": "Helpforce Go2 v2 (v1 fine-tuned with pushes and payloads; the authors' current policy)",
                             "source": SRC, "io_note": "authors' MuJoCo loop reproduced; walks 5.0 m in 10 s at 0.5 m/s, stands at 0.32 m (2026-12-01)"},
        "go2_helpforce_v1": {"file": f"policy-crosscheck@d871bd3/policy-crosscheck-{REV}/policies/helpforce_go2_v1.onnx",
                             "display_name": "Helpforce Go2 v1", "source": SRC, "io_note": "authors' MuJoCo loop reproduced; stands at 0.29 m (2026-12-01)"},
        "go2_standard_reward": {"file": f"policy-crosscheck@d871bd3/policy-crosscheck-{REV}/policies/standard_reward.onnx",
                                "display_name": "Go2 standard-reward policy (learned a deep crouch; a known-weak comparison policy)",
                                "source": SRC, "io_note": "authors' MuJoCo loop reproduced; walks crouched, base about 0.14 m (2026-12-01)"},
    },
    default_policy="go2_helpforce_v2",
)
module_api(SPEC, globals())
