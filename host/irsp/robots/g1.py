"""Unitree G1 humanoid (12 leg joints) under Unitree's own pre-trained walking policy (M-21, DEC-025).

Source: unitreerobotics/unitree_rl_gym @ 276801e (BSD-3-Clause): model resources/robots/g1_description/g1_12dof.xml and
its meshes; policy deploy/pre_train/g1/motion.pt (TorchScript LSTM), converted once to ONNX with explicit LSTM state by
scripts/convert_g1_policy.py and checked against the original over 60 consecutive steps (max |diff| 2.9e-6).
Control follows the authors' deploy/deploy_mujoco/deploy_mujoco.py + configs/g1.yaml exactly: 47-dim observation
(ang vel x0.25, projected gravity, command x[2,2,0.25], joint pos rel. default, joint vel x0.05, last action, gait
phase sin/cos with a 0.8 s period), action x0.25 + default, PD torque kp/kd per joint at 500 Hz, policy at 50 Hz.
"""
from __future__ import annotations

import numpy as np

from ..paths import UPSTREAM
from .legged import LeggedSpec, module_api

REV = "276801e46c5d433564f24658bac64f254b7d2d4b"
REPO = UPSTREAM / "unitree_rl_gym@276801e" / f"unitree_rl_gym-{REV}"
JOINTS = [f"{s}_{j}_joint" for s in ("left", "right") for j in ("hip_pitch", "hip_roll", "hip_yaw", "knee", "ankle_pitch", "ankle_roll")]
CMD_SCALE = np.array([2.0, 2.0, 0.25])
PERIOD = 0.8


def _obs(r) -> np.ndarray:
    d, sp = r.sim.data, r.spec
    phase = (r.physics_steps * sp.timestep) % PERIOD / PERIOD
    return np.concatenate([d.qvel[r.root_qvel + 3:r.root_qvel + 6] * 0.25, r.projected_gravity(), r.command * CMD_SCALE,
                           d.qpos[r.qpos_idx] - sp.default_q, d.qvel[r.qvel_idx] * 0.05, r.last_action,
                           [np.sin(2 * np.pi * phase), np.cos(2 * np.pi * phase)]])


SPEC = LeggedSpec(
    robot_id="unitree_g1", display_name="Unitree G1 humanoid (12-DoF legs), simulated",
    model_dir=REPO / "resources" / "robots" / "g1_description", mjcf_entry="scene.xml",
    source={"url": "https://github.com/unitreerobotics/unitree_rl_gym", "revision": REV, "license_spdx": "BSD-3-Clause",
            "notes": "Code BSD-3-Clause (LICENSE, Unitree Robotics). Meshes and the pre-trained policy ship in the same repository "
                     "without a separate licence; treated as covered by the repository licence (not separately confirmed)."},
    asset_licenses=[{"pattern": "meshes/*.STL", "license_spdx": "BSD-3-Clause",
                     "obligations": "Keep Unitree's copyright notice and licence text with redistributions (repository licence; not separately confirmed for meshes)"}],
    timestep=0.002, decimation=10, joints=JOINTS, actuators=JOINTS,
    default_q=np.array([-0.1, 0.0, 0.0, 0.3, -0.2, 0.0] * 2), kp=np.array([100, 100, 100, 150, 40, 40] * 2, dtype=float),
    kd=np.array([2, 2, 2, 4, 2, 2] * 2, dtype=float), action_scale=0.25, trunk="pelvis", spawn_z=0.793,
    foot_bodies=["left_ankle_roll_link", "right_ankle_roll_link"], visual_group=1,
    obs_channels=[("base_ang_vel", 3, "rad/s x0.25"), ("projected_gravity", 3, "unit vector"), ("command", 3, "vx,vy,wz x[2,2,0.25]"),
                  ("joint_pos", 12, "rad rel. default"), ("joint_vel", 12, "rad/s x0.05"), ("actions", 12, "policy output"),
                  ("gait_phase", 2, "sin, cos of 2 pi t / 0.8 s")],
    obs_builder=_obs, recurrent=(1, 64),
    bounds_profile={"max_external_force_n": 300.0, "max_impulse_n_s": 60.0, "ground_friction_mu_range": [0.05, 1.5], "max_payload_kg": 10.0,
                    "max_slope_rad": 0.3, "gravity_magnitude_range_mps2": [1.0, 15.0],
                    "max_command": {"forward_mps": 1.0, "lateral_mps": 0.5, "yaw_rate_radps": 1.0},
                    "rationale": "PLACEHOLDERS (M-21). Commands within the policy's training range (+/-1 m/s, +/-1 rad/s; lateral kept to 0.5). "
                                 "Force and payload scaled to a 32 kg humanoid (300 N, 10 kg), like other G1 stress tests. Re-measure with a margin scan."},
    fall_detector={"fall_detector_id": "unitree-g1-v1", "max_tilt_rad": 0.7854, "min_base_height_m": 0.45, "illegal_contact_bodies": [],
                   "confirm_time_s": 0.1, "recovery_stable_time_s": 0.5, "recovery_tilt_rad": 0.4363, "recovery_min_base_height_m": 0.65,
                   "threshold_source": "PLACEHOLDERS (M-21): pelvis nominally at 0.77 m while walking; 45 deg tilt or pelvis below 0.45 m = down. "
                                       "This policy has no get-up behaviour, so a fall usually ends the trial."},
    collision={"pushable_bodies": ["pelvis"], "foot_bodies": ["left_ankle_roll_link", "right_ankle_roll_link"],
               "notes": "Collision meshes on every link; four contact spheres per foot"},
    physical_note="total mass from the compiled model; nominal pelvis height: spawn height of the authors' deploy loop region (settles near 0.77 m)",
    stage={"kind": "floor", "distance_m": 1.6, "label": "on the floor, 1.6 m in front of you"},
    author_scale=("Scale for this robot (Unitree G1 humanoid, 32 kg, 1.3 m): light shove 40-60 N, firm push 80-120 N, hard shove 150-250 N, "
                  "0.1-0.3 s, starting after about 3 s. Walks at up to 1 m/s. Backpack: light 2 kg, heavy 8 kg. It does not get back up after a fall."),
    policies={"g1_unitree": {"file": "converted/g1_motion@276801e.onnx",
                             "display_name": "Unitree's pre-trained G1 walking policy (LSTM; unitree_rl_gym deploy/pre_train/g1/motion.pt)",
                             "source": {"url": "https://github.com/unitreerobotics/unitree_rl_gym", "revision": REV, "license_spdx": "BSD-3-Clause"},
                             "io_note": "converted from TorchScript to ONNX with explicit LSTM state (scripts/convert_g1_policy.py); "
                                        "max |diff| 2.9e-6 vs the original over 60 consecutive steps; walks 4.6 m in 10 s at 0.5 m/s in our MuJoCo 3.10 (2026-12-01)"}},
    default_policy="g1_unitree",
)
module_api(SPEC, globals())
