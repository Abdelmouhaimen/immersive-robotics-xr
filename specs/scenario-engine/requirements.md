# Scenario engine — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `SCN` · **Owner role:** simulation engineer · **Milestones:** M-03, M-05, M-06 · **Capabilities covered:** SIM-01, SIM-05, SIM-06, SIM-07, SIM-08, ROB-05
**Related:** ADR-0006 (scenario language), ADR-0003 (step-latched inputs), ADR-0005 (contact mapping), ADR-0008 (journal and replay), `scenario.schema.json`, `perturbation.schema.json`, `../api-contracts/robot-model.schema.json`, `../api-contracts/common.schema.json`, `docs/architecture/CONVENTIONS.md`

## Scope

- **In scope:** the `ScenarioSpec` document; the scenario compiler (schema, robot-bounds and semantic validation; canonical serialisation and digest; compilation to a MuJoCo model plus a perturbation schedule); the version-1 operator vocabulary; seeds and declared randomisation; the review-and-accept step; parameter explanations.
- **Out of scope:** who writes the document (`specs/agent-orchestrator`); how the compiled model is stepped (`specs/physics-runtime`); fall and recovery metrics (`specs/evaluation`); object grasp and throw behaviour (`specs/object-authoring`); terrain shapes and photo-derived geometry (`specs/perception-realto-sim`); the contact mapping itself (`specs/xr-interactions`).

### Version-1 vocabulary and where each bound comes from

Schema bounds are absolute sanity limits. Robot bounds come from `RobotModel.bounds_profile` and are tighter. Both are enforced; neither is ever applied by altering a value.

| Spec field or operator | Schema bound | Robot bound (field of `bounds_profile` unless stated) | First milestone |
|---|---|---|---|
| `robot.command`, `command_change.command` | ±5 m/s, ±5 m/s, ±10 rad/s | `max_command` | M-03 |
| `environment.gravity_mps2`, `gravity_change.gravity_mps2` | 3 numbers | `gravity_magnitude_range_mps2`; version 1 requires x = y = 0 and z < 0 | M-03 |
| `environment.ground.friction_mu`, `friction_change.friction_mu` | 0.01–3 | `ground_friction_mu_range` | M-03 |
| `environment.ground.slope_pitch_rad`, `slope_roll_rad` | ±0.6 rad | `max_slope_rad` | M-03 |
| `force_pulse.magnitude_n` | > 0, ≤ 1000 N | `max_external_force_n` | M-03 |
| `force_pulse` delivered impulse (derived from magnitude, duration, shape) | — | `max_impulse_n_s` | M-03 |
| `force_pulse.body`, `force_profile.body`, `payload.body` | string | must be in `RobotModel.collision.pushable_bodies` | M-03 |
| `payload.mass_kg` | > 0, ≤ 100 kg | `max_payload_kg` | M-03 |
| `force_profile.samples[*].force_n` and integrated impulse | ≤ 5000 samples, period ≤ 0.1 s | `max_external_force_n` per sample; `max_impulse_n_s` over the profile | M-05 |
| `sensor_noise` | std ≥ 0 | `channel` must exist in `PolicyArtifact.observation.channels`; numeric bound not yet defined (open question) | M-11 |
| `actuator_scale` | 0–1 | actuator names must exist in `RobotModel.actuators` | M-11 |
| `action_delay.delay_control_steps` | 0–10 | none | M-11 |
| `environment.objects[*]` | per `ObjectSpec` | defined in `specs/object-authoring` | M-09 |

### Proposed Microduck bounds — PLACEHOLDERS, to be confirmed in M-03

These are engineering starting points derived from values read in upstream files (total mass 0.737 kg computed from the upstream XML; weight ≈ 7.2 N). None has been run. Each is replaced by a value justified by M-01/M-03 measurements before the M-03 gate is assessed.

