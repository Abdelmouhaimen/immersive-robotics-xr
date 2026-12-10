# Robot policy candidates: humanoid and quadruped with pre-trained walking policies

Research date: 2026-12-01. Method: web only (GitHub API trees/contents, raw files, Hugging Face pages). Nothing was downloaded or run. Evidence label for everything here: `UNVERIFIED` as to actually walking in our MuJoCo 3.10 setup. The facts below are "read from the authors' files", not "tested by us". Values quoted came through a summarising fetch tool, so re-read the raw files before coding against them (especially numbers marked "re-check").

Nemesis: nothing from it was used.

## 1. Summary table

| # | Candidate | Robot | Policy format / size | Authors' MuJoCo script | Code licence | Weights licence | Mesh/MJCF licence | Torch needed at runtime | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| H1 | unitree_rl_gym, G1 12-DOF | Humanoid (G1, legs only active) | TorchScript `.pt`, 142 KB | `deploy/deploy_mujoco/deploy_mujoco.py` + `configs/g1.yaml` | BSD-3 | Same repo (BSD-3, no separate statement) | BSD-3 at repo level; `g1_description/README.md` has no licence text | Yes (`torch.jit.load`); can convert once offline to ONNX | RECOMMENDED humanoid |
| H2 | Berkeley Humanoid Lite (biped 12 DOF, humanoid 22 DOF) | Small humanoid | ONNX, 252 KB (biped) / 288 KB (22 DOF) | `scripts/sim2sim/play_mujoco.py` (needs gamepad, depends on lowlevel package) | MIT | Same repo (MIT) | CC-BY-SA-4.0 (assets repo, share-alike) | No (ONNX) | FALLBACK humanoid |
| H3 | booster_gym, T1 | Humanoid (T1, 12 leg DOF used) | TorchScript `.pt`, 257 KB (`deploy/models/T1.pt`) | `play_mujoco.py` (loads `.pth` state dict only, not this `.pt`) | Apache-2.0 | Same repo | Not stated | Yes | Third choice; gain mismatch risk |
| H4 | roboterax/humanoid-gym, XBot-L | Humanoid (XBot-L, 12 DOF) | TorchScript `.pt`, 2.1 MB | `humanoid/scripts/sim2sim.py` | BSD-3 (file headers; no top-level LICENSE file) | No statement | No statement | Yes | Works on paper, licence weak, 15-frame history |
| Q1 | Helpforce-AI/policy-crosscheck, Go2 | Unitree Go2 | ONNX, 165 KB each (3 policies) | `crosscheck/mujoco_engine.py` (+ `crosscheck.py`) | Apache-2.0 | Apache-2.0 (stated in README) | BSD-3 (Menagerie Go2 copy in `go2/`) | No (onnxruntime) | RECOMMENDED quadruped |
| Q2 | fan-ziqi/rl_sar, `policy/go2/robot_lab` | Unitree Go2 | TorchScript `.pt`, 751 KB | C++ `rl_sim_mujoco` only (no Python script) | Apache-2.0 | Same repo (Apache-2.0) | Descriptions are in a separate repo `rl_sar_zoo` with no root LICENSE (unclear); use Menagerie instead | Yes (or convert to ONNX) | FALLBACK quadruped |
| Q3 | Xianliti/Go2-walking (Hugging Face) | Go2 | ONNX + `.pt` | MuJoCo test mentioned in card, script not seen | NONE STATED | NONE STATED | n/a | No | REJECTED (no licence) |
| Q4 | walk-these-ways Go1 | Go1 | two JIT modules + `.pt` | none | MIT | Same | n/a | Yes | Rejected: no MuJoCo, 30-step history + adaptation module |
| Q5 | unitree_rl_gym Go2 | Go2 | none | none | BSD-3 | n/a | n/a | n/a | No pre-trained Go2 file and no Go2 deploy config |
| Q6 | Open Duck Mini v2 (Runtime / Playground) | Mini duck | none in repo | yes (`mujoco_infer.py`) | no LICENSE file seen | no ONNX in repo | n/a | n/a | REJECTED (no ONNX, no licence) |
| Q7 | unitree_rl_mjlab | Go2, G1, H1_2, ... | none in repo (deploy.yaml only) | C++ simulate | see repo LICENSE | no weights | n/a | n/a | Not usable (no weights) |
| Q8 | happynood/quant-control-bench-policies (HF) | Go1 (MJX Playground task) | 9 ONNX | none seen | MIT | MIT | scene not provided | No | Back-up idea only; no deploy details on the card |

