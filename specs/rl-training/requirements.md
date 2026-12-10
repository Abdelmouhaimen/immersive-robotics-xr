# Reinforcement-learning training — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `RLT` · **Owner role:** learning lead · **Milestones:** M-06 (unavailability response only), M-17, M-18 · **Capabilities covered:** ROB-10, ROB-11, ROB-12 (ROB-13 policy lineage is shared with `specs/evaluation`)
**Related:** ADR-0011, ADR-0008, ADR-0010, ADR-0012; `specs/api-contracts/training-job.schema.json`, `policy-artifact.schema.json`, `evaluation-report.schema.json`; DEC-005

Except REQ-RLT-001, every requirement here is **DEFERRED** to a future milestone and needs GPU hardware that the current development host does not have. **No training capability exists and none is claimed.**

Upstream facts used below were read from upstream files on 2026-11-11 and not run: the Microduck training repository states it requires a CUDA GPU (training through MuJoCo Warp via `mjlab`); `mjlab` documents training on Linux with an NVIDIA GPU and says of Windows that some workflows are not guaranteed to be stable; an unmerged upstream branch describes CPU execution as a development and debugging path, not a training path.

## Scope
- **In scope:** the honest "not available" response; the separation of the training plane; the feasibility spike and its exit evidence; the `TrainingJob` record; building training perturbation distributions from recorded failures; frozen suites, leakage check and the promotion rule; before/after reporting; the export fallback.
- **Out of scope:** the evaluation suites, detectors, policy registry and comparison statistics themselves (`specs/evaluation`); automated search for failures (`specs/autonomous-evaluation`); learning from human demonstrations (ROB-21, parked); any hosted training service unless the owner explicitly approves one.

## Requirements

### REQ-RLT-001 — Training requests get an honest "not available" answer
- **Status:** PROPOSED · **Milestone:** M-06 · **Provenance:** owner requirement (DEC-005); project hard rule (never disguise checkpoint swapping as learning)
- **Intent:** Before real training exists, the system never pretends to train.
- **Actor / trigger:** A user asks, in text or voice, to train, retrain, improve or harden the robot.
- **Preconditions:** No `TrainingJob` capability is installed (true until M-18).
- **Behaviour:** The system SHALL answer "training is not available in this build", SHALL start no job, SHALL show no progress indication, and SHALL not switch policies in response.
- **Errors and negative cases:** A request phrased as a scenario ("make it survive this push") is not interpreted as training; it gets the same answer or a "not understood" response.
- **Data contract:** none.
- **Acceptance:**
  - **AC-RLT-001A** Given a build without the training plane, When the user asks "use these failures to improve its balance", Then the reply is the unavailability message and the active policy digest is unchanged.
  - **AC-RLT-001B** (negative) Given the same build, When the product's UI strings and reports are searched, Then no text describes any policy as trained, learned or improved by this system.
- **Verification:** integration (request corpus) — Linux host — evidence in `.sdd/changes/<M-06 change>/evidence.md`
- **Risk / assumption:** The request corpus of `specs/agent-orchestrator` must include training-like phrasings.

### REQ-RLT-002 — "Trained here" exists only where a completed TrainingJob does
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011); project hard rule
- **Intent:** The claim "trained" is tied to a record, not to a label.
- **Actor / trigger:** A policy manifest is registered or displayed.
- **Preconditions:** None.
- **Behaviour:** The system SHALL accept or display a policy with origin `trained_here` only if a `TrainingJob` with status `completed` references it as output, that job's output digest differs from its parent policy digest, and the job's record is present and valid. Every other policy SHALL be labelled `upstream_pretrained`.
- **Errors and negative cases:** A `trained_here` manifest with a missing, failed or cancelled job, or with output digest equal to the parent → rejected with the reason.
- **Data contract:** `policy-artifact.schema.json` → `origin.kind`, `origin.training_job_id`, `origin.parent_policy_id`; `training-job.schema.json` → `status`, `inputs.parent_policy_digest`, `output.policy_digest`.
- **Acceptance:**
  - **AC-RLT-002A** Given a completed job whose output digest differs from its parent, When the output policy is registered, Then it is labelled `trained_here` with lineage to the parent.
  - **AC-RLT-002B** (negative) Given a copy of an upstream policy file with a hand-edited `trained_here` manifest, When registered, Then it is rejected.
