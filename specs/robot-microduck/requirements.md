# Robot adapter: Microduck — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `RBT` · **Owner role:** robot integration engineer · **Milestones:** M-01, M-03, M-05, M-21 · **Capabilities covered:** ROB-01, ROB-03, ROB-19, DATA-07
**Related:** ADR-0003, ADR-0005, ADR-0010, ADR-0012; `specs/api-contracts/robot-model.schema.json`, `specs/api-contracts/policy-artifact.schema.json`; `docs/architecture/CONVENTIONS.md`; DEC-009

Every upstream value below was **read from upstream files on 2026-11-11 and is to be confirmed in M-01**. None has been loaded or run in MuJoCo by this project.

## Upstream facts this module relies on (to be confirmed in M-01)

| Fact | Value as read |
|---|---|
| Model location | `pollen-robotics/microduck_rl`, `src/mjlab_microduck/robot/microduck/`, 38 STL meshes under `assets/` |
| Variants | `robot_walk.xml` (feet-only floor collision), `robot_groundcontact.xml` (adds body and head collision), `robot_allcollisions.xml`, plus `*_rollers` / `*_backlash` twins |
| Actuated joints (order) | `left_hip_yaw, left_hip_roll, left_hip_pitch, left_knee, left_ankle, neck_pitch, head_pitch, head_yaw, head_roll, right_hip_yaw, right_hip_roll, right_hip_pitch, right_knee, right_ankle` (14) + floating base |
| Mass / size | 0.737 kg summed from the XML; about 25 cm tall; standing trunk height about 0.117–0.125 m |
| Timing | timestep 0.005 s, decimation 4, control 50 Hz |
| Actuators | MJCF position actuators (`kp 0.55`, force range ±0.96); training and default upstream inference replace them with the BAM XL330 voltage model |
| Policies | Hugging Face `pollen-robotics/microduck-policies` (tagged apache-2.0), ONNX, `obs_len` 61, `action_len` 14, 50 Hz; `velstand.onnx` is the default walking slot |
| Licences | code and MJCF Apache-2.0; **STL meshes CC BY-NC-SA 4.0** |
| Locked versions | Python 3.12, mujoco 3.10.0, onnxruntime 1.24.4, numpy 2.4.1 |

## Scope
- **In scope:** fetching and verifying upstream assets; the `RobotModel` and `PolicyArtifact` manifests for Microduck; observation assembly; action application; actuator-model configuration; reset poses; robot bounds and fall-detector defaults; the push-target collision modification; licence obligations for robot assets.
- **Out of scope:** the stepping loop and perturbations (`specs/physics-runtime`); fall decisions and reports (`specs/evaluation`); proxies (`specs/xr-interactions`); training (`specs/rl-training`); other robots (M-21).

## Requirements

### REQ-RBT-001 — Assets fetched at a pinned revision and verified
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0010 rule 2, ADR-0012); owner requirement (DEC-009)
- **Intent:** The exact upstream model and policy files in use are known, and nothing third-party is committed.
- **Actor / trigger:** Developer runs the asset fetch command.
- **Preconditions:** Network access; committed manifests naming source URL, revision and digests.
- **Behaviour:** The system SHALL download the Microduck model directory and the named policy files at the revisions pinned in the manifests into a git-ignored directory, compute the SHA-256 of every file, and refuse to load any file whose digest differs from its manifest entry.
- **Errors and negative cases:** Missing file, digest mismatch or unreachable source → clear error naming the file; nothing is loaded. Running with an unpinned ("latest") revision is not possible.
- **Data contract:** `robot-model.schema.json` → `source`, `assets[]`, `model_digest`; `policy-artifact.schema.json` → `file`, `digest`, `origin.source`.
- **Acceptance:**
  - **AC-RBT-001A** Given a clean checkout When the fetch command runs Then all listed files exist locally, digests match, and `git status` shows no new tracked or untracked-but-unignored files.
  - **AC-RBT-001B** (negative) Given one mesh file altered by one byte When the model is loaded Then loading fails naming that file.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Upstream repositories stay available at the pinned revisions; Hugging Face files are downloadable without an account (reported, not verified).