## 2. Per-candidate details

### H1. unitree_rl_gym, Unitree G1 (12-DOF locomotion)

- Repo: https://github.com/unitreerobotics/unitree_rl_gym . Pin: commit `276801e46c5d433564f24658bac64f254b7d2d4b` (2025-07-25).
- Pre-trained files: `deploy/pre_train/g1/motion.pt` (145,745 bytes), `deploy/pre_train/h1/motion.pt`, `deploy/pre_train/h1_2/motion.pt`. All TorchScript (script uses `torch.jit.load`). No ONNX in the repo. No Go2 pre-trained file (Go2 has resources only, the README lists `go2` as a training task).
- MuJoCo deploy: `deploy/deploy_mujoco/deploy_mujoco.py`, configs `deploy/deploy_mujoco/configs/{g1,h1,h1_2}.yaml`. Run: `python deploy/deploy_mujoco/deploy_mujoco.py g1.yaml`.
- Scene used by g1.yaml: `resources/robots/g1_description/scene.xml`, which `<include>`s `g1_12dof.xml` (15.6 KB). The pelvis has a free joint; 12 leg joints are `<motor>` actuators; arms/torso/head are fixed geoms. `meshdir="meshes/"`. No timestep in the XML (script sets `simulation_dt`). Actuator force limits: hip pitch/yaw 88, hip roll/knee 139, ankle 50 N·m.
- Licence: code BSD-3-Clause, "Copyright (c) 2016-2023 HangZhou YuShu TECHNOLOGY CO.,LTD. (Unitree Robotics)" (root `LICENSE`, 1,561 bytes). Weights: no separate licence, treat as BSD-3 (UNVERIFIED that weights are covered). Meshes/MJCF: no licence text inside `g1_description/README.md`; they sit in the BSD-3 repo, and Menagerie's G1 (derived from Unitree's `unitree_ros`) is stated as BSD-3. Record as "BSD-3 by repo, not separately confirmed".
- Observation (47) in order, from `deploy_mujoco.py` and `g1.yaml`:
  1. base angular velocity (3) x `ang_vel_scale` 0.25 (MuJoCo local angular velocity, `qvel[3:6]`)
  2. projected gravity (3) from base quaternion
  3. command (3) x `cmd_scale` [2.0, 2.0, 0.25] (vx, vy, yaw rate), `cmd_init` [0.5, 0, 0]
  4. (joint pos - default) (12) x `dof_pos_scale` 1.0
  5. joint vel (12) x `dof_vel_scale` 0.05
  6. previous action (12)
  7. sin, cos of gait phase (2), period 0.8 s, phase = counter x simulation_dt (so a 0.8 s clock, not reset)
- Actions: 12, `target = action x 0.25 + default_angles`.
- Default angles (rad), order L hip pitch, hip roll, hip yaw, knee, ankle pitch, ankle roll, then right: `[-0.1, 0, 0, 0.3, -0.2, 0, -0.1, 0, 0, 0.3, -0.2, 0]`.
- kp `[100,100,100,150,40,40]` x2; kd `[2,2,2,4,2,2]` x2. PD torque every physics step: `tau = (target_q - q) kp + (0 - dq) kd`, using `d.qpos[7:]`, `d.qvel[6:]`. No explicit torque clipping seen in the script (the XML force limits apply; re-check).
- Rates: `simulation_dt` 0.002, `control_decimation` 10, so 500 Hz physics, 50 Hz policy.
- History: none. Single frame, no frame stack. Commands: vx, vy, yaw.
- CPU-only blockers: none for inference. Needs `torch` to load the `.pt` (CPU wheel, ~200 MB). One-off offline `torch.onnx.export` of the TorchScript module (input [1,47], output [1,12]) removes torch from our runtime. No IsaacGym needed for deploy.
- Download: policy 142 KB, `g1_description` meshes some MB (not measured).
- Risk: the policy is a 12-DOF legs-only walker with a fixed upper body, tuned to Unitree's own model, so gains and model must be used as shipped.

### H2. Berkeley Humanoid Lite (HybridRobotics)

