# Evaluation — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `EVL` · **Owner role:** evaluation engineer · **Milestones:** M-03, M-05, M-07, M-11 · **Capabilities covered:** ROB-06, ROB-07, ROB-08, ROB-09, ROB-13, ROB-20, DATA-01, DATA-02, DATA-06, DATA-08, DATA-12
**Related:** ADR-0003, ADR-0005, ADR-0008, ADR-0011; `docs/validation/EVIDENCE_RULES.md`; `docs/validation/TEST_STRATEGY.md`; `docs/architecture/CONVENTIONS.md`; `specs/api-contracts/evaluation-run.schema.json`, `evaluation-report.schema.json`, `interaction-event.schema.json`, `robot-model.schema.json` (`fall_detector`), `policy-artifact.schema.json`

## Scope
- **In scope:** fall and recovery detection; per-run metrics; run directory, journal and trace; replay by re-execution and its check; seeded batch runs; aggregation with interval estimates; separation of disturbance kinds; paired policy comparison and permitted claims; suites and their locking; policy registry; failure library; run bundles; evidence labels and proof level on every run and report.
- **Out of scope:** stepping the simulation and applying perturbations (`specs/physics-runtime`); observation and action layout (`specs/robot-microduck`); the contact model that produces embodied forces (`specs/xr-interactions`); searching for failures (`specs/autonomous-evaluation`); training and promotion (`specs/rl-training`), which consumes the suites and comparison defined here.

## Definitions used by the requirements

- **Tilt** `θ`: the angle between the robot root body's up axis (declared in `RobotModel.frames`) and world +Z, in radians, computed from the simulator's root orientation.
- **Base height** `h`: the root body's Z position in world frame `W`, metres, relative to the ground height under the root.
- **Illegal contact:** an active solver contact between the ground and any body listed in `fall_detector.illegal_contact_bodies`.
- **Detector profile:** the values in `RobotModel.fall_detector`. For Microduck the proposed defaults are `max_tilt_rad = 0.698` (40°), `min_base_height_m = 0.08`, `recovery_tilt_rad = 0.436` (25°), `recovery_min_base_height_m = 0.09`. These are the upstream project's stand-and-walk thresholds, read from upstream source on 2026-11-11 and to be confirmed in M-01. `confirm_time_s` and `recovery_stable_time_s` are `TBD - needs measurement (M-03)`.
- **Robot status:** exactly one of `stable`, `disturbed`, `fallen` at every control step.

## Requirements

### REQ-EVL-001 — Fall detection from simulator state
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (DEC-004, demonstration contract); thresholds are upstream facts to be confirmed in M-01
- **Intent:** "It fell" is a property of the simulated state, decided by one stated rule.
- **Actor / trigger:** Evaluated at every control step of every run.
- **Preconditions:** A detector profile is bound to the run and recorded in the manifest.
- **Behaviour:** The system SHALL set robot status to `fallen` at the first control step at which any of these has held continuously for `confirm_time_s`: `θ > max_tilt_rad`; `h < min_base_height_m`; an illegal contact is active. It SHALL set `fallen` immediately, without confirm time, if any state value is non-finite. It SHALL record the cause (`tilt`, `base_height`, `illegal_contact`, `non_finite_state`), the simulation time of the first step of the confirming interval, and SHALL NOT use rendered poses, animation state or client input in the decision.
- **Errors and negative cases:** A momentary excursion shorter than `confirm_time_s` does not produce `fallen`. A run with no detector profile does not start.
- **Data contract:** `evaluation-run.schema.json` → `outcome.fell`, `fall_sim_time_s`, `fall_cause`, `fall_detector_id`.
- **Acceptance:**
  - **AC-EVL-001A** Given a recorded state trace in which tilt exceeds the limit from t = 3.00 s onward When the detector runs Then `fell` is true, `fall_cause` is `tilt` and `fall_sim_time_s` is 3.00 s within one control step.
  - **AC-EVL-001B** (negative) Given a trace in which tilt exceeds the limit for half of `confirm_time_s` and returns When the detector runs Then `fell` is false.
  - **AC-EVL-001C** Given a hand-labelled set of at least 10 runs (falls, recoveries, near-falls) When the detector runs on each Then its verdict matches every label, or each disagreement is explained and the profile version is changed.