### REQ-RBT-002 — Manifest agrees with the compiled model
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation; upstream fact
- **Intent:** The manifest is checked against what MuJoCo actually loads, not against a README.
- **Actor / trigger:** Model load.
- **Preconditions:** Assets verified (REQ-RBT-001).
- **Behaviour:** The system SHALL compare the compiled model with the `RobotModel` manifest — root body, joint names and order, joint ranges, actuator names and joints, sensor names, `physics_timestep_s`, total mass — and fail the load on any difference. `physical.total_mass_kg` and `nominal_base_height_m` SHALL be values computed from the compiled model, with `measured_from` saying so.
- **Errors and negative cases:** Any mismatch aborts with a list of differing fields.
- **Data contract:** `robot-model.schema.json` → `frames`, `timing`, `joints`, `actuators`, `sensors`, `physical`.
- **Acceptance:**
  - **AC-RBT-002A** Given the upstream model When loaded Then 14 actuated joints in the order listed above plus one free joint are found, timestep is 0.005 s, and total mass is within 5 % of 0.737 kg (difference explained in evidence if non-zero).
  - **AC-RBT-002B** (negative) Given a manifest with two joint names swapped Then load fails naming both joints.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Values as read from upstream.

### REQ-RBT-003 — Model variant recorded per policy
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (ADR-0005, MILESTONES M-01 risk)
- **Intent:** A policy runs on the model variant it was trained on.
- **Actor / trigger:** A policy is bound to a run.
- **Preconditions:** `PolicyArtifact` manifest exists.
- **Behaviour:** The system SHALL record, for each policy, which upstream model variant and scene it was trained on (in the policy manifest, with the evidence source), SHALL use `mjcf_entry` matching that variant when the policy is bound, and SHALL refuse a policy/variant pairing not listed as verified unless the run is explicitly flagged off-nominal, in which case the run carries the evidence label `UNVERIFIED`.
- **Errors and negative cases:** Variant unknown for a policy → the policy is usable only in flagged off-nominal runs.
- **Data contract:** `policy-artifact.schema.json` → `io_verification`, `extensions` (variant field: see Open questions); `robot-model.schema.json` → `mjcf_entry`.
- **Acceptance:**
  - **AC-RBT-003A** Given `velstand` (upstream provenance: task `Mjlab-VelStand-Rough-Backlash-MicroDuck`) When bound Then the run manifest's `model_digest` is that of the variant recorded for it.
  - **AC-RBT-003B** (negative) Given a policy with no recorded variant When bound without the off-nominal flag Then the run is refused.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Only `velstand`'s training task is known from upstream; others must be established in M-01.

### REQ-RBT-004 — Observation vector assembled in the upstream layout
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** upstream fact (read from `scripts/infer_policy.py`, to be confirmed in M-01)
- **Intent:** The policy sees exactly what it was trained to see.
- **Actor / trigger:** Each policy step.
- **Preconditions:** Model loaded; policy manifest with `observation.total_dim: 61`.
- **Behaviour:** The system SHALL build a 61-element float32 observation in this order: (1) base angular velocity, 3, rad/s, from sensor `imu_ang_vel`; (2) projected gravity, 3, the unit vector `[0,0,−1]` rotated into the trunk frame by the inverse trunk orientation; (3) joint position minus default pose, 14, rad, joint order above; (4) joint velocity, 14, rad/s; (5) previous action, 14; (6) command, 13: `[vx, vy, yaw_rate, neck_pitch, head_pitch, head_yaw, head_roll, body_x, body_y, body_z, body_roll, body_pitch, body_yaw]`. `ScenarioSpec` velocity command fills the first three command slots (`forward_mps`, `lateral_mps`, `yaw_rate_radps`); the remaining ten are 0 unless a later requirement defines them. No history stacking; normalisation is inside the ONNX file.
- **Errors and negative cases:** `total_dim` in the manifest or the ONNX input shape ≠ 61 → refuse to run. Any non-finite observation element → run error (REQ-PHY-012).
- **Data contract:** `policy-artifact.schema.json` → `observation.channels[]`, `observation.normalizer: embedded_in_model`.
- **Acceptance:**
  - **AC-RBT-004A** Given the robot at default pose, at rest, upright, zero command Then elements 0–2 ≈ 0, 3–5 ≈ `[0,0,−1]`, 6–19 ≈ 0, 20–33 ≈ 0, 34–47 = 0, 48–60 = 0, each within 1e-6 of the reference script's values for the same state.
  - **AC-RBT-004B** (negative) Given an ONNX file whose input dimension is 51 (legacy layout) Then binding fails with a dimension error.