| `bounds_profile` field | Placeholder | Reasoning | Status |
|---|---|---|---|
| `max_external_force_n` | 15 N | ≈ 2.1 × body weight: enough to guarantee a topple, three orders of magnitude below the schema limit. The inspiration project's "110 N shove" would be ≈ 15 × this robot's weight and is rejected here. | PLACEHOLDER |
| `max_impulse_n_s` | 1.5 N·s | Equals a ≈ 2.0 m/s velocity change on 0.737 kg. Upstream's hardest training pushes set base velocity to 1.2 m/s (≈ 0.88 N·s), so the ceiling sits above the trained range without being unbounded. | PLACEHOLDER |
| `ground_friction_mu_range` | [0.05, 2.0] | Upstream randomises foot friction over 0.7–1.3; values below that are deliberate stress. The lower end avoids a numerically degenerate zero. | PLACEHOLDER |
| `max_payload_kg` | 0.2 kg | ≈ 27 % of body mass; upstream actuator force range is ±0.96 N·m and heavier loads are expected to fail trivially. | PLACEHOLDER |
| `max_slope_rad` | 0.26 rad (15°) | Upstream trains on flat or mildly rough ground; no slope evidence exists. | PLACEHOLDER |
| `gravity_magnitude_range_mps2` | [1.0, 20.0] | Covers "low gravity" and "heavy" requests while excluding zero and sign flips. | PLACEHOLDER |
| `max_command` | 0.4 m/s forward, 0.3 m/s lateral, 1.0 rad/s yaw | Upstream training command ranges (vx ±0.4, vy ±0.3, wz ±1.0), read from the training configuration. | PLACEHOLDER (source values read, not run) |

The push body name used in examples, `trunk_base`, is inferred from the upstream joint name `trunk_base_freejoint` and is **to be confirmed in M-01** against the loaded model.

Digest values inside the example files are illustrative strings, not computed digests.

## Requirements

### REQ-SCN-001 — A scenario is a declarative document
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (hard rule: LLM text is not executable code; SIM-06), architect recommendation (ADR-0006)
- **Intent:** Guarantee that nothing an author writes can be executed.
- **Actor / trigger:** Any author (person, template, model, search) submits a scenario to the compiler.
- **Preconditions:** None.
- **Behaviour:** The system SHALL accept a scenario only as a JSON document that validates against `scenario.schema.json`, and SHALL reject any document containing a key the schema does not define outside `extensions`. The compiler SHALL never read `extensions` or `intent_text` when building the model or schedule.
- **Errors and negative cases:** Unknown key, wrong type, non-JSON input, document larger than 1 MiB → rejected at the schema layer with no simulation side effect.
- **Data contract:** `scenario.schema.json` (all fields); `perturbation.schema.json`.
- **Acceptance:**
  - **AC-SCN-001A** Given `examples/scenario.side-push-low-friction.json` When it is submitted Then the schema layer passes.
  - **AC-SCN-001B** (negative) Given `examples/invalid/scenario.unknown-field.json`, whose extra key `script` holds a code-like string When it is submitted Then it is rejected at the schema layer and no model is built.
  - **AC-SCN-001C** (negative) Given two valid specs that differ only in `intent_text` and `extensions` When both are compiled Then the compiled model and schedule are identical.