- **Verification:** unit (synthetic traces) + integration (labelled runs) — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Upstream thresholds suit this use; if the labelled set disagrees, thresholds are retuned as a new profile version, never silently.

### REQ-EVL-002 — Disturbed and recovered
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (demonstration contract: recovery time); architect recommendation
- **Intent:** Recovery is measurable, with a start and an end.
- **Actor / trigger:** Evaluated at every control step.
- **Preconditions:** REQ-EVL-001 active.
- **Behaviour:** The system SHALL set status to `disturbed` when an external force is acting on the robot (scripted perturbation active or solver contact from a proxy or object) or when `θ > recovery_tilt_rad` or `h < recovery_min_base_height_m`, and the robot is not `fallen`. It SHALL return status to `stable` when no external force is acting and `θ ≤ recovery_tilt_rad` and `h ≥ recovery_min_base_height_m` have held continuously for `recovery_stable_time_s`. For each disturbed episode that ends in `stable`, it SHALL record `recovery_time_s` as the simulation time from the end of the external force to the first step of the stable interval. A run is `recovered = true` when at least one disturbed episode occurred and the run did not fall.
- **Errors and negative cases:** A run with no disturbance has `recovered` absent, not false. An episode still `disturbed` at the end of the run yields no recovery time and is reported as unresolved.
- **Data contract:** `evaluation-run.schema.json` → `outcome.recovered`, `recovery_time_s`, `max_tilt_rad`, `min_base_height_m`; `wire-message.schema.json` → `state_snapshot.robot_status`.
- **Acceptance:**
  - **AC-EVL-002A** Given a trace where a force ends at 2.20 s and tilt stays below the recovery limit continuously from 2.75 s When evaluated Then `recovery_time_s` is 0.55 s within one control step and `recovered` is true.
  - **AC-EVL-002B** (negative) Given a run with no perturbation and no contact When evaluated Then `recovered` is not present in the outcome.
- **Verification:** unit + integration — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** `recovery_stable_time_s` chosen from M-03 traces so that normal gait oscillation does not count as disturbance.

### REQ-EVL-003 — Run directory written for every run
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0008); capability DATA-01
- **Intent:** Every run leaves the same complete record, including runs that fail.
- **Actor / trigger:** A run ends for any reason (completed, stopped on fall, aborted, error).
- **Preconditions:** A run id was allocated.
- **Behaviour:** The system SHALL write `runs/<run_id>/` containing `manifest.json` (valid against `evaluation-run.schema.json`), `scenario.json` (the validated spec that ran), `journal.jsonl` and `trace.npz`. The manifest SHALL contain scenario, robot-model and policy digests, seed, runtime versions, git revision and dirty flag, timing, disturbance counts, outcome, evidence labels and the final-state digest. The directory SHALL be written even when the run aborts, with `outcome.status` and `abort_reason` set.
- **Errors and negative cases:** If the directory cannot be written (disk full, permission), the run is reported as failed to the caller with that reason and is not counted in any report. A manifest that fails schema validation is a defect and blocks the run from reports.
- **Data contract:** `evaluation-run.schema.json` (all required fields).
- **Acceptance:**
  - **AC-EVL-003A** Given a scripted run that completes When it ends Then the four files exist and the manifest validates.
  - **AC-EVL-003B** (negative) Given a run aborted by a non-finite state at step 400 When it ends Then a valid manifest exists with `status: "error"`, `steps_executed: 400` and the reason.
- **Verification:** integration + contract — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Free disk on the development host is small (RISK-001); a pre-run free-space check is specified in `specs/platform-devex`.

### REQ-EVL-004 — Journal records every external influence by step
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0003, ADR-0008)
- **Intent:** The journal is sufficient to re-execute the run.
- **Actor / trigger:** Any event that can change physics, and any detector state change.
- **Preconditions:** Run in progress.
- **Behaviour:** The system SHALL append one JSON object per line to `journal.jsonl`, ordered by `sim_step`, for: scripted perturbation start and end with the force applied; latched input (the proxy targets applied at that step, from M-05); run-control commands; calibration changes; interaction events (`interaction-event.schema.json`); robot status changes; overruns; errors. Each line SHALL carry `sim_step` and SHALL be validated against its schema when written. Lines SHALL never be modified or removed after writing.
- **Errors and negative cases:** A line that fails validation is a defect: the run is marked `error`. Free text from users or models is stored as data and never interpreted on replay.
- **Data contract:** `interaction-event.schema.json`; journal line types as listed in `specs/api-contracts/requirements.md`.
- **Acceptance:**
  - **AC-EVL-004A** Given a run with one `force_pulse` of 3 N for 0.2 s at 2 s When the journal is read Then it contains a `scripted_begin` at step 400 and a `scripted_end` at step 440 (0.005 s steps) with the applied force vector.
  - **AC-EVL-004B** (negative) Given a completed run When any journal line is altered and the run is replayed Then the replay check reports `mismatch`.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Journal growth for long embodied sessions is `TBD - needs measurement (M-05)`.