- **Verification:** contract and integration — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** A changed digest shows the weights changed, not that the policy is better; improvement is REQ-RLT-009.

### REQ-RLT-003 — Training is a separate plane
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-17 · **Provenance:** architect recommendation (ADR-0011, ADR-0010)
- **Intent:** Heavy, GPU-bound, platform-risky training code never enters the interactive host.
- **Actor / trigger:** Any build or import of the host package.
- **Preconditions:** None.
- **Behaviour:** The interactive host SHALL not import any training dependency or training module; training SHALL run as a separate process in a separate dependency group that takes scenario digests and a parent policy as input and produces a policy file and a `TrainingJob` record as output, exchanging only files with the host.
- **Errors and negative cases:** A host module importing the training framework → the import-boundary check fails.
- **Data contract:** `training-job.schema.json`.
- **Acceptance:**
  - **AC-RLT-003A** Given the default environment without the training group installed, When the full host test suite runs, Then it passes.
  - **AC-RLT-003B** (negative) Given a host module that imports a training package, When the boundary check runs, Then it fails naming the module.
- **Verification:** unit (import-boundary check) — Linux host — evidence in `.sdd/changes/<M-17 change>/evidence.md`
- **Risk / assumption:** The upstream training dependency set is several gigabytes (read from its lock file); see `specs/platform-devex`.

### REQ-RLT-004 — Feasibility is established by a real run or a documented negative
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-17 · **Provenance:** architect recommendation (ADR-0011); assumption A-005
- **Intent:** Whether training can run locally is an observation, not an assumption.
- **Actor / trigger:** Hardware with a GPU becomes available.
- **Preconditions:** M-11 complete; a candidate machine.
- **Behaviour:** The spike SHALL attempt, in this order as hardware allows — native Windows with the RTX 4070 without WSL, Linux with an NVIDIA GPU, CPU-only on the development host — a short run of the upstream training stack, and for each attempted path SHALL record: install log, exact hardware and OS, library versions, measured environment steps per second, peak memory, and whether a checkpoint was produced whose digest differs from its parent. A hosted service is attempted only with explicit owner approval.
- **Errors and negative cases:** A path that fails to install or run is recorded as failed with its error output; it is not retried under WSL or a container on Windows.
- **Data contract:** evidence file; draft `TrainingJob` for any run that completes.
- **Acceptance:**
  - **AC-RLT-004A** Given a path that runs, When the spike ends, Then the evidence shows throughput, memory and two differing checkpoint digests.
  - **AC-RLT-004B** (negative) Given no path runs, When the spike ends, Then the evidence states "no feasible local path" with each failure, and REQ-RLT-011 is adopted.
- **Verification:** manual, on the candidate hardware — evidence in `.sdd/changes/<M-17 change>/evidence.md`
- **Risk / assumption:** Native-Windows training is unproven upstream; CPU-only is expected to be too slow but is measured, not assumed.

### REQ-RLT-005 — Every training run leaves a complete TrainingJob record
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011); ROB-13
- **Intent:** A trained policy can be traced to the code, data, seeds and machine that produced it.
- **Actor / trigger:** A training job is created, progresses, ends.
- **Preconditions:** A feasible path from M-17.
- **Behaviour:** The training plane SHALL write a `TrainingJob` record at creation and update it through to a terminal status (`completed`, `failed`, `cancelled`), containing: code revision and dirty flag, framework and version, robot model digest, reward-configuration digest, perturbation-distribution digest, compute location, OS and device actually used, parent policy id and digest, training scenario digests, held-out suite digest, seeds, environment steps, checkpoint digests, and the output policy digest.
- **Errors and negative cases:** Job killed or crashed → record ends as `failed` or `cancelled` with what was reached; a job with a dirty code tree is recorded as dirty and cannot be promoted.
- **Data contract:** `training-job.schema.json` (all required fields).
- **Acceptance:**
  - **AC-RLT-005A** Given a completed job, When its record is validated, Then it passes the schema and every digest matches the referenced file.
  - **AC-RLT-005B** (negative) Given a job interrupted mid-run, When the record is read, Then status is terminal, not `running`.