- Repos: https://github.com/HybridRobotics/Berkeley-Humanoid-Lite (pin `984741a3623c93b0583ccfdc479f1f8b1c4d900e`, 2026-03-10), assets https://github.com/HybridRobotics/Berkeley-Humanoid-Lite-Assets (pin `fc90fedd008b1e56a22e3c5221548d6b24f49707`), low-level https://github.com/HybridRobotics/Berkeley-Humanoid-Lite-Lowlevel (pin `652777cc7c49884e7cd7ddfada758dc1979bf627`).
- Policies (ONNX, in `checkpoints/`): `policy_biped_50hz.onnx` (252,181 B), `policy_biped_25hz_a/b.onnx`, `policy_humanoid_legs.onnx` (252,181 B), `policy_humanoid.onnx` (288,061 B, 22 DOF), `policy_video.onnx` (972 KB). Matching yaml in `configs/policy_*.yaml`.
- MuJoCo: `scripts/sim2sim/play_mujoco.py`, which uses `MujocoSimulator` in `source/berkeley_humanoid_lite/berkeley_humanoid_lite/environments/mujoco.py` and `RlController` in the Lowlevel repo. Needs a USB gamepad and runs threads over UDP. For us the useful part is the config + obs recipe; we would write our own loop.
- MJCF (assets repo): `data/robots/berkeley_humanoid/berkeley_humanoid_lite/mjcf/bhl_biped_scene.xml` (12-DOF biped) and `bhl_scene.xml` (22 DOF; `mujoco.py` picks by `num_joints == 22`). Biped actuators are `<motor>` (forcerange +-20), `armature` 0.005, `frictionloss` 0.1, sensors incl. `imu_quat`, `imu_gyro`; base body origin z = 0 (set spawn height ourselves, base box centre ~0.71 m).
- Licences: code MIT (`LICENCE` in main repo). Weights: no separate statement, treat as MIT (UNVERIFIED). Assets (meshes, MJCF, URDF): CC-BY-SA-4.0 (SPDX confirmed via API) - allows commercial use, requires attribution and share-alike on derivatives; FLAG this. Lowlevel repo: NO licence file seen, so read it for behaviour only and do not copy its code.
- Biped config (`policy_biped_50hz.yaml`): 12 joints order L hip roll, hip yaw, hip pitch, knee pitch, ankle pitch, ankle roll, then R; `joint_kp` 20, `joint_kd` 2, `effort_limits` 5; default `[0,0,-0.2,0.4,-0.3,0]` x2; `action_scale` 0.25; `policy_dt` 0.02 (50 Hz); `physics_dt` 0.0005 (40 substeps; the yaml also has `control_dt` 0.004); `num_observations` 45; `history_length` 0; `command_velocity` example `[-0.42,-0.05,-0.68]`.
- Observation (45) per `RlController` in the Lowlevel repo, order: command_velocity (3), base angular velocity (3, raw), projected gravity (3), (joint_pos - default) (12), joint_vel (12, raw), previous action (12). No scaling applied. ONNX input name `obs` (fallback `onnx::Gemm_0`). Target = `clip(action) x 0.25 + default`.
- 22-DOF humanoid config: `num_observations` 75 (= 9 + 3x22), `policy_dt` 0.04, kp 10 (arms) / 20 (legs), kd 2, effort 4 / 6, leg defaults as biped, arms 0.
- CPU blockers: none (onnxruntime).
- Risks: robot is small and low torque, our scenario scales would need a small-robot view. Order of the command term differs from Unitree convention (command first). Mode/gamepad terms in the simulator are not part of the policy input (as read).

### H3. booster_gym, Booster T1

- Repo: https://github.com/BoosterRobotics/booster_gym . Pin `da396a06d6eed99e2de72d7749c48ee8748950f9` (2025-12-23).
- Policy: `deploy/models/T1.pt`, 263,398 B, loaded in the deploy code with `torch.jit.load` (deploy-time model, exported by `export_model.py` via `torch.jit.script(model.actor)`). README says no pre-trained checkpoint is offered; `T1.pt` is the deploy example.
- MuJoCo: `play_mujoco.py` loads a `.pth` state dict (`ActorCritic`, `weights_only=True`), not this `.pt`; so we would adapt it to run the jit module. MJCF `resources/T1/T1_locomotion.xml`: 12 `<motor>` actuators, ctrlrange hip pitch/roll +-45, hip yaw +-30, knee +-65, ankle pitch +-24, ankle roll +-15; sensors `orientation` (framequat) and `angular-velocity` (gyro); free joint on Trunk.
- Licence: code Apache-2.0 (Copyright 2024 Booster Robotics). Weights: same repo, not separately stated. Meshes/URDF (44 STL in `resources/T1/meshes/`): no licence stated (README mentions a separate Booster Assets repo with no terms) - UNVERIFIED.
- Observation (47, no history): projected gravity (3, scale 1.0), base ang vel (3, scale 1.0), command vx, vy, yaw (3), cos/sin of gait phase (2, zero when command is zero), (dof_pos - default) (12), dof_vel x 0.1 (12), previous action (12).
- Control: `envs/T1.yaml`: stiffness hip 200, knee 200, ankle 50; damping 5, 5, 1; `action_scale` 1.0 in the training yaml and deploy yaml; default Hip_Pitch -0.2, Knee_Pitch 0.4, Ankle_Pitch -0.25; `dt` 0.002, `decimation` 10 (50 Hz); `clip_actions` 1.0; gait frequency 1-2 Hz in training yaml, 1 in deploy yaml. Torque = `kp(target-q) - kd qd` clipped to ctrlrange.
- Caveat: `deploy/configs/T1.yaml` lists ankle damping 3 (and a 23-entry gain table) versus 1 in `envs/T1.yaml`, so which values the shipped `T1.pt` was trained with is UNVERIFIED. This is the main reason it is not the first pick.

