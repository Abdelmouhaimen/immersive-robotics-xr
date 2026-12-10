# Physics runtime — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `PHY` · **Owner role:** simulation engineer · **Milestones:** M-03, M-05 · **Capabilities covered:** ROB-02, SIM-07
**Related:** ADR-0003, ADR-0006, ADR-0008, ADR-0010; `docs/architecture/CONVENTIONS.md` §2–§3; `specs/scenario-engine/scenario.schema.json`, `specs/scenario-engine/perturbation.schema.json`, `specs/api-contracts/robot-model.schema.json`, `specs/api-contracts/evaluation-run.schema.json`

## Scope
- **In scope:** the single authoritative MuJoCo instance; the fixed-step loop; latching of every external influence at a step boundary; pacing and overrun accounting; scripted perturbation operators; seeding; reset; state digest; refusal of unvalidated scenarios.
- **Out of scope:** observation/action layout (`specs/robot-microduck`); fall/recovery decisions, journal format and reports (`specs/evaluation`); proxies and contact mapping (`specs/xr-interactions`); validation and compilation of scenarios (`specs/scenario-engine`); networking (`specs/api-contracts`, `specs/xr-runtime`).

## Requirements

### REQ-PHY-001 — One authoritative simulation state
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0003); owner requirement (DEC-004)
- **Intent:** There is exactly one answer to "where is the robot and did it fall".
- **Actor / trigger:** Host starts a run.
- **Preconditions:** A compiled model from a validated `ScenarioSpec` and a bound policy.
- **Behaviour:** The system SHALL hold all physical state of a run (robot, ground, objects, proxies) in exactly one MuJoCo model/data pair on the host, and SHALL NOT accept physical state (positions, velocities, contacts, outcomes) from any client or author.
- **Errors and negative cases:** A message that attempts to set body state is rejected by the wire schema (no such message type exists); the runtime exposes no API that writes `qpos`/`qvel` outside reset.
- **Data contract:** none (state is internal); published via `state_snapshot` in `wire-message.schema.json`.
- **Acceptance:**
  - **AC-PHY-001A** Given a run with two connected clients When both receive snapshots for the same `sim_step` Then the body poses are identical.
  - **AC-PHY-001B** (negative) Given a running session When a client sends any payload containing body poses for the robot Then the message fails validation and the simulation state is unchanged.
- **Verification:** integration — Linux dev host, headless with scripted socket clients — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** CPU MuJoCo handles one small robot far above real time; expected, measured in M-01.

### REQ-PHY-002 — Fixed physics step and control decimation
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0003); upstream fact (timestep 0.005 s, decimation 4, read from upstream, to be confirmed in M-01)
- **Intent:** Time advances identically in every run of the same robot.
- **Actor / trigger:** Runtime advances the simulation.
- **Preconditions:** `RobotModel.timing` loaded.
- **Behaviour:** The system SHALL advance physics in steps of exactly `timing.physics_timestep_s` and SHALL invoke the policy exactly once every `timing.control_decimation` physics steps, starting at step 0, holding the last action between policy steps. The timestep SHALL NOT change during a run.
- **Errors and negative cases:** A manifest timestep that differs from the compiled model's `opt.timestep` aborts the run before step 0 with an error naming both values.
- **Data contract:** `robot-model.schema.json` → `timing`; `evaluation-run.schema.json` → `timing.physics_timestep_s`, `timing.control_decimation`, `timing.steps_executed`.
- **Acceptance:**
  - **AC-PHY-002A** Given Microduck (0.005 s, decimation 4) When 2 000 steps run Then the policy was invoked 500 times and `steps_executed` is 2000.
  - **AC-PHY-002B** (negative) Given a manifest with `physics_timestep_s: 0.004` and a model compiled at 0.005 When a run starts Then it aborts with a mismatch error and no step executes.
- **Verification:** unit + integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Upstream timing values are as read; confirmed in M-01.

### REQ-PHY-003 — Simulation time is derived from the step counter
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (CONVENTIONS §3)
- **Intent:** No drift between "step" and "time".
- **Actor / trigger:** Any component reads simulation time.
- **Preconditions:** A run is in progress.
- **Behaviour:** The system SHALL keep an integer `sim_step` starting at 0 per run and SHALL report `sim_time_s` only as `sim_step × physics_timestep_s`; it SHALL NOT accumulate time by repeated floating-point addition in any value written to journals, snapshots or manifests.
- **Errors and negative cases:** none beyond REQ-PHY-002.
- **Data contract:** `sim_step`, `sim_time_s` in `interaction-event.schema.json`, `wire-message.schema.json#/$defs/StateSnapshot`.
- **Acceptance:**
  - **AC-PHY-003A** Given a run of 120 000 steps at 0.005 s When the last journal line is read Then `sim_time_s` equals `sim_step × 0.005` exactly as computed in double precision.
  - **AC-PHY-003B** (negative) Given a scripted event with `start_s` not on a step boundary When it is scheduled Then it is assigned the first step whose `sim_time_s ≥ start_s` and the assigned step is journalled.