- **Verification:** contract and integration — training hardware — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** Reproducing a training run bit-for-bit on a GPU is not promised; the record supports audit, not exact re-creation.

### REQ-RLT-006 — Training disturbances come from recorded failures, as declared distributions
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011); ROB-11
- **Intent:** Fine-tuning targets the failures actually found, in a form that can be inspected and digested.
- **Actor / trigger:** User selects failures from the failure library to train against.
- **Preconditions:** Failure library exists (M-11).
- **Behaviour:** The system SHALL build the training perturbation distribution as a declared, bounded parameter distribution derived from selected failure scenarios (for example ranges around their push direction, magnitude and timing, within the robot's bounds profile), SHALL store it as a file with a digest, and SHALL list the source scenario digests.
- **Errors and negative cases:** A source scenario that belongs to the held-out suite → refused (see REQ-RLT-008). A distribution exceeding the robot's bounds → rejected, not clamped.
- **Data contract:** `training-job.schema.json` → `environment.perturbation_distribution_digest`, `inputs.training_scenario_digests`.
- **Acceptance:**
  - **AC-RLT-006A** Given three failure scenarios, When a distribution is built, Then its file lists the three digests and every range lies inside the bounds profile.
  - **AC-RLT-006B** (negative) Given a captured embodied push as a source, When the distribution is built, Then its force values are carried with the `ESTIMATED` label and mapping version.
- **Verification:** unit and integration — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** How scenario perturbations map onto the upstream training environment's disturbance mechanism (which sets base velocity rather than applying force, per upstream configuration) is a design question for M-18.

### REQ-RLT-007 — Evaluation suites are frozen before training starts
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011); ROB-12
- **Intent:** The yardstick cannot move after the result is known.
- **Actor / trigger:** A training job is created.
- **Preconditions:** Target, regression, held-out and nominal suites exist with digests (M-11).
- **Behaviour:** The system SHALL record, in the job at creation, the digests of the target, regression, held-out and nominal suites, the trial count and seeds to be used for evaluation, and the regression margin, and SHALL evaluate the output policy only against suites whose digests equal those recorded.
- **Errors and negative cases:** A suite changed after job creation → evaluation for promotion is refused; a new job is required.
- **Data contract:** `training-job.schema.json` → `inputs.held_out_suite_digest` (other suite digests and margin: see Open questions on a schema addition); `evaluation-report.schema.json` → `suite.suite_digest`, `suite.role`.
- **Acceptance:**
  - **AC-RLT-007A** Given a job created with suite digests, When promotion evaluation runs on unchanged suites, Then the reports' suite digests equal the recorded ones.
  - **AC-RLT-007B** (negative) Given the regression suite edited after job creation, When promotion is requested, Then it is refused naming the changed suite.
- **Verification:** integration — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** Trial counts and margins come from variance measured in M-11, not from guesses.

### REQ-RLT-008 — Held-out scenarios never enter training
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011)
- **Intent:** Improvement on held-out cases means generalisation, not memorisation.
- **Actor / trigger:** Job creation and promotion.
- **Preconditions:** Held-out suite digest recorded.
- **Behaviour:** The system SHALL refuse to create a job whose training scenario digests intersect the held-out suite's scenario digests, and SHALL repeat that check at promotion time.
- **Errors and negative cases:** Overlap found at promotion (for example a suite was mislabelled) → promotion refused, overlap listed.
- **Data contract:** `training-job.schema.json` → `inputs.training_scenario_digests`, `inputs.held_out_suite_digest`.
- **Acceptance:**
  - **AC-RLT-008A** Given disjoint sets, When the job is created, Then the check passes and is logged.
  - **AC-RLT-008B** (negative) Given one shared scenario digest, When job creation is attempted, Then it is refused naming the scenario.