### H4. roboterax/humanoid-gym, XBot-L

- Repo: https://github.com/roboterax/humanoid-gym . Pin `ae46e201c85a2b17e7f2cea59a441dae7ea88a8f` (2024-11-01).
- Policy: `logs/XBot_ppo/exported/policies/policy_example.pt` (2,119,765 B), TorchScript. Sim2sim: `humanoid/scripts/sim2sim.py` (`torch.jit.load`). MJCF `resources/robots/XBot/mjcf/XBot-L.xml` (meshes in `resources/robots/XBot/meshes/`).
- Licence: no top-level LICENSE; file headers BSD-3 (Beijing RobotEra, 2024); only `humanoid/envs/base/LICENSE` exists (legged_gym). Weights and meshes: no statement. This is the weakest licence position; fine for the evidence record but not first choice.
- Observation: single frame 47, stacked 15 frames = 705 inputs (`frame_stack` 15, `num_single_obs` 47, `clip_observations` 18, `clip_actions` 18). Frame layout: sin, cos of 2 pi t/0.64 (2); cmd vx x2.0, vy x2.0, dyaw x1.0 (3); q x1.0 (12); dq x0.05 (12); previous action (12); base ang vel raw (3); Euler roll/pitch/yaw (3). Target = `action x 0.25` (default angles all 0).
- Control: kp `[200,200,350,350,15,15]` x2, kd 10, torque limit 200; `dt` 0.001, `decimation` 10 (100 Hz); cmd example vx 0.4. Sensors `orientation`, `angular-velocity` in the MJCF.
- Blockers: needs torch; frame history of 15 (extra state in our bench); training needs IsaacGym (not needed for inference).

### Q1. Helpforce-AI/policy-crosscheck, Unitree Go2