- **Verification:** unit — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** none.

### REQ-PHY-004 — External influences take effect only at step boundaries
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0003, ADR-0008)
- **Intent:** Every run can be re-executed from its journal.
- **Actor / trigger:** A scripted perturbation, run-control command, scene edit or (from M-05) input sample arrives.
- **Preconditions:** A run is in progress.
- **Behaviour:** The system SHALL apply every external influence on the simulation at an integer `sim_step`, between the end of one physics step and the start of the next, and SHALL pass the applied influence and its `sim_step` to the journal before the step executes. Nothing outside the runtime thread may modify model or data during a step.
- **Errors and negative cases:** An influence arriving while a step executes is queued for the next boundary; a queue beyond its size limit (`TBD - needs measurement (M-04)`) drops the oldest input samples only, counts them, and never drops control commands or perturbations.
- **Data contract:** `xr-input-sample.schema.json` → `latched_sim_step`; journal lines per `specs/evaluation` REQ-EVL-002.
- **Acceptance:**
  - **AC-PHY-004A** Given a run with a `force_pulse` and a `command_change` When the journal is read Then each has exactly one start record carrying the `sim_step` at which it first acted.
  - **AC-PHY-004B** (negative) Given a test harness that submits an influence from another thread mid-step When the run completes Then the influence is recorded at the following step and re-execution reproduces the final-state digest.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** A single runtime thread is fast enough; measured in M-01/M-04.

### REQ-PHY-005 — Two pacing modes, one code path
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0003)
- **Intent:** Batch results and live sessions come from the same simulator behaviour.
- **Actor / trigger:** Operator or batch runner starts a run with a pacing mode.
- **Preconditions:** none.
- **Behaviour:** The system SHALL support `as_fast_as_possible` and `real_time` pacing using the same stepping code; pacing SHALL affect only when a step is executed in wall-clock terms, never its inputs or results. The mode is recorded in the run manifest.
- **Errors and negative cases:** An unknown pacing value is rejected before the run starts.
- **Data contract:** `evaluation-run.schema.json` → `timing.pacing`.
- **Acceptance:**
  - **AC-PHY-005A** Given the same scripted spec and seed When run once in each pacing mode Then the final-state digests are identical.
  - **AC-PHY-005B** (negative) Given `pacing: "turbo"` When a run is requested Then it is refused with a validation error.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Real-time pacing uses the host monotonic clock only.

### REQ-PHY-006 — Overruns are counted, never hidden
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0003); owner requirement (demonstration contract: real-time defined by measurement)
- **Intent:** "Real-time" is a measured statement.
- **Actor / trigger:** A step in `real_time` pacing finishes after its deadline.
- **Preconditions:** `real_time` pacing.
- **Behaviour:** The system SHALL record each step that finishes later than its real-time deadline, SHALL NOT skip steps or alter the timestep to catch up, and SHALL write `real_time_factor_mean`, `real_time_factor_min` and `overrun_step_count` to the run manifest.
- **Errors and negative cases:** Sustained real-time factor below a floor (`TBD - needs measurement (M-04)`) raises a visible run status warning; the run continues.
- **Data contract:** `evaluation-run.schema.json` → `timing.*`; `StateSnapshot.real_time_factor`.
- **Acceptance:**
  - **AC-PHY-006A** Given a test hook that delays 10 chosen steps beyond their deadline When the run ends Then `overrun_step_count` is 10 and `steps_executed` equals the planned step count.
  - **AC-PHY-006B** (negative) Given the same delayed run and an undelayed run with the same inputs Then both have identical final-state digests.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** none.