- **Verification:** unit + integration — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Layout as read; the 10 non-velocity command slots being zero for walking is an assumption checked against the reference script.

### REQ-RBT-005 — Actions applied as position targets around the default pose
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** upstream fact (read from upstream, to be confirmed in M-01)
- **Intent:** Policy output drives the actuators the way upstream does.
- **Actor / trigger:** Each policy step.
- **Preconditions:** Policy output of length 14.
- **Behaviour:** The system SHALL set joint position targets to `default_joint_pos_rad + action × scale` with `scale = 1.0`, in the joint order above, with default pose `[0, −0.0873, −0.4579, −0.0049, 0.4530, 0.3491, 0.3491, 0, 0, 0, 0.0873, 0.4579, 0.0049, −0.4530]` rad, and hold them for `control_decimation` physics steps. No clipping is applied unless `action.clip` is set in the manifest.
- **Errors and negative cases:** Output length ≠ 14 or non-finite output → run error.
- **Data contract:** `policy-artifact.schema.json` → `action` (`kind: joint_position_offset`, `joint_order`, `scale`, `default_joint_pos_rad`).
- **Acceptance:**
  - **AC-RBT-005A** Given a zero action Then the 14 targets equal the default pose exactly.
  - **AC-RBT-005B** (negative) Given a policy output containing NaN Then the run ends with `status: error` before any target is written.
- **Verification:** unit — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Default pose values as read from the upstream script.

### REQ-RBT-006 — Adapter matches the upstream reference script
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** architect recommendation (MILESTONES M-01, A-3)
- **Intent:** The observation/action layout is verified against behaviour, not against reading code.
- **Actor / trigger:** M-01 verification run.
- **Preconditions:** Upstream `infer_policy.py` runs unmodified on the Linux host (it imports Unix-only modules, so this check is Linux-only).
- **Behaviour:** The system SHALL provide a comparison that, from the same initial state and command, feeds the adapter and the upstream script the same simulation and reports the largest absolute action difference over 500 consecutive control steps; the policy manifest's `io_verification.status` SHALL be `MATCHES_UPSTREAM_REFERENCE` only if that difference is ≤ 1e-5, and `UNVERIFIED` otherwise.
- **Errors and negative cases:** If the reference script cannot be run, status stays `UNVERIFIED` and every run with that policy carries the label `UNVERIFIED`.
- **Data contract:** `policy-artifact.schema.json` → `io_verification`.
- **Acceptance:**
  - **AC-RBT-006A** Given `velstand.onnx` and a forward command When compared for 500 control steps Then max |Δaction| ≤ 1e-5, or the difference is explained in evidence and status remains `UNVERIFIED`.
  - **AC-RBT-006B** (negative) Given the adapter with two observation channels deliberately swapped Then the comparison reports a difference above 1e-5.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** The upstream script is the oracle; its own correctness is assumed.

### REQ-RBT-007 — Actuator model declared and honoured
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** upstream fact (BAM model used in training; `--no-bam` is "NOT the actuator the policy was trained with"); architect recommendation
- **Intent:** Nobody mistakes off-nominal actuation for the trained configuration.
- **Actor / trigger:** Model load and run start.
- **Preconditions:** Manifest `actuation` block.
- **Behaviour:** The system SHALL state in the manifest which actuator model is in use (`mjcf_native` or `external_actuator_model` with library name, version and source) and whether it matches policy training (`yes` / `no` / `UNVERIFIED`), SHALL copy that statement into every run's evidence labels (`UNVERIFIED` when not `yes`), and SHALL NOT describe walking performance as the policy's nominal behaviour when it is not `yes`.
- **Errors and negative cases:** External actuator library missing or failing to import → load fails unless the run is explicitly started in `mjcf_native` mode, which is labelled off-nominal.
- **Data contract:** `robot-model.schema.json` → `actuation`.
- **Acceptance:**
  - **AC-RBT-007A** Given M-01 runs with and without the external actuator model Then the evidence file records commanded vs achieved speed and fall count for both, and the manifest states which matches training.
  - **AC-RBT-007B** (negative) Given `matches_policy_training: no` Then every `EvaluationRun` from that configuration includes `UNVERIFIED` in `evidence_labels`.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Whether the BAM library installs standalone, its licence, and Windows support are unverified (RISK register; ADR-0012 open items).