- **Verification:** contract + unit — Linux development host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`. The schema half already runs in `scripts/validate_contracts.py`.
- **Risk / assumption:** A future operator could introduce a free-text field that code later interprets; every new field needs a review against this requirement.

### REQ-SCN-002 — Three validation layers, in fixed order
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006)
- **Intent:** Make validation predictable and its messages attributable to one layer.
- **Actor / trigger:** The compiler receives a document.
- **Preconditions:** The named robot's `RobotModel` manifest is loaded and its digest known.
- **Behaviour:** The compiler SHALL validate in the order schema → robot bounds → semantic, SHALL report every violation found within the first failing layer, and SHALL not run later layers after a layer fails. A document that passes all three is marked `valid`; otherwise `rejected`.
- **Errors and negative cases:** Unknown `robot_model_id` → rejected at the semantic layer with code `SCN-E-UNKNOWN-ROBOT`. A manifest that fails its own schema → the compiler refuses to validate anything and reports a configuration error.
- **Data contract:** `scenario.schema.json` → `validation.status`, `validation.messages[*].{severity, code, path, message}`.
- **Acceptance:**
  - **AC-SCN-002A** Given a spec with two robot-bound violations and one semantic violation When it is validated Then both bound violations are reported and the semantic violation is not.
  - **AC-SCN-002B** (negative) Given a spec that fails the schema layer When it is validated Then no bounds or semantic message is produced.
- **Verification:** unit — Linux development host — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** Schema-layer errors on perturbations surface from the validator as an opaque `oneOf` failure; the compiler must select the sub-schema by `type` first so the message names the real field (see REQ-SCN-003).

### REQ-SCN-003 — Reject, never clamp, and say exactly why
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (SCENARIO_EXAMPLES A: "no silent clamping that misleads the user"), architect recommendation (ADR-0006)
- **Intent:** The user must never believe a test ran that did not.
- **Actor / trigger:** A numeric value violates a schema or robot bound.
- **Preconditions:** None.
- **Behaviour:** The compiler SHALL reject the whole document and SHALL emit, for each violated numeric bound, a message with `severity: error`, a stable `code`, the JSON pointer `path`, the offending `value` and the violated `limit`. The compiler SHALL never change an author-supplied value.
- **Errors and negative cases:** A corrected resubmission is a new document with a new digest; the rejected one is never executed in any form.
- **Data contract:** `scenario.schema.json` → `validation.messages[*].{code, path, value, limit}`.
- **Acceptance:**
  - **AC-SCN-003A** Given a `force_pulse` of 500 N and a robot bound of 15 N When validated Then status is `rejected` and one message carries path `/perturbations/0/magnitude_n`, value 500 and limit 15.
  - **AC-SCN-003B** (negative) Given `examples/invalid/scenario.absurd-force.json` (1e10 N) When validated Then it is rejected with path `/perturbations/0/magnitude_n` and the schema limit 1000, and zero simulation steps are executed.
  - **AC-SCN-003C** Given any generated spec (property test over the bound fields in the vocabulary table) When it is accepted Then every numeric field in the compiled schedule equals the authored value.
- **Verification:** unit + property test — Linux development host — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** Users may find rejection less convenient than clamping; the review step (REQ-SCN-011) shows the limit so a corrected value is one edit away.

### REQ-SCN-004 — Robot-specific bounds, including derived impulse
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006)
- **Intent:** Scale every limit to the robot being tested.
- **Actor / trigger:** The bounds layer runs on a schema-valid document.
- **Preconditions:** `RobotModel.bounds_profile` is present.
- **Behaviour:** The compiler SHALL check each field in the vocabulary table against the robot bound listed for it, and SHALL additionally compute each `force_pulse`'s delivered impulse (rectangular: F·T; half-sine: (2/π)·F·T; triangular: ½·F·T, with F the peak `magnitude_n` and T `duration_s`) and reject it when it exceeds `max_impulse_n_s`. The digest of the bounds profile used SHALL be written to `validation.bounds_profile_digest`.
- **Errors and negative cases:** A body not in `collision.pushable_bodies` → `SCN-E-BODY-NOT-PUSHABLE`. Gravity with a non-zero x or y component or non-negative z → `SCN-E-GRAVITY-DIRECTION` (version 1).
- **Data contract:** `robot-model.schema.json` → `bounds_profile.*`, `collision.pushable_bodies`; `scenario.schema.json` → `validation.bounds_profile_digest`.
- **Acceptance:**
  - **AC-SCN-004A** Given a 10 N rectangular pulse of 0.2 s (2.0 N·s) and bounds of 15 N and 1.5 N·s When validated Then it is rejected on impulse with value 2.0 and limit 1.5, although the force is within bounds.
  - **AC-SCN-004B** Given the same pulse as half-sine (≈ 1.27 N·s) When validated Then the bounds layer passes.
  - **AC-SCN-004C** (negative) Given a push on a body name absent from `pushable_bodies` When validated Then it is rejected with `SCN-E-BODY-NOT-PUSHABLE`.
- **Verification:** unit — Linux development host — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** The placeholder bounds above are unverified; the bound values, not this mechanism, are what M-03 confirms.

### REQ-SCN-005 — Canonical serialisation, digest, and a compiler-owned validation block
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006, ADR-0008)
- **Intent:** Make "the same scenario" a checkable statement.
- **Actor / trigger:** A document passes or fails validation.
- **Preconditions:** None.
- **Behaviour:** The compiler SHALL discard any author-supplied `validation` block, SHALL compute `spec_digest` as SHA-256 over a canonical serialisation of the document without `validation` (UTF-8, object keys sorted, no insignificant whitespace, numbers in shortest round-trip form), and SHALL write a new `validation` block containing status, compiler version, bounds-profile digest, spec digest and messages. The digest SHALL be identical on Linux and Windows for identical content.
- **Errors and negative cases:** A document arriving with `validation.status: "valid"` written by an author gains no trust from it.
- **Data contract:** `scenario.schema.json` → `validation.*`; `common.schema.json#/$defs/Digest`.
- **Acceptance:**
  - **AC-SCN-005A** Given the same content with keys in two different orders and different whitespace When compiled Then both yield the same `spec_digest`.
  - **AC-SCN-005B** Given two specs differing in one numeric value When compiled Then their digests differ.
  - **AC-SCN-005C** (negative) Given an out-of-bounds spec carrying a forged `validation.status: "valid"` When compiled Then the result is `rejected` and the forged block is absent from the output.