- **Verification:** unit — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** Digest equality catches identical scenarios only; near-duplicates (same push, slightly different magnitude) need a stated similarity rule — open question.

### REQ-RLT-009 — Promotion requires all four gates and a human decision
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011); ROB-12
- **Intent:** A new policy replaces the baseline only on evidence, and a person owns the decision.
- **Actor / trigger:** A completed job's output is evaluated.
- **Preconditions:** REQ-RLT-005, -007, -008 satisfied; code tree clean.
- **Behaviour:** The system SHALL offer a candidate for promotion only if, with seeds paired to the baseline on the frozen suites: it is better on the target suite; it is not worse on the regression suite beyond the pre-stated margin; it is not worse on the held-out suite; and the nominal suite passes. The promotion or rejection SHALL be recorded as a human decision with the report ids and a reason. The system SHALL never promote automatically.
- **Errors and negative cases:** Any gate failing → candidate is kept, labelled not promoted, with the failing gate shown; the baseline remains active.
- **Data contract:** `training-job.schema.json` → `promotion.decision`, `promotion.*_report_id`, `promotion.decided_by: human`, `promotion.reason`.
- **Acceptance:**
  - **AC-RLT-009A** Given a candidate passing all four gates, When a human records "promoted", Then the registry marks it active with lineage and report links.
  - **AC-RLT-009B** (negative) Given a candidate better on target but worse on regression beyond the margin, When promotion is requested, Then it is refused and the baseline stays active.
- **Verification:** integration — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** "Better" and "not worse" are defined by the comparison method and permitted-claim levels of `specs/evaluation`.

### REQ-RLT-010 — Before/after is reported with paired seeds, intervals and the permitted claim
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011); demonstration contract honesty rules
- **Intent:** No one-shot before/after demonstration stands in for a result.
- **Actor / trigger:** A before/after comparison is shown or exported.
- **Preconditions:** Baseline and candidate evaluated on the same suite.
- **Behaviour:** The system SHALL present every before/after comparison with identical scenario digests and paired seeds for both policies, the number of trials, fall rates with interval estimates, discordant-pair counts, and the strongest claim the evidence rules permit; it SHALL not present a single run as the comparison.
- **Errors and negative cases:** Unpaired or unequal trial sets → comparison shown as descriptive only, claim level `none`.
- **Data contract:** `evaluation-report.schema.json` → `comparisons[]` (`paired_by_seed`, `n_pairs`, `discordant_pairs`, `claim_allowed`), `groups[].fall_rate_ci`.
- **Acceptance:**
  - **AC-RLT-010A** Given 20 paired seeds per policy, When the comparison is shown, Then both fall rates, their intervals, the discordant counts and the claim level are displayed.
  - **AC-RLT-010B** (negative) Given the candidate compared with itself, When reported, Then the result is "no difference".
- **Verification:** integration — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** A single illustrative replay may accompany the table if labelled as one run of N.

### REQ-RLT-011 — If no local path works, failures are exported, and it is called export
- **Status:** PROPOSED (DEFERRED — future milestone, GPU hardware required) · **Milestone:** M-18 · **Provenance:** architect recommendation (ADR-0011 §5)
- **Intent:** The project stays useful and honest without local training.
- **Actor / trigger:** M-17 concludes with no feasible local path; the user asks to improve a policy.
- **Preconditions:** Failure library exists.
- **Behaviour:** The system SHALL offer to export the selected failure scenarios and their perturbation distribution in a documented format suitable for the upstream training tools, to be run by the user wherever a GPU is available, SHALL describe this action as "export for external training", and SHALL treat any policy later brought back as `upstream_pretrained` unless a valid `TrainingJob` record from this project's training plane accompanies it.
- **Errors and negative cases:** The export never contacts a hosted service by itself.
- **Data contract:** export bundle with scenario digests; `policy-artifact.schema.json` → `origin.kind`.
- **Acceptance:**
  - **AC-RLT-011A** Given no training plane, When export is requested, Then a bundle is written and the UI text says export, with no training wording.
  - **AC-RLT-011B** (negative) Given a policy file imported without a job record, When registered, Then it is not labelled `trained_here`.