- Repo: https://github.com/Helpforce-AI/policy-crosscheck . Pin `d871bd3f11ef87ac963a8e4c51afa36c1d635d16` (2026-11-17). Young repo, small org; policy provenance is documented in `training/`.
- Policy files: `policies/standard_reward.onnx`, `policies/helpforce_go2_v1.onnx`, `policies/helpforce_go2_v2.onnx`, each 164,629 B, ONNX, input name `obs` shape [1,48], output [1,12]. `standard_reward` is plain Isaac Lab velocity task; v1 adds a body-height term (~30 cm); v2 is v1 fine-tuned 500 iterations with pushes and mass randomisation. `training/go2_v1|v2/` hold `env.yaml`, `agent.yaml`, `IsaacLab.diff`. README: simulation only, never run on a physical Go2.
- MuJoCo script: `crosscheck/mujoco_engine.py`, driven by `crosscheck.py` (run `python crosscheck.py policies/helpforce_go2_v2.onnx`) and `certify.py`. Imports numpy, mujoco, onnxruntime; no torch. README says certify takes ~6 min on CPU.
- Scene: `go2/scene.xml` (a MuJoCo Menagerie Go2 copy, with `go2/assets/` 16 OBJ files, largest ~7.8 MB). Loaded with `MjSpec.from_file`.
- Licences: code Apache-2.0 (root `LICENSE`, 11,352 B); policies Apache-2.0 (README: "Code and policies are Apache-2.0"); Go2 model BSD-3-Clause (`go2/LICENSE`, Menagerie, Unitree origin).
- Constants from `mujoco_engine.py`: `DT, DECIM = 0.005, 4` (200 Hz physics, 50 Hz policy); `KP, KD, EFFORT, VLIM = 25.0, 0.5, 23.5, 30.0`; `ACT_SCALE = 0.25`.
- Torque model: `tau = KP(target-q) - KD qd`, clipped to a speed-dependent window `hi = clip(EFFORT(1 - qd/VLIM), 0, EFFORT)`, `lo = clip(EFFORT(-1 - qd/VLIM), -EFFORT, 0)` (Isaac Lab DC-motor style).
- Policy joint order: hips, then thighs, then calves, each in leg order FL, FR, RL, RR. The script maps this onto MuJoCo qpos/qvel/actuator ids by joint name.
- Default pose: hip +0.1 (left) / -0.1 (right); thigh 0.8 (front) / 1.0 (rear); calf -1.5. Target = `DEFAULT + 0.25 x action`.
- Observation (48), raw, no scales, no clipping: base-frame linear velocity (3) = `R.T @ qvel[:3]`; base angular velocity (3) = `qvel[3:6]` (body frame, as read); projected gravity (3) = `R.T @ [0,0,-1]`; command vx, vy, yaw rate (3); (joint_pos - default) (12); joint_vel (12); last action (12). No history.
- Commands: tests use e.g. (0.5, 0, 0) and random draws in vx [-1,1], vy [-0.6,0.6], yaw [-1,1] changed every 5 s.
- Start: base at z 0.4, identity quaternion; fall if body up-axis z < 0.5 or base touches floor.
- Blockers: none for CPU. Note the policy uses base linear velocity (ground truth in sim; fine for a bench, state it). Menagerie Go2 `<motor>` actuators with ctrlrange +-23.7 (knee +-45.43), joint damping 2, armature 0.01, frictionloss 0.2: these differ from Isaac Lab's actuator so the authors' MuJoCo numbers apply to this exact setup, not guaranteed to others.
- Latest Menagerie main when checked: `79a68d43c43bf2a2b281495be4c0fe7759506db2` (2026-11-27). `unitree_go2/` there has `go2.xml`, `scene.xml`, `go2_mjx.xml`, `LICENSE`, README says BSD-3-Clause; actuators order FL, FR, RL, RR (hip, thigh, calf each); no sensors; keyframe `home` qpos z 0.27, joints 0, 0.9, -1.8; no timestep set.

### Q2. fan-ziqi/rl_sar, Go2 `robot_lab` policy

- Repo: https://github.com/fan-ziqi/rl_sar . Pin `376d42c9b128f963ab08579762d5a216a976ce39` (2026-08-16). Licence Apache-2.0 (Copyright 2024-2025 Ziqi Fan).
- Policies (all TorchScript `.pt`, no ONNX): a1 (legged_gym), b2, b2w, d1, go2 (`himloco/himloco.pt`, `robot_lab/policy.pt` 769,376 B), go2w, g1 (robomimic locomotion and dance, whole_body_tracking dances), gr1t1/gr1t2 (legged_gym), l4w4, lite3 (himloco), tita. Each has `config.yaml` beside it and a robot-level `base.yaml`.
- MuJoCo: only a C++ build (`./build.sh -mj`, `rl_sim_mujoco`, libtorch or onnxruntime), supported robots per README: Go2, Go2W, B2, B2W, G1, D1. No Python MuJoCo script, so we reimplement from the yaml. Robot descriptions are in the separate repo `fan-ziqi/rl_sar_zoo` (pin `7dd30bdc7806898950b354260655d5a7f0ce844e`), which has no root LICENSE (seen; truncated listing) - licence of those models UNCLEAR; pair with Menagerie Go2 (BSD-3) instead.
- `policy/go2/robot_lab/config.yaml`: obs 45 in order ang_vel x0.25 (3), gravity_vec (3), commands (3, scale 1), dof_pos - default x1.0 (12), dof_vel x0.05 (12), actions (12); `clip_obs` 100; no history; `action_scale` per leg `[0.125, 0.25, 0.25]`; default `[0.0, 0.8, -1.5]` per leg; `rl_kp` 20, `rl_kd` 0.5; torque limit 23.5. `base.yaml`: `dt` 0.005, `decimation` 4 (50 Hz); joint_names order FR, FL, RR, RL (hip, thigh, calf each), `joint_mapping` identity.
- Caveats: policy-side joint order is taken from rl_sar's identity mapping; Isaac Lab usually orders breadth-first (all hips first), so the order is UNVERIFIED until checked against the policy (Q1's script documents the breadth-first layout for a different policy). Menagerie order is FL, FR, RL, RR, so a remap is needed either way. The `himloco` Go2 policy uses 6-frame history, joint mapping `[3,4,5,0,1,2,9,10,11,6,7,8]`, kp 40 / kd 1, and different defaults - not recommended first.
- Blockers: torch (or convert offline once). Provenance of `policy.pt` is credited to `robot_lab` in the README; no separate weight licence.