- **Verification:** unit — Linux development host (M-03); repeated on Windows in M-10 — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** Number canonicalisation differs between JSON libraries; fixed test vectors with expected digests guard against it.

### REQ-SCN-006 — Compile the core operators to a model and a schedule
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006, ADR-0003); capability ROB-05
- **Intent:** Turn a valid document into exactly the physics it describes.
- **Actor / trigger:** A run is started with a `valid` spec.
- **Preconditions:** Spec is `valid`; robot assets match the manifest digests.
- **Behaviour:** The compiler SHALL produce (a) a MuJoCo model with the stated gravity, ground friction and slope, and (b) a schedule in which each `force_pulse`, `friction_change`, `payload`, `gravity_change` and `command_change` begins and ends at the integer `sim_step` nearest to its stated time (`round(time / physics_timestep_s)`), and SHALL return a compile report listing every model change and every scheduled step.
- **Errors and negative cases:** Asset digest mismatch → compile refused with `SCN-E-ASSET-DIGEST`. A start time beyond `duration_s` → semantic rejection `SCN-E-OUTSIDE-RUN`.
- **Data contract:** `perturbation.schema.json` → `ForcePulse`, `FrictionChange`, `Payload`, `GravityChange`, `CommandChange`; `robot-model.schema.json` → `timing.physics_timestep_s`.
- **Acceptance:**
  - **AC-SCN-006A** Given `side-push-low-friction` and a 0.005 s timestep When compiled Then the push is scheduled from step 400 to step 440, ground friction in the model is 0.3, and the report lists both.
  - **AC-SCN-006B** (negative) Given a push with `start_s` 12 in a 10 s scenario When validated Then it is rejected with `SCN-E-OUTSIDE-RUN`.
- **Verification:** unit + integration — Linux development host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** How slope is realised (tilted ground versus rotated gravity) is a design choice for `/sdd-design`; whichever is chosen must be stated in the compile report.

### REQ-SCN-007 — Force direction, frame and application point are unambiguous
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006); `CONVENTIONS.md` §1
- **Intent:** "From the right" must mean one thing.
- **Actor / trigger:** A `force_pulse` or `force_profile` is compiled.
- **Preconditions:** `RobotModel.frames.forward_axis` is declared.
- **Behaviour:** The compiler SHALL normalise `direction` and treat it as the direction the force pushes toward. For `direction_frame: world` the vector is in `W`. For `robot_heading` the vector is in `W` rotated about +Z by the robot's yaw sampled once at the step the perturbation starts, with +x the robot's forward direction, +y its left and +z up; the direction then stays fixed in `W` for the rest of the pulse. The force is applied at `point_body_m` in the body frame, or at the body's centre of mass when absent.
- **Errors and negative cases:** A direction of length below 1e-9 → `SCN-E-ZERO-DIRECTION`.
- **Data contract:** `perturbation.schema.json` → `ForcePulse.{direction, direction_frame, point_body_m}`, `DirectionFrame`.
- **Acceptance:**
  - **AC-SCN-007A** Given a robot yawed 90° at the start step and a `robot_heading` push with direction `[0, 1, 0]` ("from the right") When applied Then the journalled world-frame force points along −x of `W` for the whole pulse.
  - **AC-SCN-007B** Given direction `[0, 2, 0]` When compiled Then the applied force magnitude equals `magnitude_n`, not twice it.
  - **AC-SCN-007C** (negative) Given direction `[0, 0, 0]` When validated Then it is rejected with `SCN-E-ZERO-DIRECTION`.