### REQ-PHY-007 — Scripted force pulse applied exactly as specified
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (DEC-004, capability ROB-05); architect recommendation (ADR-0006)
- **Intent:** A scripted push is a real applied force with the stated numbers.
- **Actor / trigger:** A `force_pulse` perturbation reaches its start step.
- **Preconditions:** Validated spec; `body` is in `RobotModel.collision.pushable_bodies`.
- **Behaviour:** The system SHALL apply, on every physics step in `[start step, start step + round(duration_s / timestep))`, an external force of `magnitude_n × shape(t)` along the normalised `direction` at `point_body_m` (default: body centre of mass) of `body`, with `direction` resolved in `world` axes or, for `robot_heading`, in world axes rotated about +Z by the robot's yaw at the start step and held fixed for the pulse. Shapes: `rectangular` = 1; `half_sine` = sin(π·τ); `triangular` = 1 − |2τ − 1|, τ ∈ [0,1) the normalised pulse time. The applied force vector of each step is journalled.
- **Errors and negative cases:** Zero `direction` or an unknown body is rejected at compile time (scenario-engine); the runtime refuses a pulse it cannot resolve and aborts the run with a manifest.
- **Data contract:** `perturbation.schema.json#/$defs/ForcePulse`; `interaction-event.schema.json` (`phase: scripted_begin/scripted_end`, `estimate.label: SCRIPTED_EXACT`, `method: scripted_external_force`).
- **Acceptance:**
  - **AC-PHY-007A** Given a rectangular 3 N pulse of 0.2 s at 0.005 s steps When the run completes Then exactly 40 steps carry an applied force of magnitude 3 N and the journalled impulse is 0.6 N·s within one step's worth (0.015 N·s).
  - **AC-PHY-007B** (negative) Given a pulse with `direction_frame: robot_heading` and a robot that turns during the pulse Then the applied world direction is constant from the start step.
- **Verification:** unit + integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** MuJoCo's point-force application (`mj_applyFT` or equivalent) is used; confirmed in M-01 smoke test.

### REQ-PHY-008 — Environment and command operators
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0006); capability SIM-08
- **Intent:** Declared changes to ground, payload, gravity and command happen at declared times.
- **Actor / trigger:** A `friction_change`, `payload`, `gravity_change` or `command_change` perturbation reaches its start step (payload: step 0).
- **Preconditions:** Validated spec.
- **Behaviour:** The system SHALL apply each operator at its start step, journal the value before and after, and (for `friction_change` with `end_s`) restore the prior value at the end step. `payload` adds a rigidly attached mass at `offset_body_m` at model build time. `command_change` replaces the velocity command passed to the robot adapter from the next policy step.
- **Errors and negative cases:** Two operators of the same type and target overlapping in time are rejected at compile time; the runtime treats an unresolvable target as an abort.
- **Data contract:** `perturbation.schema.json` (`FrictionChange`, `Payload`, `GravityChange`, `CommandChange`).
- **Acceptance:**
  - **AC-PHY-008A** Given `friction_change` ground → 0.2 at 2 s ending at 4 s When the run completes Then the ground sliding friction read from the model is 0.2 for steps 400–799 and the original value elsewhere.
  - **AC-PHY-008B** (negative) Given a `payload` of 0.1 kg on the trunk When the model is built Then total model mass increases by 0.1 kg within 1e-9 kg and no other body mass changes.
- **Verification:** unit + integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Operators `sensor_noise`, `actuator_scale`, `action_delay` arrive in M-11 and are refused until then with "operator not available in this build".

### REQ-PHY-009 — Seeded, declared randomisation only
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (capability SIM-07); architect recommendation (ADR-0006 §8)
- **Intent:** Same spec and seed, same run.
- **Actor / trigger:** A run starts with a seed.
- **Preconditions:** Validated spec.
- **Behaviour:** The system SHALL derive every random draw of a run from the run's `seed` through named, independent streams (initial conditions, declared randomisation, sensor noise) and SHALL vary only quantities declared in `ScenarioSpec.randomization`. No draw may come from global or time-seeded generators.
- **Errors and negative cases:** A seed outside 0…2³²−1 is rejected.
- **Data contract:** `scenario.schema.json` → `randomization`; `evaluation-run.schema.json` → `seed`.
- **Acceptance:**
  - **AC-PHY-009A** Given the same spec and seed When run twice in separate processes Then final-state digests are identical.
  - **AC-PHY-009B** (negative) Given a spec with empty `randomization` and two different seeds Then initial state and environment parameters are identical in both runs.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Policy inference is deterministic (REQ-RBT-010).

### REQ-PHY-010 — Final-state digest
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0008)
- **Intent:** A compact, comparable fingerprint of where a run ended.
- **Actor / trigger:** A run ends (any status).
- **Preconditions:** At least step 0 initialised.
- **Behaviour:** The system SHALL compute `final_state_digest` as SHA-256 over the little-endian IEEE-754 double bytes of `qpos`, `qvel`, `act` and `sim_step` (as 64-bit integer), in that order, at the last executed step, and write it to the run manifest.
- **Errors and negative cases:** A run that aborts before step 0 writes the digest of the initial state and status `aborted`.
- **Data contract:** `evaluation-run.schema.json` → `artifacts.final_state_digest`.
- **Acceptance:**
  - **AC-PHY-010A** Given two identical runs Then digests match bit for bit.
  - **AC-PHY-010B** (negative) Given two runs differing by one least-significant bit in one initial joint position Then digests differ.