### REQ-EVL-005 — Replay by re-execution, with a stated check level
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0008); owner requirement (demonstration contract: replay evidence)
- **Intent:** A past result can be re-derived, not merely re-watched.
- **Actor / trigger:** `eval replay <run_id>`, or a report being generated.
- **Preconditions:** The run directory, the model and the policy with matching digests are available.
- **Behaviour:** The system SHALL re-execute a run from its scenario, seed and journal — feeding journalled inputs at their recorded `sim_step` — and SHALL produce a new run of kind `replay` with `parent_run_id`. It SHALL compare final-state digests and record `replay_verified` as: `bitwise_match` (digests equal); `within_tolerance` (digests differ, platform or library versions differ from the parent, and outcome and trajectory are within the cross-platform tolerance); `mismatch` (anything else). On the same machine and versions, only `bitwise_match` is acceptable.
- **Errors and negative cases:** Missing or digest-mismatched model or policy → replay refused with the reason. Recorded body poses in `trace.npz` are never used as the replay.
- **Data contract:** `evaluation-run.schema.json` → `kind`, `parent_run_id`, `artifacts.final_state_digest`, `artifacts.replay_verified`.
- **Acceptance:**
  - **AC-EVL-005A** Given a scripted run made on the development host When replayed there Then `replay_verified` is `bitwise_match`.
  - **AC-EVL-005B** Given an embodied run (M-05) When replayed from its journal on the same host Then `replay_verified` is `bitwise_match`.
  - **AC-EVL-005C** (negative) Given a run whose policy file has since been replaced When replayed Then the replay is refused citing the digest mismatch.
- **Verification:** integration — Linux dev host; cross-platform level at M-10 — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Policy inference is deterministic (REQ-RBT-010). Cross-platform tolerance is `TBD - needs measurement (M-10)`.

### REQ-EVL-006 — Seeded batch runs
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** owner requirement (demonstration contract: several seeds, not one dramatic fall); capability ROB-07
- **Intent:** A condition is evaluated over a stated set of seeds.
- **Actor / trigger:** `eval run <scenario> --seeds <list or count>`.
- **Preconditions:** Scenario validates; policy and model bound.
- **Behaviour:** The system SHALL run one trial per seed, unpaced, each producing its own run directory with `trial_index` and `seed`, and SHALL use an explicit seed list when given or a documented deterministic derivation from a base seed otherwise. It SHALL complete the batch even if individual trials abort, and SHALL report how many completed.
- **Errors and negative cases:** Duplicate seeds in the list are rejected. A batch in which every trial aborts produces no report, only the abort summary.
- **Data contract:** `evaluation-run.schema.json` → `seed`, `trial_index`, `suite_id`.
- **Acceptance:**
  - **AC-EVL-006A** Given a scenario and 20 seeds When the batch runs twice Then both batches produce the same 20 outcomes and final-state digests.
  - **AC-EVL-006B** (negative) Given the seed list `[1, 2, 2]` When the batch is requested Then it is rejected before any run.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Batch speed on the development CPU is `TBD - needs measurement (M-03)`.