### REQ-RBT-008 — Policy manifest and origin label
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** owner requirement (CLAUDE.md: record policy hashes; never disguise checkpoint swapping as learning); architect recommendation (ADR-0011)
- **Intent:** Every policy file is identified and honestly labelled.
- **Actor / trigger:** A policy is registered or bound.
- **Preconditions:** Policy file fetched.
- **Behaviour:** The system SHALL require a `PolicyArtifact` manifest for every policy, verify the file digest at bind time, and label every Microduck policy obtained from upstream `origin.kind: upstream_pretrained` with its source URL and revision. The label is copied to each run manifest (`policy.origin_kind`).
- **Errors and negative cases:** Digest mismatch → refuse. A manifest claiming `trained_here` without a `training_job_id` fails schema validation.
- **Data contract:** `policy-artifact.schema.json`; `evaluation-run.schema.json` → `policy`.
- **Acceptance:**
  - **AC-RBT-008A** Given `velstand.onnx` When bound Then the run manifest records its digest and `origin_kind: upstream_pretrained`.
  - **AC-RBT-008B** (negative) Given a policy file replaced by another of the same name When bound Then binding fails on digest.
- **Verification:** contract + integration — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** The policy repository's licence statement (tagged apache-2.0, empty model card) is read directly in M-01.

### REQ-RBT-009 — Asset licences recorded and attributed
- **Status:** PROPOSED · **Milestone:** M-01 · **Provenance:** owner requirement (CLAUDE.md: asset provenance); architect recommendation (ADR-0012)
- **Intent:** Licence obligations travel with the assets.
- **Actor / trigger:** Manifest authoring; any build that displays or bundles the robot.
- **Preconditions:** Licence texts read directly at the pinned revision.
- **Behaviour:** The system SHALL record in the robot manifest the licence of each asset class (`asset_licenses`: MJCF XML Apache-2.0; `assets/*.stl` CC BY-NC-SA 4.0 with obligations "attribution to Pollen Robotics with source link; non-commercial; adaptations share-alike"), SHALL list each in `docs/references/PROVENANCE_REGISTER.md`, and SHALL NOT place any mesh or mesh-derived file in a tracked path.
- **Errors and negative cases:** A repository check fails if a file matching the mesh patterns or `*.onnx` is tracked.
- **Data contract:** `robot-model.schema.json` → `asset_licenses`, `source`.
- **Acceptance:**
  - **AC-RBT-009A** Given the Microduck manifest Then `asset_licenses` contains an entry for the STL pattern with `license_spdx: CC-BY-NC-SA-4.0` and its obligations.
  - **AC-RBT-009B** (negative) Given an STL file added to a tracked directory When the repository check runs Then it fails.
- **Verification:** contract + manual licence reading — Linux dev host — evidence in `.sdd/changes/<M-01 change>/evidence.md`
- **Risk / assumption:** Commercial use is not permitted by the mesh licence (RISK-002); owner decision before any commercial phase.

### REQ-RBT-010 — Deterministic policy inference
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0008 consequences)
- **Intent:** Same observation, same action, every time on the same machine.
- **Actor / trigger:** Each policy step.
- **Preconditions:** ONNX Runtime CPU execution provider.
- **Behaviour:** The system SHALL run inference on the CPU provider with a fixed, single-threaded (or otherwise order-fixed) configuration such that identical inputs give bit-identical outputs across processes on the same machine and library versions, and SHALL record the ONNX Runtime version in `RuntimeInfo`.
- **Errors and negative cases:** If bit-identical output cannot be achieved, this is recorded as a defect and replay checks fall back to `within_tolerance` with the cause stated.
- **Data contract:** `common.schema.json#/$defs/RuntimeInfo` → `onnxruntime`.
- **Acceptance:**
  - **AC-RBT-010A** Given 1 000 recorded observations When inferred in two separate processes Then all outputs are bit-identical.
  - **AC-RBT-010B** (negative) Given a GPU execution provider is present on the machine Then it is not selected unless explicitly configured, and the manifest records the provider used.
- **Verification:** unit — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** onnxruntime 1.24.4 single-threaded CPU inference is deterministic; to be observed.

