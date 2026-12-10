# Robot plug-in and scenario operator guide (M-21)

**Status:** describes the code as of 2026-12-01 (`TESTED_ON_LINUX` for Microduck, Unitree G1 and Unitree Go2). Nothing here is `TESTED_ON_WINDOWS` or `TESTED_ON_QUEST` for G1 or Go2. Bounds and fall thresholds of G1 and Go2 are **placeholders** (their manifests say so); they have not been calibrated with a margin scan.

Audience: an engineer adding a fourth robot, or a new scenario operator (a perturbation type). Read `CLAUDE.md` first: no GPU-required path, OS-neutral commands, never commit third-party assets, never copy code from `inspiration/`.

## 1. How a robot is found

`host/irsp/robots/registry.py` holds `MODULES = {robot_id: "irsp.robots.<module>"}`. `get(robot_id)` imports the module (`None` means `microduck`); `robot_of_policy(policy_id)` reads `assets/manifests/<policy_id>.policy.json` and returns its `robot_model_id`; `available()` lists robots whose manifest and MJCF entry file are present on disk. Scenarios name a robot in `robot.robot_model_id`; a policy that drives a different robot is rejected at validation.

Two ways to write a module:
- **Legged robot, PD torque, ONNX policy:** fill in a `LeggedSpec` and call `module_api(SPEC, globals())` (`robots/legged.py`). Worked examples: `robots/go2.py` (feed-forward policy) and `robots/g1.py` (LSTM policy with explicit `h`/`c` state, `recurrent=(1, 64)`).
- **Anything else (different actuator model, different policy I/O):** hand-write a module with the same API. `robots/microduck.py` is the original (BAM actuator model, 61-dim observation, `Microduck` class).

## 2. What a module must expose

`tests/unit/test_robots.py::test_manifests_and_interface` asserts the names marked (T). The rest are used by other code (`sim/runtime.py`, `server/sandbox.py`, `server/scene.py`, `cli.py`); `module_api` fills all of them for a `LeggedSpec`.

Constants: `ROBOT_ID`; `TIMESTEP`, `DECIMATION` (T; `TIMESTEP * DECIMATION` must equal 0.02 s, asserted); `JOINTS` (T, policy joint order), `NUM_ACTIONS` (T, must equal `len(JOINTS)` and the policy manifest's `action.dim`); `TRUNK` (T, must be in the manifest's `collision.pushable_bodies`); `SPAWN_Z`; `OBS_CHANNELS`, `OBS_SLICES` (T; channel names are what a `sensor_noise` perturbation targets); `DEFAULT_ACTUATOR` (T; `"pd"` for legged); `DEFAULT_POLICY` (T), `POLICY_IDS`; `VISUAL_GROUP` (T, geom group used to measure push targets); `STAGE` (T; `{"kind": "floor"|"bench", "distance_m", "label"}`, where the headset puts the robot; optional `pair_offset_m`); `PAIR_OFFSET` (T, side-by-side offset for two policies); `AUTHOR_SCALE` (text for the authoring prompt, empty for Microduck); `MODEL_DIR` (or `None`; `available()` checks `MODEL_DIR / mjcf_entry`); `EVAL_SCENE` (MJCF entry).

Functions: `robot_manifest()` (validated against `robot-model`), `robot_manifest_path()`, `policy_manifest(policy_id)`, `policy_file(policy_id)`, `verify_assets()` (digest check, returns the model digest), `verify_policy(policy_id)` (T), `build_manifests()`, `build_sim(scene, actuator, feet_priority, terrain, proxies, objects) -> Sim` (T). `Sim` (defined in `robots/microduck.py`) carries `model`, `data`, `bam`, `scene`, `foot_geoms`, `floor_geom`.

`Robot(sim, policy_id)` instance API: `reset(x, y, yaw)`, `set_command(vx, vy, wz)`, `policy_step()`, `physics_step()` (one physics step; callers loop `DECIMATION` times), `observation()`, `tilt()`, `heading()`, `base_pos()`, `base_height()`, `state_finite()`, `state_digest()`, plus the attributes the operators write to: `trunk` (body id), `obs_hook`, `torque_scale`, `friction_scale`, `action_delay_steps`, `physics_steps`.

## 3. Adding a legged robot, step by step