### REQ-EVL-007 — Reports are computed only from listed runs
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (EVIDENCE_RULES §5); capability ROB-07
- **Intent:** Every number in a report can be recomputed by someone else.
- **Actor / trigger:** `eval report`.
- **Preconditions:** A set of run directories.
- **Behaviour:** The system SHALL produce an `EvaluationReport` whose every numeric field is a deterministic function of the manifests of the runs in `run_ids`. For each group (policy digest × scenario digest × disturbance kind) it SHALL report `n_trials`, `n_falls`, `fall_rate` and a 95 % Wilson score interval; recovery time, maximum tilt and velocity-tracking error as median with quartiles, minimum and maximum, with their `n`; and the worst run id. It SHALL list every excluded run with a reason, and SHALL exclude any run whose `replay_verified` is `mismatch`. It SHALL include at least one caveat and a `proof_level` equal to the lowest level reached by any included run.
- **Errors and negative cases:** A report with zero included runs is not produced. A group with fewer than 10 trials is reported with counts and interval and carries the caveat that no comparative claim is supported.
- **Data contract:** `evaluation-report.schema.json`.
- **Acceptance:**
  - **AC-EVL-007A** Given 20 runs with 7 falls When the report is generated Then `fall_rate` is 0.35 and the Wilson 95 % interval is [0.181, 0.567] to three decimals.
  - **AC-EVL-007B** Given the same runs When an independent script recomputes every field from the manifests Then all values match.
  - **AC-EVL-007C** (negative) Given a set including one run marked `mismatch` When the report is generated Then that run appears in `excluded_runs` with its reason and is not counted.
- **Verification:** unit (interval arithmetic against published values) + integration — Linux dev host — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Twenty seeds give wide intervals; the report shows them so the reader can see that.

### REQ-EVL-008 — Scripted, embodied and replayed-embodied results stay separate
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** owner requirement (demonstration contract step 7)
- **Intent:** A hand push is never averaged with a scripted push.
- **Actor / trigger:** Report generation over runs of mixed kinds.
- **Preconditions:** Runs carry `disturbance_sources`.
- **Behaviour:** The system SHALL assign each run a disturbance kind — `none`, `scripted`, `embodied` (live human input was latched) or `replayed_embodied` (a `force_profile` captured from an embodied run) — and SHALL never place runs of different kinds in the same report group. Embodied peak force and impulse SHALL be reported with the label `ESTIMATED` and the contact mapping id and version; scripted forces SHALL be reported as specified. Embodied groups SHALL also report tracking-gap count, maximum gap, input-age median and 95th percentile with clock uncertainty, and the number of steps at the force ceiling.
- **Errors and negative cases:** An embodied run without a contact mapping record or without `xr_quality` fails manifest validation and is excluded. A run with both scripted and embodied disturbances is classified `embodied` and flagged as mixed.
- **Data contract:** `evaluation-run.schema.json` → `disturbance_sources`, `contact_mapping`, `xr_quality`; `evaluation-report.schema.json` → `groups[].disturbance_kind`.
- **Acceptance:**
  - **AC-EVL-008A** Given 20 scripted and 10 embodied runs of one scenario When reported Then there are two groups with n = 20 and n = 10.
  - **AC-EVL-008B** (negative) Given any report When its text and fields are scanned Then no embodied force appears without the estimated label and mapping version.
- **Verification:** integration + wording check — Linux dev host with recorded input streams — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Embodied trials are not independent draws from a fixed distribution; reported descriptively.

### REQ-EVL-009 — Evidence labels and proof level on every run
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** project evidence vocabulary (CLAUDE.md); capability DATA-12
- **Intent:** A run states what it is evidence of.
- **Actor / trigger:** Manifest creation.
- **Preconditions:** none.
- **Behaviour:** The system SHALL write `evidence_labels` into every manifest, set by the host from facts it knows: the platform label (`TESTED_ON_LINUX` or `TESTED_ON_WINDOWS`), `REPLAY` for replays, `MOCK` when input came from a desktop pointer or emulator, `ESTIMATED` when any embodied force is present, and `TESTED_ON_QUEST` only when the connected client identified as a Quest browser **and** the operator attached a device record sheet reference. Policy origin (`upstream_pretrained` / `trained_here`) SHALL be copied from the policy manifest.
- **Errors and negative cases:** A client cannot set labels. An emulator session can never carry `TESTED_ON_QUEST`.
- **Data contract:** `evaluation-run.schema.json` → `evidence_labels`, `policy.origin_kind`, `xr_quality.source_device`.
- **Acceptance:**
  - **AC-EVL-009A** Given a run driven by the desktop pointer When the manifest is written Then labels include `MOCK` and exclude `TESTED_ON_QUEST`.
  - **AC-EVL-009B** (negative) Given a client `hello` claiming `quest_browser` but no record sheet reference When the run ends Then `TESTED_ON_QUEST` is absent.
- **Verification:** integration — Linux dev host with test harness clients — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** The client's self-identification is not proof of hardware; the record sheet is the human attestation.