### REQ-RBT-011 — Named reset poses
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** upstream fact (keyframes INIT, STAND, SIT, FOLD; reset trunk height 0.125 m — read from upstream, to be confirmed in M-01)
- **Intent:** Scenarios start from declared, reproducible robot states.
- **Actor / trigger:** Run start or reset (REQ-PHY-011).
- **Preconditions:** Model loaded.
- **Behaviour:** The system SHALL expose reset poses by name in the manifest, with `default` defined as the default joint pose with the trunk upright at the upstream reset height, each sourced from an MJCF keyframe or an explicit `qpos`, and SHALL initialise `last_action` to zero on reset.
- **Errors and negative cases:** A reset pose whose `qpos` length differs from the model's is rejected at load.
- **Data contract:** `robot-model.schema.json` → `reset_poses`.
- **Acceptance:**
  - **AC-RBT-011A** Given `reset_pose: default` Then joint positions equal the default pose and trunk height equals the manifest value within 1e-9 m at step 0.
  - **AC-RBT-011B** (negative) Given an explicit `qpos` of the wrong length Then manifest load fails.
- **Verification:** unit — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Which upstream keyframe corresponds to a walking start is confirmed in M-01.

### REQ-RBT-012 — Robot bounds profile scaled to Microduck
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006 layer 2); upstream fact for command ranges (training ranges vx ±0.4, vy ±0.3, yaw ±1.0)
- **Intent:** Scenario limits fit a 0.74 kg robot, not a generic one.
- **Actor / trigger:** Manifest authoring; scenario validation.
- **Preconditions:** Total mass known (REQ-RBT-002).
- **Behaviour:** The system SHALL ship a `bounds_profile` for Microduck with a written `rationale` for each limit. Starting values (architect placeholders, each `TBD - needs measurement (M-03)` except command): `max_external_force_n` 15 (about 2× body weight of 7.2 N); `max_impulse_n_s` 1.5 (upstream topple pushes reach 1.2 m/s ≈ 0.88 N·s); `ground_friction_mu_range` [0.05, 2.0]; `max_payload_kg` 0.3; `max_slope_rad` 0.3; `gravity_magnitude_range_mps2` [1.0, 20.0]; `max_command` forward 0.4 m/s, lateral 0.3 m/s, yaw 1.0 rad/s. Changing any limit changes `bounds_profile_digest`.
- **Errors and negative cases:** A scenario exceeding any limit is rejected with path, value and limit (REQ-PHY-013).
- **Data contract:** `robot-model.schema.json` → `bounds_profile`.
- **Acceptance:**
  - **AC-RBT-012A** Given a 3 N, 0.2 s pulse Then it validates (0.6 N·s ≤ 1.5 N·s; 3 N ≤ 15 N).
  - **AC-RBT-012B** (negative) Given a 110 N pulse Then it is rejected with a message stating the limit and that 110 N is about 15× the robot's weight.
- **Verification:** unit — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Placeholder limits may be too tight or too loose; adjusted from the M-03 force sweep and versioned.

### REQ-RBT-013 — Fall-detector defaults with stated sources
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** upstream fact (stand-and-walk task: fallen if tilt > 40° or z < 0.08 m; recovered if tilt < 25° and z > 0.09 m — read from upstream, to be confirmed in M-01)
- **Intent:** Fall thresholds are data with provenance, not constants buried in code.
- **Actor / trigger:** Manifest authoring; detector initialisation.
- **Preconditions:** none.
- **Behaviour:** The system SHALL carry in the manifest: `max_tilt_rad` 0.698 (40°), `min_base_height_m` 0.08, `recovery_tilt_rad` 0.436 (25°), `recovery_min_base_height_m` 0.09, `illegal_contact_bodies` (empty for the feet-only variant; body list for variants with body collision), `confirm_time_s` and `recovery_stable_time_s` (`TBD - needs measurement (M-03)`; starting values 0.1 s and 1.0 s), and a `threshold_source` naming, per value, upstream config, measurement or placeholder.
- **Errors and negative cases:** A detector profile without `threshold_source` fails the repository check.
- **Data contract:** `robot-model.schema.json` → `fall_detector`.
- **Acceptance:**
  - **AC-RBT-013A** Given the Microduck manifest Then each threshold has a source entry and the four upstream-derived values equal those above.
  - **AC-RBT-013B** (negative) Given a threshold changed without changing `fall_detector_id` or version Then the repository check fails.