1. **Licence check first.** Read the LICENSE of the code, the MJCF, the meshes and the policy separately. Microduck code is Apache-2.0 but its STL meshes are CC BY-NC-SA 4.0; G1 meshes and policy ship in a BSD-3-Clause repository with no separate licence (recorded as "not separately confirmed" in `g1.py`). Put what you find into `source.notes` and `asset_licenses` (the `robot-model` schema requires them). Non-commercial or unclear terms must be stated in the manifest and in the attribution, not hidden.
2. **Pin the archive.** Add a tuple to `ROBOT_ARCHIVES` in `scripts/fetch_assets.py`: `(github repo, full commit sha, folder name "<repo>@<short sha>", sha256 of the .tar.gz, note)`. Compute the archive digest once from `https://codeload.github.com/<repo>/tar.gz/<sha>`. The fetcher refuses a digest mismatch, refuses symlinks, absolute paths and `..` in the archive, and extracts under `assets/upstream/` (git-ignored). Run `uv run python scripts/fetch_assets.py --robots`. A policy that is not already ONNX needs a one-off conversion like `scripts/convert_g1_policy.py` (see section 5).
3. **Write `robots/<name>.py`.** Copy `go2.py` (stateless policy) or `g1.py` (LSTM). Fill in, from the authors' own deploy loop and nothing else: joint order, `default_q`, `kp`/`kd`, `action_scale`, `timestep`/`decimation`, `obs_channels` and `obs_builder(robot)` (same scaling and order as training), `torque_limit` if the authors' loop clips torque, `zero_joint_damping` if they zero it, `trunk`, `foot_bodies`, `visual_group`, `spawn_z`, `stage`, `author_scale`, `policies` and `default_policy`. Set `bounds_profile` and `fall_detector` as labelled placeholders until a margin scan (`uv run irsp eval margin ...`) supports them. Call `module_api(SPEC, globals())` last.
4. **Register it:** add the id to `MODULES` in `registry.py`.
5. **Generate manifests:** `uv run irsp assets manifest` rewrites `assets/manifests/<robot>.robot.json` and `<policy>.policy.json` (asset digests, joint ranges, mass from the compiled model) and validates them against `specs/api-contracts/robot-model.schema.json` and `policy-artifact.schema.json`. `io_verification.status` is written as `UNVERIFIED`; put your evidence in the `io_note`. Then `uv run irsp assets verify`.
6. **Contact mapping for the live bench.** Copy `host/irsp/interaction/floor_push_g1.contact-mapping.json` (or `floor_push_go2...`), give it a new `contact_mapping_id` and `version`, scale `coupling.max_force_n` to the robot (G1: 80 N; Microduck: 5 N), and register it in `CURRENT` and `ROBOT_MAPPING` in `interaction/proxies.py`. Push targets need no hand-measuring: `measure_push_targets` computes box bounds from the robot's visual-group geoms. Once a version is in use, never edit it; archive it under `interaction/mappings/` (sessions record `id@version` and must replay).
7. **Authoring defaults.** Add a row to `ROBOT_DEFAULTS` in `host/irsp/authors/__init__.py`: `(default policy, neutral walk speed m/s, template push N, template backpack kg)`. `_system_prompt_for` and `_schema_for` then derive the LLM prompt (robot name, mass, `AUTHOR_SCALE`, policy enum) and the offline template author uses the same defaults. The LLM only drafts; `scenario.py` still validates.
8. **Attribution and other per-robot tables** (these are not derived from the module):
   - `ATTRIBUTION` in `host/irsp/server/scene.py` (shown in the viewer).
   - `height_m` in `host/irsp/authors/places.py` (photo-derived step and curb checks).
   - Nothing for policy ids: give the module a `POLICY_IDS` list (`LeggedSpec.policies` does this); `policies.upstream_ids()` and the live bench's allowed list are derived from it (since 2026-12-01).
   - Client: desktop camera framing in `client/src/viewer.ts` (`loadRobot`: view scale and look-at height per robot id) and the thumbstick walk scale in `client/src/xr.ts` (`handleButtons`).
   - Panel ranges need nothing: `connectors.drivers_for(robot_id)` takes walk/turn ranges and the push size from the bounds profile.
   - `WALK` and `MIN_TRAVEL` dicts in `tests/unit/test_robots.py`, and `OTHERS` in `tests/unit/test_multi_robot.py`.
9. **Run the contract tests:** `uv run pytest tests/unit/test_robots.py tests/unit/test_multi_robot.py -q`. For each robot they check: interface and 0.02 s control period; stands 2 s, walks 4 s, two runs have equal state digests, travel distance; a scenario runs deterministically, an over-limit force is **rejected**, and another robot's policy is rejected; idle proxies leave the robot bitwise unchanged; a controller press respects the contact ceiling and the session replays bit for bit; the offline author scales pushes to the robot; suites, compare and promotion refuse mixed robots. A robot whose assets are not fetched is skipped, not passed: check the skip count.

## 4. Pitfalls found in the code