### REQ-EVL-010 — Locked suites with roles
- **Status:** PROPOSED · **Milestone:** M-07 · **Provenance:** architect recommendation (EVIDENCE_RULES §5, ADR-0011); capability DATA-08
- **Intent:** "The same test set" is checkable.
- **Actor / trigger:** A suite is created, run or cited.
- **Preconditions:** Member scenarios validate.
- **Behaviour:** The system SHALL represent a suite as a file listing scenario digests, a seed list and a role (`nominal_sanity`, `target`, `regression`, `held_out`, `exploratory`), and SHALL compute a suite digest over that content. A locked suite SHALL be immutable: any change yields a different digest and a new suite id or version. Reports SHALL cite suite id, digest and role. The first locked suite is the nominal-sanity suite at M-07; the others follow at M-11.
- **Errors and negative cases:** Running a locked suite whose content no longer matches its digest is refused.
- **Data contract:** `evaluation-report.schema.json` → `suite`; suite file format specified at M-07.
- **Acceptance:**
  - **AC-EVL-010A** Given a locked suite When one seed is added Then its digest changes and the previous digest no longer resolves to the edited file.
  - **AC-EVL-010B** (negative) Given a tampered suite file When a run is requested under the old digest Then it is refused.
- **Verification:** unit + integration — Linux dev host — evidence in `.sdd/changes/<M-07 change>/evidence.md`
- **Risk / assumption:** Suite sizes and seed counts are set from measured variance at M-11.

### REQ-EVL-011 — Paired policy comparison and permitted claims
- **Status:** PROPOSED · **Milestone:** M-11 · **Provenance:** owner requirement (demonstration contract honesty rules); capabilities ROB-08, ROB-20
- **Intent:** A comparison says only what its data supports.
- **Actor / trigger:** `eval compare <baseline> <candidate> --suite <id>`.
- **Preconditions:** Both policies were run on the same suite digest with the same seeds.
- **Behaviour:** The system SHALL pair runs by scenario digest and seed, report the fall-rate difference (candidate minus baseline), the discordant pair counts, and an exact McNemar test p-value. It SHALL set `claim_allowed` to: `none` when pairing is incomplete or n < 10 pairs; `differs_descriptively` when the difference is non-zero but the pre-registered criterion is not met; `candidate_better_on_this_suite` or `candidate_worse_on_this_suite` only when the criterion fixed before the runs is met. The criterion (significance level and minimum pairs) SHALL be recorded in the suite or comparison configuration before the candidate is run; its values are `TBD - needs measurement (M-11)`. When both policies have origin `upstream_pretrained`, the report SHALL state that two pre-trained policies were compared and SHALL NOT use the words trained, learned or improved.
- **Errors and negative cases:** Different scenario digests or seed sets → `paired_by_seed: false`, `method: descriptive_only`, `claim_allowed: none`. Comparing runs from different platforms is refused unless explicitly requested, and is then descriptive only.
- **Data contract:** `evaluation-report.schema.json` → `comparisons[]`.
- **Acceptance:**
  - **AC-EVL-011A** Given a policy compared with itself on a suite When reported Then the difference is 0, there are no discordant pairs and `claim_allowed` is `none`.
  - **AC-EVL-011B** Given 40 pairs with 12 baseline-only falls and 2 candidate-only falls When reported Then the exact McNemar p-value is 0.013 to three decimals.
  - **AC-EVL-011C** (negative) Given two upstream policies When the comparison text is scanned Then it contains none of "trained", "learned", "improved".
- **Verification:** unit (test arithmetic against published values) + integration — Linux dev host — evidence in `.sdd/changes/<M-11 change>/evidence.md`
- **Risk / assumption:** Suites that are too small give `none` most of the time; that is the correct output.

### REQ-EVL-012 — Policy registry with origin and lineage
- **Status:** PROPOSED · **Milestone:** M-11 · **Provenance:** architect recommendation (ADR-0011); capability ROB-13
- **Intent:** Every policy used is identified, and where it came from is known.
- **Actor / trigger:** A policy is added, selected or used in a run.
- **Preconditions:** A `PolicyArtifact` manifest exists for the file.
- **Behaviour:** The system SHALL load a policy only if its file digest equals the digest in a registered manifest, SHALL record policy id, digest and origin in every run, and SHALL allow switching the active policy between runs within a session with the change journalled. A policy with origin `trained_here` SHALL be registrable only with a `training_job_id` that resolves to a completed `TrainingJob` record.
- **Errors and negative cases:** Digest mismatch → load refused. Unregistered file → refused. `trained_here` without a job record → registration refused.
- **Data contract:** `policy-artifact.schema.json`; `evaluation-run.schema.json` → `policy`.
- **Acceptance:**
  - **AC-EVL-012A** Given two registered upstream policies When the operator switches between runs Then each run's manifest names the policy that drove it.
  - **AC-EVL-012B** (negative) Given a policy file modified by one byte When a run is requested Then it is refused with a digest mismatch.