- **Verification:** unit — Linux development host — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** The robot's forward axis is read from the manifest and is unconfirmed until M-01.

### REQ-SCN-008 — Seeds vary only what the scenario declares
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (SIM-07), architect recommendation (ADR-0006, ADR-0008)
- **Intent:** Repeat a scenario exactly, or vary it in a stated way.
- **Actor / trigger:** A run starts with a spec digest and a seed.
- **Preconditions:** Spec is `valid`.
- **Behaviour:** The compiler SHALL derive every random draw from the run seed through named, independent streams, SHALL randomise only the quantities listed in `randomization` (initial yaw, ground friction, perturbation start jitter), and SHALL write each drawn value to the journal. Every drawn value SHALL be checked against the robot bounds; a `randomization` range that could produce an out-of-bounds value is rejected at validation time.
- **Errors and negative cases:** `ground_friction_mu_range` extending below the robot's friction range → rejected, not truncated.
- **Data contract:** `scenario.schema.json` → `randomization.*`; `evaluation-run.schema.json` → `seed`.
- **Acceptance:**
  - **AC-SCN-008A** Given the same spec and seed When compiled twice Then model, schedule and drawn values are identical.
  - **AC-SCN-008B** Given `randomization: {}` and two different seeds When compiled Then model and schedule are identical.
  - **AC-SCN-008C** (negative) Given a friction randomisation range of [0.01, 1.0] and a robot range of [0.05, 2.0] When validated Then the spec is rejected naming `/randomization/ground_friction_mu_range`.
- **Verification:** unit — Linux development host — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** Policy or sensor noise streams, if any, belong to the runtime and are covered in `specs/physics-runtime`.

### REQ-SCN-009 — Operators not available in this build, and unknown versions, are refused
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006); `CONVENTIONS.md` §5
- **Intent:** A schema-valid operator that the build cannot execute must not silently do nothing.
- **Actor / trigger:** A document uses an operator or schema version the build does not implement.
- **Preconditions:** None.
- **Behaviour:** The compiler SHALL publish the list of operators it implements, SHALL reject at the semantic layer any spec using an operator outside that list with `SCN-E-OPERATOR-UNAVAILABLE` naming the operator, and SHALL reject any document whose `schema_version` major number it does not know with `SCN-E-SCHEMA-VERSION`.
- **Errors and negative cases:** Before M-11, `sensor_noise`, `actuator_scale` and `action_delay` are schema-valid and refused; before M-05, `force_profile` is refused; before M-09, a non-empty `objects` list is refused.
- **Data contract:** `scenario.schema.json` → `schema_version`; `perturbation.schema.json` → `type`.
- **Acceptance:**
  - **AC-SCN-009A** Given an M-03 build and a spec containing `sensor_noise` When validated Then it is rejected with `SCN-E-OPERATOR-UNAVAILABLE` and no run starts.
  - **AC-SCN-009B** (negative) Given `schema_version: "2.0.0"` When validated by a version-1 compiler Then it is rejected with `SCN-E-SCHEMA-VERSION`.
- **Verification:** unit — Linux development host — evidence in `.sdd/changes/<M-03 change>/evidence.md`.
- **Risk / assumption:** None beyond keeping the published operator list in step with the code; a contract test compares them.

### REQ-SCN-010 — Embodied testing is declared in the scenario
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** owner requirement (DEC-004), architect recommendation (ADR-0005)
- **Intent:** Whether a person may disturb the robot, and under which contact model, is part of the scenario's identity.
- **Actor / trigger:** A session starts a run from a spec.
- **Preconditions:** A contact mapping with the named id is installed.
- **Behaviour:** The compiler SHALL add proxies and enable live input only when `embodied.enabled` is true, only for the sources in `allowed_sources`, and only with the contact mapping named by `contact_mapping_id`, whose id and version SHALL be written to the run manifest. When `embodied.enabled` is false or absent, live input SHALL have no effect on physics.
- **Errors and negative cases:** `enabled: true` with no `contact_mapping_id`, or an id that does not resolve → `SCN-E-CONTACT-MAPPING`. Input from a source not listed is ignored and counted.
- **Data contract:** `scenario.schema.json` → `embodied.*`; `contact-mapping.schema.json`; `evaluation-run.schema.json` → `contact_mapping`.
- **Acceptance:**
  - **AC-SCN-010A** Given `embodied-bench-session` When a run starts Then proxies exist for hand, controller and desktop pointer and the manifest names `bench-default` with its version.
  - **AC-SCN-010B** (negative) Given `side-push-low-friction` (`enabled: false`) and a client sending input When the run executes Then the final-state digest equals that of the same run with no client attached.