- **Verification:** contract — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Upstream thresholds were designed for training termination, not evaluation; checked against a hand-labelled run set (MILESTONES C-3).

### REQ-RBT-014 — Push-target collision shapes that cannot change walking
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005); upstream fact (walking model has floor collision only on the feet)
- **Intent:** A hand can touch the robot's body without altering how the policy walks.
- **Actor / trigger:** Model build for a scenario with `embodied.enabled` or spawned objects.
- **Preconditions:** ADR-0005 approved.
- **Behaviour:** The system SHALL add primitive collision shapes to the trunk and head bodies using a dedicated collision bit so that they collide only with interaction proxies and spawned objects — never with the floor or the robot's own geoms — SHALL add no mass or inertia, SHALL list the change in `RobotModel.local_modifications`, and SHALL list the bodies in `collision.pushable_bodies`.
- **Errors and negative cases:** If the identity test below fails, the modification is rejected and embodied push is unavailable for that variant.
- **Data contract:** `robot-model.schema.json` → `local_modifications`, `collision`.
- **Acceptance:**
  - **AC-RBT-014A** Given the modified and unmodified models, the same spec, seed and policy, and no proxy or object present When each runs 20 s Then the final-state digests are identical and every per-step `qpos` is bit-identical.
  - **AC-RBT-014B** (negative) Given the modified model When the robot lies on the floor Then no contact exists between a push-target shape and the floor.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Adding geoms does not change MuJoCo's solver ordering for existing contacts; the identity test is the proof.

### REQ-RBT-015 — Robot adapter contract that a second robot can pass
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX with three robots) · **Milestone:** M-21 · **Provenance:** owner requirement (DEC-012: other robots stay in the roadmap); architect recommendation (ADR-0010)
- **Intent:** Microduck is the first robot, not a special case; adding another robot is a matter of passing a fixed set of tests.
- **Actor / trigger:** A maintainer adds a robot adapter (manifest, assets, policy manifest, observation/action code).
- **Preconditions:** The Microduck adapter passes every requirement in this module; a candidate robot with assets under a licence that permits the intended use.
- **Behaviour:** The system SHALL provide a robot-independent adapter contract test suite that checks, for any adapter: manifest validates against `robot-model.schema.json` and agrees with the compiled model (as REQ-RBT-002); assets are fetched at a pinned revision with verified digests and recorded licences (REQ-RBT-001, REQ-RBT-009); observation and action dimensions and order match the policy manifest (REQ-RBT-004, REQ-RBT-005); inference is deterministic (REQ-RBT-010); a bounds profile and fall-detector profile are present with stated sources (REQ-RBT-012, REQ-RBT-013); and the nominal-sanity suite passes with the adapter's policy. A robot SHALL be selectable in a scenario only if its adapter passes this suite. No module outside `robots/<name>/` SHALL contain robot-specific constants.
- **Errors and negative cases:** An adapter failing any contract test is not registered and cannot be named in a `ScenarioSpec`. A robot whose assets have no licence, or a licence that forbids the intended use, is not added.
- **Data contract:** `robot-model.schema.json`, `policy-artifact.schema.json`.
- **Acceptance:**
  - **AC-RBT-015A** Given a second robot adapter with a permissively licensed model and policy When the contract suite runs Then every test passes and a scenario naming that robot validates and runs.
  - **AC-RBT-015B** (negative) Given an adapter whose observation dimension differs from its policy manifest When the contract suite runs Then registration is refused naming the mismatch.
  - **AC-RBT-015C** (negative) Given the product source When searched for Microduck joint names or thresholds outside `robots/microduck/` and its manifests Then none are found.