- **Verification:** integration + contract — Linux dev host — evidence in `.sdd/changes/<M-11 change>/evidence.md`
- **Risk / assumption:** No `trained_here` policy can exist before M-18.

### REQ-EVL-013 — Failure library
- **Status:** PROPOSED · **Milestone:** M-11 · **Provenance:** capability ROB-09 (inspired by the idea of keeping found failures; own design)
- **Intent:** Failures found by any means are kept, findable and reusable.
- **Actor / trigger:** A run ends in a fall; a user searches or selects failures.
- **Preconditions:** Run directory exists and replay check passed.
- **Behaviour:** The system SHALL index every run that ended in a fall and passed its replay check, by scenario digest, policy digest, disturbance kind, fall cause, author kind and date, and SHALL allow selecting entries to build a suite. Entries SHALL be removable only by an explicit user action, which is logged. The index SHALL be rebuildable by scanning run manifests.
- **Errors and negative cases:** A fall whose replay is `mismatch` is not indexed. Deleting the index loses nothing that a rescan cannot restore.
- **Data contract:** run manifests; index format specified at M-11.
- **Acceptance:**
  - **AC-EVL-013A** Given 5 falling and 15 non-falling verified runs When the library is rebuilt Then it lists exactly the 5.
  - **AC-EVL-013B** (negative) Given a falling run with `replay_verified: mismatch` When the library is rebuilt Then the run is absent.
- **Verification:** integration — Linux dev host — evidence in `.sdd/changes/<M-11 change>/evidence.md`
- **Risk / assumption:** Disk use of retained runs; retention policy set at M-11.

### REQ-EVL-014 — Run bundles for sharing
- **Status:** PROPOSED · **Milestone:** M-11 · **Provenance:** capabilities DATA-02, DATA-06
- **Intent:** Another person can check a result on their own machine.
- **Actor / trigger:** `eval export <run or report>` / `eval import <bundle>`.
- **Preconditions:** Runs exist; for import, the recipient has fetched the same model and policy.
- **Behaviour:** The system SHALL export a bundle containing run directories, the report, the suite files and a file list with digests — and SHALL NOT include third-party model, mesh or policy files, only their digests and source references. On import it SHALL verify every digest, refuse paths that leave the bundle directory, execute nothing from the bundle, and offer re-execution to check outcomes.
- **Errors and negative cases:** Any digest mismatch → import refused, naming the file. Missing local model or policy → import succeeds as view-only with re-execution unavailable and stated.
- **Data contract:** bundle manifest specified at M-11; contents are the existing run and report documents.
- **Acceptance:**
  - **AC-EVL-014A** Given a bundle exported on one machine When imported on a second with the same assets and re-executed Then outcomes match at the applicable replay level.
  - **AC-EVL-014B** (negative) Given a bundle with one altered journal line When imported Then it is refused.
  - **AC-EVL-014C** (negative) Given a bundle When its contents are listed Then it contains no mesh or policy file.