- **Verification:** unit — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Cross-platform bitwise equality is not promised (ADR-0008); tolerance measured in M-10.

### REQ-PHY-011 — Reset to a named pose
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation; upstream fact (keyframes INIT, STAND, SIT, FOLD read from upstream, to be confirmed in M-01)
- **Intent:** Every run starts from a declared state.
- **Actor / trigger:** Run start, or a `reset` run-control command.
- **Preconditions:** `ScenarioSpec.robot.reset_pose` names an entry of `RobotModel.reset_poses`.
- **Behaviour:** The system SHALL initialise the full simulation state from the named reset pose, zero all velocities, clear action history, apply declared seeded randomisation, and start a new run (new `run_id`, `sim_step` 0) on every reset.
- **Errors and negative cases:** An unknown reset pose is rejected at compile time. A reset during an active push first disengages all proxies and closes open interaction events.
- **Data contract:** `robot-model.schema.json` → `reset_poses`; `scenario.schema.json` → `robot.reset_pose`.
- **Acceptance:**
  - **AC-PHY-011A** Given a run that ended in a fall When `reset` is issued Then a new run starts whose first snapshot equals the first snapshot of a fresh process with the same spec and seed.
  - **AC-PHY-011B** (negative) Given `reset_pose: "handstand"` not in the manifest Then the spec is rejected and nothing runs.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** none.

### REQ-PHY-012 — Non-finite state halts the run
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation
- **Intent:** A simulator blow-up is never shown or reported as robot behaviour.
- **Actor / trigger:** Any NaN or infinity appears in `qpos`, `qvel` or actuator state after a step, or MuJoCo raises a divergence warning.
- **Preconditions:** A run is in progress.
- **Behaviour:** The system SHALL stop stepping at that step, journal the event with the offending quantity, end the run with `status: error`, and publish no snapshot containing non-finite values.
- **Errors and negative cases:** The manifest is still written (REQ-EVL-001).
- **Data contract:** `evaluation-run.schema.json` → `outcome.status`, `outcome.fall_cause: non_finite_state`, `errors`.
- **Acceptance:**
  - **AC-PHY-012A** Given a test model driven to divergence When the first non-finite value appears Then the run ends within that step with `status: error`.
  - **AC-PHY-012B** (negative) Given the same run When clients are attached Then no `state_snapshot` after the last finite step is sent.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** How such runs count in aggregates is defined in REQ-EVL-009.

### REQ-PHY-013 — Only validated scenarios are simulated
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (CLAUDE.md hard rule: every scenario schema-validated and bounded); architect recommendation (ADR-0006)
- **Intent:** The runtime cannot be handed an unbounded scenario.
- **Actor / trigger:** Any caller requests a run.
- **Preconditions:** none.
- **Behaviour:** The system SHALL refuse to build or step a model unless the spec validates against the schema and the robot's `bounds_profile`, and SHALL reject — never clamp — a spec with any value outside bounds, reporting path, value and limit. In M-03 this check is performed by the runtime's loader on hand-written specs; from M-06 it is the scenario compiler's `validation` block with a matching `spec_digest`.
- **Errors and negative cases:** A spec whose `validation.spec_digest` does not match its content is refused.
- **Data contract:** `scenario.schema.json` → `validation`; `robot-model.schema.json` → `bounds_profile`.
- **Acceptance:**
  - **AC-PHY-013A** Given a hand-written spec with a 3 N pulse within bounds When run Then it executes.
  - **AC-PHY-013B** (negative) Given the same spec with `magnitude_n: 500` and a robot bound of `max_external_force_n` below that When run Then it is refused with path `/perturbations/0/magnitude_n`, the value and the limit, and no run directory contains simulated steps.
- **Verification:** unit + integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Bound values come from REQ-RBT-012.