- **Control period is 0.02 s** (50 Hz). `TIMESTEP * DECIMATION` must be exactly that (Microduck 0.005 x 4, Go2 0.005 x 4, G1 0.002 x 10); the test asserts it and the manifests record `control_hz`.
- **Sparse Jacobian.** The live bench adds proxy bodies and parked object slots. With MuJoCo's dense path they change the robot's numerics even when idle, so `configure_model` (`proxies.py`) sets `mjJAC_SPARSE`, and the identity test compares against a plain model run with the same setting. Keep it.
- **MjSpec `ipos`.** `MjSpec` copies a new body's `pos` into `ipos`, so a body added at a park position has its centre of mass metres away. New bodies (objects, `interaction/objects.py`) set `ipos` explicitly. The proxies deliberately do not (slide-only, and changing it would change the model of every recorded session); do not "fix" that.
- **Nothing in the model file is edited on disk.** Timestep, damping and terrain are changed at compile time in `build_sim`; the manifest's `local_modifications` says so. The model digest covers the files as fetched.
- **Replay needs identical digests.** `evaluation/runs.py::replay` refuses to run if the policy or model digest changed since the run.
- **Do not mix robots.** Observation layout, joint order and bounds differ; policies are tied to one robot via `robot_model_id`. Retraining and promotion are Microduck-only (`policies.promote` raises otherwise).
- **Licences.** Fetch at pinned revisions, never commit `assets/upstream/`, keep the upstream copyright and licence files with any redistribution (bundles, share pages), and keep the attribution current. Check for non-commercial terms.
- **Honest labels.** `matches_policy_training` is `UNVERIFIED` in generated manifests; "walks and stands in MuJoCo 3.10" is not evidence that the PD gains match training.

## 5. Policy conversion (LSTM example)

`scripts/convert_g1_policy.py` turns Unitree's TorchScript LSTM into ONNX with explicit state: inputs `obs`, `h`, `c`; outputs `actions`, `h_out`, `c_out`. It checks the pinned sha256 of `motion.pt`, exports, then compares with the original over 60 consecutive steps from zero state and keeps the file only if max |diff| < 1e-4 (recorded: 2.9e-6). It runs inside the training venv (`assets/upstream/train/venv`, built by `scripts/setup_training.py`, about 2.4 GB), because the host environment has no PyTorch. In `LeggedRobot`, setting `recurrent=(layers, hidden)` makes `policy_step` feed and update `h`/`c` and zero them in `reset`. The ONNX inputs must be ordered obs, h, c.

## 6. Adding a scenario operator (perturbation type)

An operator touches six places. Rejection, never clamping, is the rule (ADR-0006): out-of-bounds values raise `ScenarioRejected` with the limit and the offending value.

1. **Schema:** add a `$defs` entry (`"additionalProperties": false`, `id`, `type` const, required fields) and a `oneOf` reference in `specs/scenario-engine/perturbation.schema.json`. Update `requirements.md` there if behaviour is normative.
2. **Validation:** in `host/irsp/scenario.py` add the type to `SUPPORTED_PERTURBATIONS`, to the `DEFS` map in `validate_scenario` (so schema failures give specific messages), and an `elif t == "<type>":` branch in the perturbation loop. Robot-dependent limits come from `man["bounds_profile"]` (`max_external_force_n`, `max_impulse_n_s`, `max_payload_kg`, `max_command`, friction range, and so on); robot-independent limits are module constants (`MAX_NOISE_STD`, `MIN_STRENGTH`, ...). Check body and joint names against the robot (`robot.JOINTS`, manifest bodies).
3. **Application:** in `host/irsp/sim/runtime.py`, `run_trial` walks `plan.events`; `compile_plan` (scenario.py) turns each perturbation into an `Event(kind, start_step, end_step, params, pid)`. Add an `elif ev.kind == "<type>":` at the start step (and at the end step if it is timed) and write a `perturbation_begin` journal entry with the values actually applied. Use the hooks the robot exposes (`torque_scale`, `friction_scale`, `action_delay_steps`, `obs_hook`) so every robot gets the operator. Anything random must use its own seeded stream (as `noise_rng` does) so replay stays bitwise.
4. **Size:** add a branch in `perturbation_size` (`host/irsp/adversary/common.py`) returning a fraction in [0, 1] of the limit. Without it the operator counts as size 0 for challenge scores and search objectives.
5. **Examples:** a valid file in `specs/scenario-engine/examples/` and a must-reject file in `specs/scenario-engine/examples/invalid/` (see `scenario.absurd-force.json`). `uv run python scripts/validate_contracts.py` checks both.
6. **Tests:** in `tests/unit/test_scenario.py` add an accept case, an out-of-limit rejection case and a determinism case (same seed, same final state digest); the `test_robots.py` scenario test runs on every robot.

Also consider: the offline and LLM authors (`authors/__init__.py` draft schema) only gain the operator if you add it there; it is not automatic.