- **Verification:** integration — two machines or two clean directories — evidence in `.sdd/changes/<M-11 change>/evidence.md`
- **Risk / assumption:** Mesh licence forbids redistribution inside bundles under commercial terms (RISK-002); excluding assets avoids the question.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-EVL-01 | Detector cost per control step | Negligible relative to physics; `TBD - needs measurement (M-03)` | Profiling a 60 s run |
| NFR-EVL-02 | Journal write overhead in a live session | Must not cause overruns; `TBD - needs measurement (M-05)` | Overrun count with journalling on and off |
| NFR-EVL-03 | Run directory size for a 20 s scripted run and for a 60 s embodied run | `TBD - needs measurement (M-03, M-05)` | File sizes |
| NFR-EVL-04 | Time to run 20 seeds × 20 s on the development host | `TBD - needs measurement (M-03)` | Wall clock |
| NFR-EVL-05 | Cross-platform replay tolerance (trajectory and fall-time window) | `TBD - needs measurement (M-10)` | Linux vs Windows comparison of the nominal and force-sweep suites |
| NFR-EVL-06 | Report generation is deterministic | Byte-identical report content for the same run set, excluding `report_id` and `created_at` | Generate twice and compare |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-EVL-001 | ROB-06 | M-03 | unit + integration | PARTIAL: detector implemented; only synthetic-trace tests, hand-label check (C-3) NOT RUN (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-EVL-002 | ROB-06 | M-03 | unit + integration | PARTIAL: recovery and got-up measures implemented (0.5 s stability); disturbed state not itemised (evidence: CHG-20261122-m03-eval-kernel, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-EVL-003 | DATA-01 | M-03 | integration + contract | PARTIAL: run directories and manifests written; aborted-run manifest (C-7) not exercised (evidence: CHG-20261122-m03-eval-kernel) (reconciled 2026-12-01) |
| REQ-EVL-004 | DATA-01 | M-03 | integration | PARTIAL: inputs and events journalled by step; journal-line schema validation not done (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m23-live-sandbox, CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-EVL-005 | DATA-02 | M-03 | integration | IMPLEMENTED; TESTED_ON_LINUX (bitwise replay of every run; Quest session re-executes identical (91,433 steps)) (evidence: CHG-20261122-m03-eval-kernel, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-EVL-006 | ROB-07 | M-03 | integration | IMPLEMENTED; TESTED_ON_LINUX (seeded parallel batches, e.g. 320 runs 320/320 bitwise) (evidence: CHG-20261122-m03-eval-kernel, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-EVL-007 | ROB-07 | M-03 | unit + integration | PARTIAL: Wilson intervals from manifests; independent recompute only for protocol report (106 numbers) (evidence: CHG-20261122-m03-eval-kernel, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-EVL-008 | ROB-07, DATA-12 | M-05 | integration + wording check | PARTIAL: protocol report separates scripted and embodied; kind grouping in general reports not itemised (evidence: CHG-20261128-m07-quest-session, CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-EVL-009 | DATA-12 | M-03 | integration | PARTIAL: labels in manifests only partly itemised; device record attached for Quest protocol run (evidence: CHG-20261122-m03-eval-kernel, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-EVL-010 | DATA-08 | M-07 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (sealed nominal, regression, held_out suites; modified suite refused) (evidence: CHG-20261122-m11-suites-registry) (reconciled 2026-12-01) |
| REQ-EVL-011 | ROB-08, ROB-20 | M-11 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (exact McNemar on paired seeds, claim levels (names differ from spec)) (evidence: CHG-20261122-m11-suites-registry) (reconciled 2026-12-01) |
| REQ-EVL-012 | ROB-13, ROB-20 | M-11 | integration + contract | IMPLEMENTED; TESTED_ON_LINUX (registry with digest, origin, lineage; promotion needs passed gate) (evidence: CHG-20261122-m11-suites-registry, CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-EVL-013 | ROB-09 | M-11 | integration | PARTIAL: 359 replay-verified falls indexed; suite building and logged removal not evidenced (evidence: CHG-20261122-m11-suites-registry) (reconciled 2026-12-01) |
| REQ-EVL-014 | DATA-02, DATA-06 | M-11 | integration | IMPLEMENTED; TESTED_ON_LINUX (bundle verify, tamper refused, import re-executes 8/8 bitwise; no third-party files) (evidence: CHG-20261122-m24-share-export) (reconciled 2026-12-01) |

## Open questions
- `confirm_time_s` and `recovery_stable_time_s`: to be chosen from M-03 traces and the hand-labelled set, then frozen as detector profile version 1.
- Which bodies count as illegal contacts depends on the model variant (the walking variant has no body-floor collisions at all, read from upstream); in that variant the tilt and height rules are the only fall criteria. Settled in M-01.
- Is velocity-tracking error meaningful during and just after a push? Proposed: computed only over `stable` intervals; confirm at M-03.
- The pre-registered comparison criterion (significance level, minimum pairs) needs the variance measured at M-11.
- Whether to add a continuous robustness measure (for example the force at which half of trials fall, with an interval) as a first-class report field; it is produced by the first-demonstration protocol and may deserve a schema field in version 1.1.