- **Verification:** integration with a scripted socket client — Linux development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`.
- **Risk / assumption:** Depends on the proxy identity property in ADR-0005 (no proxy present → unchanged dynamics).

### REQ-SCN-011 — Review and accept before interactive execution
- **Status:** PROPOSED · **Milestone:** M-06 · **Provenance:** owner requirement (PRODUCT_VISION journey A step 3), architect recommendation (ADR-0006)
- **Intent:** A person sees the numbers before physics runs.
- **Actor / trigger:** An interactive session receives a validated proposal.
- **Preconditions:** Proposal status is `valid`.
- **Behaviour:** In interactive mode the system SHALL present every numeric field of the proposal with its unit, SHALL start a run only after an explicit accept decision that quotes the proposal's `spec_digest`, and SHALL treat any edit as a new document that is re-validated and receives a new digest. A rejected proposal SHALL be shown with its messages and SHALL have no accept control.
- **Errors and negative cases:** An accept quoting a digest other than the proposal on screen → refused with `SCN-E-DIGEST-MISMATCH`. Batch runners skip this step and run only `valid` specs under a declared budget.
- **Data contract:** `wire-message.schema.json` → `scenario_proposal`, `scenario_decision.{spec_digest, decision}`.
- **Acceptance:**
  - **AC-SCN-011A** Given a valid proposal on the review screen When the user accepts Then the run's manifest carries the same `spec_digest` that was shown.
  - **AC-SCN-011B** (negative) Given a valid proposal When no decision is sent Then zero simulation steps of that scenario execute.
  - **AC-SCN-011C** (negative) Given a decision message with a stale digest When received Then it is refused and nothing runs.
- **Verification:** integration (scripted client) + manual UI check — Linux development host — evidence in `.sdd/changes/<M-06 change>/evidence.md`.
- **Risk / assumption:** Review fatigue; mitigated by highlighting assumed values (REQ-SCN-012) instead of adding more prompts.

### REQ-SCN-012 — Assumed defaults are listed and shown
- **Status:** PROPOSED · **Milestone:** M-06 · **Provenance:** owner requirement (SCENARIO_EXAMPLES A step 2), architect recommendation (ADR-0006)
- **Intent:** Distinguish what the user asked for from what an author filled in.
- **Actor / trigger:** An author produces a proposal from a request that omits values.
- **Preconditions:** None.
- **Behaviour:** Every value an author supplies that the request did not state SHALL appear in `assumed_defaults` with its JSON pointer and a reason, and the review screen SHALL mark each such field visibly. The compiler SHALL reject a proposal whose `assumed_defaults[*].path` does not resolve to a field in the document.
- **Errors and negative cases:** Schema defaults the author did not write (for example `shape: rectangular`) are shown on the review screen as defaults as well, so no executed number is hidden.
- **Data contract:** `scenario.schema.json` → `assumed_defaults[*].{path, reason}`.
- **Acceptance:**
  - **AC-SCN-012A** Given the request behind `side-push-low-friction`, which states neither friction value, walking speed, push duration nor run length When authored by the template author Then all four paths are listed and marked on the review screen.
  - **AC-SCN-012B** (negative) Given an `assumed_defaults` entry pointing to `/perturbations/7/magnitude_n` in a spec with one perturbation When validated Then it is rejected with `SCN-E-DEFAULT-PATH`.
- **Verification:** unit (corpus) + manual UI check — Linux development host — evidence in `.sdd/changes/<M-06 change>/evidence.md`.
- **Risk / assumption:** A model-backed author may under-report its assumptions; corpus tests with known omissions measure this per author (`specs/agent-orchestrator`).

### REQ-SCN-013 — Every parameter is explained with its unit
- **Status:** PROPOSED · **Milestone:** M-06 · **Provenance:** owner requirement (SIM-05), architect recommendation (ADR-0006)
- **Intent:** A researcher can read a scenario without knowing the schema.
- **Actor / trigger:** A proposal, valid or rejected, is displayed.
- **Preconditions:** None.
- **Behaviour:** For each numeric field the system SHALL generate, by deterministic code from the document and the robot manifest, a one-line explanation containing the SI value with unit and, for forces, impulses and payloads, the value relative to the robot (force ÷ body weight, impulse ÷ mass as a velocity change, payload ÷ body mass). No explanation text SHALL come from a language model.
- **Errors and negative cases:** When the manifest lacks the mass needed for a relative figure, the absolute value is shown alone; nothing is invented.
- **Data contract:** `scenario.schema.json` (numeric fields); `robot-model.schema.json` → `physical.total_mass_kg`.
- **Acceptance:**
  - **AC-SCN-013A** Given a 3 N push for 0.2 s on a 0.737 kg robot When explained Then the text states 3 N, about 0.41 × body weight, 0.6 N·s, about 0.81 m/s velocity change.
  - **AC-SCN-013B** (negative) Given a rejected proposal When displayed Then each error line shows the value, the limit and both units, and no relative figure is computed from a missing manifest field.
- **Verification:** unit — Linux development host — evidence in `.sdd/changes/<M-06 change>/evidence.md`.
- **Risk / assumption:** Relative figures depend on the manifest mass, confirmed in M-01.

### REQ-SCN-014 — Composition limits and contradictions
- **Status:** PROPOSED · **Milestone:** M-06 · **Provenance:** owner requirement (SIM-08), architect recommendation (ADR-0006)
- **Intent:** Allow several conditions together while keeping the combined scenario well defined and bounded.
- **Actor / trigger:** The semantic layer runs on a document with more than one condition.
- **Preconditions:** Schema and bounds layers passed.
- **Behaviour:** The compiler SHALL accept up to 16 perturbations, 32 objects and 600 s duration (schema limits), SHALL require unique perturbation ids, SHALL reject two perturbations of the same type acting on the same target with overlapping time intervals (`SCN-E-OVERLAP`), and SHALL reject a scenario in which the vector sum of simultaneously active `force_pulse` peaks on one body exceeds `max_external_force_n` (`SCN-E-COMBINED-FORCE`).
- **Errors and negative cases:** Duplicate ids → `SCN-E-DUPLICATE-ID`. A `friction_change` with `end_s` not greater than `start_s` → `SCN-E-INTERVAL`.
- **Data contract:** `scenario.schema.json` → `perturbations`, `environment.objects`, `duration_s`; `perturbation.schema.json`.
- **Acceptance:**
  - **AC-SCN-014A** Given slope 0.1 rad, friction 0.3, payload 0.1 kg and one 3 N push When validated Then the spec is `valid` and the compile report lists all four effects.
  - **AC-SCN-014B** (negative) Given two 10 N pushes on the same body in the same direction with overlapping intervals and a 15 N bound When validated Then it is rejected with `SCN-E-COMBINED-FORCE`, value 20, limit 15.
  - **AC-SCN-014C** (negative) Given two `friction_change` entries on `ground` over 1–3 s and 2–4 s When validated Then it is rejected with `SCN-E-OVERLAP`.
- **Verification:** unit — Linux development host — evidence in `.sdd/changes/<M-06 change>/evidence.md`.
- **Risk / assumption:** The combined-force rule sums scripted pushes only; force added by a live embodied push is bounded separately by the contact mapping.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-SCN-01 | Validation and compilation of a version-1 spec complete quickly enough not to delay the review step. | TBD - needs measurement (M-03) | Timed over the example and corpus specs on the development host |
| NFR-SCN-02 | Validation is deterministic: the same document and manifest always give the same status, messages and digest. | 100 % over 1000 repeated validations | Unit test |
| NFR-SCN-03 | Validation has no side effects: it creates no file, opens no socket and starts no process. | 0 side effects | Test under a file-system and network guard |
| NFR-SCN-04 | Error codes are stable identifiers; a code's meaning does not change within a major schema version. | Code list under contract test | Contract test against a committed list |
| NFR-SCN-05 | Input size is limited to prevent resource exhaustion by a hostile or broken author. | Document ≤ 1 MiB; schema array limits enforced | Unit test with oversized input |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-SCN-001 | SIM-06 | M-03 | contract + unit | IMPLEMENTED; TESTED_ON_LINUX (schema rejection of unknown fields and code-like content) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-SCN-002 | SIM-06 | M-03 | unit | PARTIAL: schema, bounds, semantic layers implemented; fixed-order check not itemised (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-SCN-003 | SIM-06 | M-03 | unit + property | IMPLEMENTED; TESTED_ON_LINUX (rejected with path, value, limit; silent clamp found and fixed) (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m22-web-lab) (reconciled 2026-12-01) |
| REQ-SCN-004 | SIM-06, ROB-05 | M-03 | unit | IMPLEMENTED; TESTED_ON_LINUX (force and impulse limits enforced (500 N rejected)) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-SCN-005 | SIM-07 | M-03 | unit | PARTIAL: digests used for suites and runs; canonical form and validation block not itemised (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m11-suites-registry) (reconciled 2026-12-01) |
| REQ-SCN-006 | ROB-05, SIM-01 | M-03 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (operators compile to model and schedule, replay bitwise) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-SCN-007 | ROB-05 | M-03 | unit | IMPLEMENTED; TESTED_ON_LINUX (start-heading frame pulse verified, direction matters near threshold) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-SCN-008 | SIM-07 | M-03 | unit | IMPLEMENTED; TESTED_ON_LINUX (seeds vary only declared randomisation) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-SCN-009 | SIM-06 | M-03 | unit | NOT RUN: no evidence of SCN-E-OPERATOR-UNAVAILABLE or schema-version rejection (reconciled 2026-12-01) |
| REQ-SCN-010 | ROB-05 | M-05 | integration | NOT RUN: no evidence that scenarios declare embodied testing (reconciled 2026-12-01) |
| REQ-SCN-011 | SIM-01, SIM-06 | M-06 | integration + manual | PARTIAL: review screen with units and editable fields; accept quoting spec_digest not evidenced (evidence: CHG-20261122-m22-web-lab, CHG-20261128-m09-objects) (reconciled 2026-12-01) |
| REQ-SCN-012 | SIM-05 | M-06 | unit + manual | PARTIAL: assumed values listed and highlighted (visual check); path-resolution rejection not evidenced (evidence: CHG-20261122-m22-web-lab) (reconciled 2026-12-01) |
| REQ-SCN-013 | SIM-05 | M-06 | unit | PARTIAL: units shown for every number; relative-to-robot explanation not evidenced (evidence: CHG-20261122-m22-web-lab) (reconciled 2026-12-01) |
| REQ-SCN-014 | SIM-08 | M-06 | unit | NOT RUN: no evidence of composition limits or overlap rejection (reconciled 2026-12-01) |

## Open questions

1. **Bound values.** All Microduck bounds above are placeholders; M-01 confirms mass and body names, M-03 fixes the numbers. Until then no bound is approved.
2. **Out-of-training-range notices.** A value can be inside the robot bounds yet outside what the upstream policy was trained on (for example friction below 0.7). The valid example shows an `info` message for this. There is no manifest field recording training ranges yet; this needs a field on `PolicyArtifact` before it can be a requirement.
3. **Sensor-noise bounds.** `bounds_profile` has no limit for `sensor_noise.std` or `bias`; needed before M-11.
4. **Slope realisation.** Tilting the ground or rotating gravity gives the same physics on an infinite plane but different rendering and different meaning for `world`-frame pushes. To be settled in design before M-03.
5. **Gravity direction.** Version 1 restricts gravity to −Z. Whether sideways gravity is ever wanted is an owner question; it is not needed for any planned milestone.
6. **`robot_heading` after a fall.** Yaw is ill-defined when the robot is lying on its side; the proposal is to reject the start of a `robot_heading` perturbation while the detector state is `fallen` and journal it as skipped. Needs confirmation with `specs/evaluation`.