### Q3. Xianliti/Go2-walking (Hugging Face)

- https://huggingface.co/Xianliti/Go2-walking , revision `51990c41a4f503df9b5d7b34a1c115ef375ba696`. Files: `policy.onnx`, `model_5260.pt`, `params/deploy.yaml`, `onnx_test_vectors.npz`, `manifest.json`. `deploy.yaml` summary: obs 45 with ang vel x0.2, dof vel x0.05, action scale 0.25, kp 25, kd 0.5, 20 ms policy step. The card reports a MuJoCo flat test (0.416 m/s at 0.5 m/s command). NO licence tag or statement, so excluded under our rule.

### Q4. walk-these-ways (Improbable-AI), Go1

- https://github.com/Improbable-AI/walk-these-ways , pin tree `0e7236bdc81ce855cbe3d70345a7899452bdeb1c`. Licence MIT (2022, MIT Improbable AI Lab; API labels it NOASSERTION). Pretrained: `runs/gait-conditioned-agility/pretrain-v0/train/025417.456545/checkpoints/{body_latest.jit, adaptation_module_latest.jit, ac_weights_last.pt}`. No MuJoCo files in the repo (LCM + Isaac Gym only), obs has command vector with 15 dims and 30-step history plus an adaptation module. Large reimplementation, not recommended.

### Q5 to Q8, rejected or not usable

- unitree_rl_gym Go2: no `deploy/pre_train/go2`, no `go2.yaml` under `deploy_mujoco/configs` (only g1, h1, h1_2).
- Open_Duck_Mini_Runtime (pin tree `e4a7ba6fe0501a06b782af79ea6344ff8ff7a556`) and Open_Duck_Playground (pin tree `b9be205ac64488c23504ca42e5ec790337adeec3`): no `.onnx` and no LICENSE in either listing.
- unitree_rl_mjlab (tree `f954f6e28d214153a340e43e475853cbcc16df88`): deploy configs only, no policy files visible (listing truncated).
- happynood/quant-control-bench-policies: MIT, nine ONNX for the Playground `Go1JoystickFlatTerrain` task (observation normalisation inside the graph, 48-d raw obs, tanh actions) but the card gives no scene, gains, action scale or rates; it points to github.com/Happynood/quant-control-bench which I did not open. Possible later alternative.
- wty-yy/go2_rl_gym (now `go2_rl_lab`): MIT with third-party notices; no bundled checkpoint (checkpoints on a Hugging Face dataset), Isaac Lab 3.0 stack, 10-frame history. Not evaluated further.

### MuJoCo Menagerie (licence checks, all BSD-3-Clause per each model README)

- `unitree_go2` (README: BSD-3, derived from Unitree URDF), `unitree_go1` (BSD-3), `unitree_g1` (BSD-3; Menagerie actuators are position servos "needing tuning", MJX variant tuned via Playground), `unitree_h1` (BSD-3, original URDF/assets same licence), `anybotics_anymal_c` (BSD-3). No walking policy ships with Menagerie. Repo: https://github.com/google-deepmind/mujoco_menagerie, pin `79a68d43c43bf2a2b281495be4c0fe7759506db2` (2026-11-27). Menagerie G1 / H1 do NOT match the unitree_rl_gym policies' actuator model (position servos vs the torque motors that the policy was deployed with).

## 3. Recommendation

### Humanoid: Unitree G1 12-DOF from unitree_rl_gym (H1)

Smallest and best-documented path: the authors' own `deploy_mujoco.py` and `configs/g1.yaml` give every number we need (47-d observation, scales, kp/kd, defaults, 0.002 s step with decimation 10), and there is no frame stacking. The model is shipped in the same repo and uses plain torque motors with PD done in Python, so it is easy to reproduce exactly in MuJoCo 3.10 on CPU. The policy is 142 KB; we need torch only once to export to ONNX (check the ONNX output against the TorchScript output on a few random observations). BSD-3 on code; meshes/weights are covered by the repo licence but not separately confirmed, so record that. Risk: it is a legs-only walker (arms fixed), tuned for one command range around vx 0.5.