### REQ-PHY-014 — Recorded force profile replayed open-loop
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 "push capture")
- **Intent:** A captured hand push becomes a repeatable scripted disturbance.
- **Actor / trigger:** A `force_profile` perturbation reaches its start step.
- **Preconditions:** Validated spec; every sample within the robot's force bound.
- **Behaviour:** The system SHALL apply sample *i* of the profile (force vector and body-frame point) for the physics steps covering `[start_s + i·sample_period_s, start_s + (i+1)·sample_period_s)`, resolved in the declared `direction_frame`, without regard to the robot's current motion, and journal each applied force with `estimate.label: ESTIMATED` and the profile's `origin`.
- **Errors and negative cases:** A profile whose `sample_period_s` is not an integer multiple of the physics timestep is rejected at compile time.
- **Data contract:** `perturbation.schema.json#/$defs/ForceProfile`.
- **Acceptance:**
  - **AC-PHY-014A** Given a profile exported from an embodied run When replayed on the same seed and policy Then the journalled applied force of each step equals the profile sample for that step exactly.
  - **AC-PHY-014B** (negative) Given a profile containing one sample above `max_external_force_n` Then the spec is rejected.
- **Verification:** integration — Linux dev host, headless — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Open-loop replay is "the same force history", not "the same person pushing again" (ADR-0005).

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-PHY-01 | Real-time factor for one Microduck with policy, single-threaded, headless | `TBD - needs measurement (M-01)`; must be ≥ 1 | `sim check` command, 60 s run |
| NFR-PHY-02 | Step-latching delay added by the runtime to an input sample | ≤ one physics step (0.005 s) plus queue wait; queue wait `TBD - needs measurement (M-04)` | Host timestamps at receipt and at latch |
| NFR-PHY-03 | Same-machine reproducibility of scripted runs | Bitwise (final-state digest) | Automated test, two processes |
| NFR-PHY-04 | Cross-platform reproducibility | `TBD - needs measurement (M-10)` | Linux vs Windows comparison |
| NFR-PHY-05 | Runtime memory for one run | `TBD - needs measurement (M-03)` | Process peak RSS |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-PHY-001 | ROB-02 | M-03 | integration | IMPLEMENTED; TESTED_ON_LINUX (host-only MuJoCo state; clients send validated input only) (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m23-live-sandbox) (reconciled 2026-12-01) |
| REQ-PHY-002 | ROB-02 | M-03 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (dt 0.005 s, policy at fixed decimation, matches upstream) (evidence: CHG-20261122-m01-microduck-cpu) (reconciled 2026-12-01) |
| REQ-PHY-003 | ROB-02 | M-03 | unit | PARTIAL: integer sim_step used in journals; derivation rule not itemised (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-004 | ROB-02, DATA-01 | M-03 | integration | IMPLEMENTED; TESTED_ON_LINUX (inputs latched at control-step boundaries and journalled; replay bitwise) (evidence: CHG-20261122-m23-live-sandbox, CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-005 | ROB-02 | M-03 | integration | PARTIAL: batch and real-time live modes both run; same-path check and manifest mode not evidenced (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m23-live-sandbox) (reconciled 2026-12-01) |
| REQ-PHY-006 | ROB-02 | M-03 | integration | PARTIAL: late steps counted in live bench (0 overruns; 32 to 1,866 late under load); manifest RTF fields not evidenced (evidence: CHG-20261122-m23-live-sandbox, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-PHY-007 | ROB-05, ROB-02 | M-03 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (pulse applied exactly (3 N, 40 steps, 0.600 N·s)) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-008 | SIM-08, ROB-02 | M-03 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (friction, payload, slope, gravity, command and others applied; replay bitwise) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-009 | SIM-07 | M-03 | integration | IMPLEMENTED; TESTED_ON_LINUX (same spec and seed give same result; seeds vary only declared items) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-010 | SIM-07, DATA-02 | M-03 | unit | IMPLEMENTED; TESTED_ON_LINUX (identical final-state digest across processes) (evidence: CHG-20261122-m01-microduck-cpu, CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-011 | ROB-02 | M-03 | integration | PARTIAL: named reset poses and journalled trial resets work; new run_id per reset not evidenced (evidence: CHG-20261122-m01-microduck-cpu, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-PHY-012 | ROB-02 | M-03 | integration | PARTIAL: live bench resets and journals on instability instead of halting (drift); error-status path not exercised (evidence: CHG-20261122-m23-live-sandbox, CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-013 | SIM-06 | M-03 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (out-of-bounds specs rejected with path, value, limit; nothing simulated) (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-PHY-014 | ROB-04 | M-05 | integration | IMPLEMENTED; TESTED_ON_LINUX (force_profile replay matches recorded samples within 1e-5 N) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |

## Open questions
- Which MuJoCo integrator and solver settings does each upstream policy assume? To be read from the upstream scene files in M-01 and recorded in the robot manifest; the runtime must not override them.
- Should `robot_heading` for a pulse follow the robot's yaw during the pulse instead of freezing it at the start step? Frozen is proposed because it keeps the applied force independent of the robot's reaction; revisit if users find it surprising.
- Input queue size limit and the real-time-factor warning floor need M-04 measurements.