- **Verification:** integration — evidence in `.sdd/changes/<M-18 change>/evidence.md`
- **Risk / assumption:** The upstream tools' input format may change; the export format is pinned to an upstream revision.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-RLT-01 | Training does not degrade a live session on the same machine | Training does not start while a live session is active unless explicitly overridden; with override, live real-time factor and headset frame rate impact `TBD - needs measurement (M-17)` | Paired sessions with and without a job running |
| NFR-RLT-02 | Training throughput | Environment steps per second per path: `TBD - needs measurement (M-17)` | Spike evidence |
| NFR-RLT-03 | GPU memory use alongside rendering | `TBD - needs measurement (M-17)`; exact card memory to be read from the machine | Spike evidence |
| NFR-RLT-04 | Default host environment size is unaffected by training | Training group not resolved by default (see `specs/platform-devex`) | Environment size check |
| NFR-RLT-05 | Evaluation trial count and regression margin | `TBD - needs measurement (M-11)` from observed variance | Suite variance study |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-RLT-001 | ROB-10 (honest absence) | M-06 | integration | NOT RUN: superseded: CPU training now exists (M-17/M-18); "not available" path not evidenced (evidence: CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-002 | ROB-10, ROB-13 | M-18 | contract, integration | IMPLEMENTED; TESTED_ON_LINUX (trained_here only with training job and changed checkpoint; others upstream_pretrained) (evidence: CHG-20261122-m11-suites-registry, CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-003 | ROB-10 | M-17 | unit | IMPLEMENTED; TESTED_ON_LINUX (training runs as subprocess in separate venv, files exchanged only) (evidence: CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-004 | ROB-10 | M-17 | manual | IMPLEMENTED; TESTED_ON_LINUX (real CPU PPO run with versions, steps/s, peak RSS, ONNX export; GPU paths not attempted) (evidence: CHG-20261122-m17-training-spike) (reconciled 2026-12-01) |
| REQ-RLT-005 | ROB-10, ROB-13 | M-18 | contract, integration | IMPLEMENTED; TESTED_ON_LINUX (schema-validated TrainingJob with revision, digests, lineage, steps, checkpoint) (evidence: CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-006 | ROB-11 | M-18 | unit, integration | PARTIAL: only push and low-friction failures mapped; distribution file digest not itemised (evidence: CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-007 | ROB-12 | M-18 | integration | PARTIAL: gate criteria fixed in code, held-out digest recorded; all suite digests and seeds in job not itemised (evidence: CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-008 | ROB-12 | M-18 | unit | PARTIAL: training on held-out scenarios refused at job creation; promotion-time repeat not evidenced (evidence: CHG-20261122-m11-suites-registry, CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-009 | ROB-12 | M-18 | integration | IMPLEMENTED; TESTED_ON_LINUX (4-part paired gate; candidate rejected; promotion needs human click) (evidence: CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-010 | ROB-12 | M-18 | integration | IMPLEMENTED; TESTED_ON_LINUX (paired seeds, Wilson intervals, McNemar, permitted claim shown) (evidence: CHG-20261122-m11-suites-registry, CHG-20261122-m18-retrain-gate) (reconciled 2026-12-01) |
| REQ-RLT-011 | ROB-11 | M-18 | integration | NOT RUN: export path not built; local CPU path exists (reconciled 2026-12-01) |

## Open questions
1. Which machine will M-17 use — is the Windows RTX 4070 PC still planned (DEC-018), or is another GPU machine available? (owner)
2. May a hosted training service ever be used? It conflicts with DEC-008 and is excluded unless the owner approves. (owner)
3. `training-job.schema.json` records only the held-out suite digest. REQ-RLT-007 and -009 need the target, regression and nominal suite digests, the regression margin and a nominal report id recorded too (proposed schema addition, to be decided by the contracts owner).
4. What counts as a near-duplicate of a held-out scenario for the leakage check?
5. Upstream trains with base-velocity pushes; this project's scenarios apply forces. How failure scenarios translate into the training environment is unresolved until M-18 design.