Fallback: Berkeley Humanoid Lite biped (H2). Native ONNX, MIT code, simple 45-d observation with no history, but a small low-torque robot, CC-BY-SA-4.0 assets (share-alike, flag) and no author-supplied standalone MuJoCo script that we can run without a gamepad and an unlicensed low-level package. Booster T1 (H3) is a third option if T1 gain values are confirmed.

### Quadruped: Unitree Go2 with policy-crosscheck ONNX policies (Q1)

It is the only candidate where the authors ship an ONNX policy, a pure-Python MuJoCo loop (numpy, mujoco, onnxruntime), the Menagerie Go2 scene and every constant in one place, with Apache-2.0 on code and policies and BSD-3 on the model. The loop has been run for the stated tests on CPU, and the mapping between Isaac Lab joint order and MuJoCo is already written. Use `standard_reward.onnx` first (plain Isaac Lab velocity policy, most conventional), then `helpforce_go2_v2.onnx` (push-robust, good for a bench that pushes). Risks: small young repo; observation includes base linear velocity (we read ground truth from `qvel`, state this); the torque speed-limit curve and Menagerie contact settings are part of what the policy expects.

Fallback: rl_sar `policy/go2/robot_lab/policy.pt` (Q2), Apache-2.0, 45-d observation with no linear velocity, 751 KB TorchScript; needs a one-off ONNX export, and a joint-order check (FR, FL, RR, RL vs Menagerie FL, FR, RL, RR).

## 4. Open items before any claim

1. Run each pick in MuJoCo 3.10 with a flat ground and the authors' command, and record the average speed and falls (tag `TESTED_ON_LINUX` only after that).
2. Export the G1 `motion.pt` to ONNX once, with a numerical comparison against torch; record torch/onnx versions and hashes.
3. Confirm the G1 mesh licence by reading `LICENSE` at the Unitree repo when fetching, and keep a copy of attribution notices (BSD-3 needs the notice retained; CC-BY-SA needs attribution and share-alike).
4. Fetch assets at the pinned SHAs above; do not commit them.

## 5. Sources (URLs actually opened)