- **Verification:** contract + integration — Linux dev host, headless — evidence in `.sdd/changes/<M-21 change>/evidence.md`
- **Risk / assumption:** Robots with different actuation (torque control, different observation families) may need the contract widened; that is a schema minor version, decided at M-21.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-RBT-01 | Default environment installs only inference dependencies (no PyTorch, Warp, mjlab, CUDA libraries) | Installed environment size `TBD - needs measurement (M-01)`; must fit the host's free disk | Size of the environment directory after install |
| NFR-RBT-02 | Policy inference time per step, CPU | `TBD - needs measurement (M-01)`; must be well under the 20 ms control period | Timed loop over 10 000 inferences |
| NFR-RBT-03 | Library versions equal upstream's lock (mujoco 3.10.0, onnxruntime 1.24.4, numpy 2.4.1, Python 3.12) | Exact match, recorded in `RuntimeInfo` | Environment report at run start |
| NFR-RBT-04 | Nominal walking without disturbance | 0 falls in 20 seeds × 20 s (MILESTONES C-1) | M-03 nominal-sanity suite |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-RBT-001 | ROB-01 | M-01 | integration | IMPLEMENTED; TESTED_ON_LINUX (pinned revisions, SHA-256 verified fetch) (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-002 | ROB-01 | M-01 | integration | PARTIAL: loads with 14 joints and mass 0.7372 kg; full manifest-vs-model comparison not itemised (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-003 | ROB-01, ROB-03 | M-01 | integration | PARTIAL: backlash variant found necessary and used; per-policy variant record and refusal not itemised (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-004 | ROB-03 | M-01 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (adapter matches upstream (obs diff 3.9e-7, 61 inputs)) (evidence: CHG-20261122-m01-microduck-cpu, CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RBT-005 | ROB-03 | M-01 | unit | IMPLEMENTED; TESTED_ON_LINUX (adapter matches upstream script (action diff 3.9e-7 over 500 steps)) (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-006 | ROB-03 | M-01 | integration | IMPLEMENTED; TESTED_ON_LINUX (500-step comparison met 1e-5, max action diff 3.9e-7) (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-007 | ROB-03, ROB-02 | M-01 | integration | PARTIAL: BAM actuator model used and effect recorded; label copied into runs not itemised (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-008 | ROB-03, ROB-13 | M-01 | contract + integration | PARTIAL: registry verifies digest and origin; copy of origin into run manifests not itemised (evidence: CHG-20261122-m11-suites-registry, CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-009 | ROB-01, DATA-12 | M-01 | contract + manual | IMPLEMENTED; TESTED_ON_LINUX (licence table recorded; STL meshes not committed or bundled) (evidence: CHG-20261122-m01-microduck-cpu, CHG-20261122-m24-share-export) (reconciled 2026-12-01) |
| REQ-RBT-010 | ROB-03, SIM-07 | M-03 | unit | IMPLEMENTED; TESTED_ON_LINUX (identical runs give identical digests across processes) (evidence: CHG-20261122-m01-microduck-cpu, CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-RBT-011 | ROB-01 | M-03 | unit | PARTIAL: keyframes INIT/STAND/SIT/FOLD exist; manifest default pose naming not itemised (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-RBT-012 | SIM-06, ROB-01 | M-03 | unit | IMPLEMENTED; TESTED_ON_LINUX (bounds 15 N, 3 N·s, payload 0.3 kg, terrain limits enforced (impulse differs from spec placeholder)) (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m15-terrain-places) (reconciled 2026-12-01) |
| REQ-RBT-013 | ROB-06 | M-03 | contract | PARTIAL: detector implemented with 0.1 s confirm; hand-label check (C-3) NOT RUN; manifest fields not itemised (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-RBT-014 | ROB-04, ROB-01 | M-05 | integration | IMPLEMENTED; TESTED_ON_LINUX (six push-target boxes; bit-identical only with sparse Jacobian; more bodies than trunk and head) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-RBT-015 | ROB-19, DATA-07 | M-21 | contract + integration | IMPLEMENTED: contract tests over three robots (Microduck, Unitree G1, Unitree Go2); TESTED_ON_LINUX; headset and Windows NOT RUN (evidence: CHG-20261201-m21-robots) (2026-12-01) |

## Open questions
- Which model variant and scene was each upstream policy trained on (known only for `velstand`)? Settled in M-01; a dedicated manifest field is recommended (see report to the architect) instead of `extensions`.
- Does the BAM actuator library install and import without the training stack, on Linux and later on Windows, and under what licence?
- Do the upstream policies walk acceptably with native MJCF actuators? Measured in M-01; decides whether the actuator library is a hard dependency.
- The upstream runtime repository mentions fifteen servos while the RL model has 14 actuated joints; unexplained, to be checked in M-01.
- Are the ten non-velocity command slots (head and body pose offsets) to be exposed in scenarios later? Not in schema version 1.0.