- https://api.github.com/repos/unitreerobotics/unitree_rl_gym/git/trees/main?recursive=1
- https://api.github.com/repos/unitreerobotics/unitree_rl_gym/commits/main
- https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/deploy/deploy_mujoco/deploy_mujoco.py
- https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/deploy/deploy_mujoco/configs/g1.yaml
- https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/deploy/deploy_mujoco/configs/h1.yaml
- https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/LICENSE
- https://github.com/unitreerobotics/unitree_rl_gym
- https://api.github.com/repos/unitreerobotics/unitree_rl_gym/contents/resources/robots/g1_description
- https://api.github.com/repos/unitreerobotics/unitree_rl_gym/contents/deploy/pre_train/g1
- https://api.github.com/repos/unitreerobotics/unitree_rl_gym/contents/resources/robots
- https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/resources/robots/g1_description/README.md
- https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/resources/robots/g1_description/scene.xml
- https://raw.githubusercontent.com/unitreerobotics/unitree_rl_gym/main/resources/robots/g1_description/g1_12dof.xml
- https://api.github.com/repos/roboterax/humanoid-gym/git/trees/main?recursive=1
- https://api.github.com/repos/roboterax/humanoid-gym/commits/main
- https://raw.githubusercontent.com/roboterax/humanoid-gym/main/humanoid/scripts/sim2sim.py
- https://raw.githubusercontent.com/roboterax/humanoid-gym/main/README.md
- https://raw.githubusercontent.com/roboterax/humanoid-gym/main/humanoid/envs/custom/humanoid_config.py
- https://api.github.com/repos/roboterax/humanoid-gym/contents/logs/XBot_ppo/exported/policies
- https://api.github.com/repos/HybridRobotics/Berkeley-Humanoid-Lite/git/trees/main?recursive=1
- https://api.github.com/repos/HybridRobotics/Berkeley-Humanoid-Lite/commits/main
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite/main/configs/policy_biped_50hz.yaml
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite/main/configs/policy_humanoid.yaml
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite/main/scripts/sim2sim/play_mujoco.py
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite/main/LICENCE
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite/main/.gitmodules
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite/main/source/berkeley_humanoid_lite/berkeley_humanoid_lite/environments/mujoco.py
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite/main/source/berkeley_humanoid_lite/berkeley_humanoid_lite/tasks/locomotion/velocity/config/biped/env_cfg.py
- https://api.github.com/repos/HybridRobotics/Berkeley-Humanoid-Lite/contents/checkpoints
- https://api.github.com/repos/HybridRobotics/Berkeley-Humanoid-Lite-Assets/git/trees/main?recursive=1
- https://api.github.com/repos/HybridRobotics/Berkeley-Humanoid-Lite-Assets/license
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite-Assets/main/data/robots/berkeley_humanoid/berkeley_humanoid_lite/mjcf/berkeley_humanoid_lite_biped.xml
- https://api.github.com/repos/HybridRobotics/Berkeley-Humanoid-Lite-Lowlevel/git/trees/main?recursive=1
- https://raw.githubusercontent.com/HybridRobotics/Berkeley-Humanoid-Lite-Lowlevel/main/berkeley_humanoid_lite_lowlevel/policy/rl_controller.py
- https://berkeley-humanoid-lite.gitbook.io/docs/getting-started-with-software/sim2sim-validation
- https://api.github.com/repos/BoosterRobotics/booster_gym/git/trees/main?recursive=1
- https://api.github.com/repos/BoosterRobotics/booster_gym/commits/main
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/play_mujoco.py
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/envs/T1.yaml
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/LICENSE
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/deploy/utils/policy.py
- https://api.github.com/repos/BoosterRobotics/booster_gym/contents/deploy/models
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/README.md
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/export_model.py
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/deploy/configs/T1.yaml
- https://raw.githubusercontent.com/BoosterRobotics/booster_gym/main/resources/T1/T1_locomotion.xml
- https://api.github.com/repos/fan-ziqi/rl_sar/git/trees/main?recursive=1
- https://api.github.com/repos/fan-ziqi/rl_sar/commits/main
- https://raw.githubusercontent.com/fan-ziqi/rl_sar/main/policy/go2/robot_lab/config.yaml
- https://raw.githubusercontent.com/fan-ziqi/rl_sar/main/policy/go2/base.yaml
- https://raw.githubusercontent.com/fan-ziqi/rl_sar/main/policy/go2/himloco/config.yaml
- https://raw.githubusercontent.com/fan-ziqi/rl_sar/main/LICENSE
- https://raw.githubusercontent.com/fan-ziqi/rl_sar/main/README.md
- https://api.github.com/repos/fan-ziqi/rl_sar/contents/policy/go2/robot_lab
- https://api.github.com/repos/fan-ziqi/rl_sar_zoo/git/trees/main?recursive=1
- https://api.github.com/repos/google-deepmind/mujoco_menagerie/contents/unitree_go2
- https://api.github.com/repos/google-deepmind/mujoco_menagerie/commits?per_page=1
- https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/main/unitree_go2/README.md
- https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/main/unitree_go2/go2.xml
- https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/main/unitree_go2/scene.xml
- https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/main/unitree_go1/README.md
- https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/main/unitree_g1/README.md
- https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/main/anybotics_anymal_c/README.md
- https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/main/unitree_h1/README.md
- https://github.com/Helpforce-AI/policy-crosscheck
- https://api.github.com/repos/Helpforce-AI/policy-crosscheck/git/trees/main?recursive=1
- https://api.github.com/repos/Helpforce-AI/policy-crosscheck/commits?per_page=1
- https://raw.githubusercontent.com/Helpforce-AI/policy-crosscheck/main/crosscheck/mujoco_engine.py
- https://huggingface.co/Xianliti/Go2-walking
- https://huggingface.co/api/models/Xianliti/Go2-walking
- https://huggingface.co/Xianliti/Go2-walking/raw/main/params/deploy.yaml
- https://huggingface.co/happynood/quant-control-bench-policies
- https://github.com/wty-yy/go2_rl_gym (redirects to go2_rl_lab)
- https://api.github.com/repos/wty-yy/go2_rl_gym/license
- https://api.github.com/repos/unitreerobotics/unitree_rl_mjlab/git/trees/main?recursive=1
- https://api.github.com/repos/Improbable-AI/walk-these-ways/git/trees/master?recursive=1
- https://api.github.com/repos/Improbable-AI/walk-these-ways/license
- https://api.github.com/repos/apirrone/Open_Duck_Mini_Runtime/git/trees/main?recursive=1
- https://api.github.com/repos/apirrone/Open_Duck_Playground/git/trees/main?recursive=1
- Web search result pages (used only to discover candidates): Berkeley Humanoid Lite sim2sim query; Go2 pretrained ONNX MuJoCo query; Hugging Face Go1/Go2 playground query.
