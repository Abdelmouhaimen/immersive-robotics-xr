# Autonomous evaluation — requirements

**Status:** PROPOSED (DEFERRED — future milestone) — not owner-approved. Nothing in this module is implemented.
**Module code:** `AEV` · **Owner role:** evaluation engineer · **Milestones:** M-12 · **Capabilities covered:** ROB-14, ROB-15, ROB-16, ROB-17
**Related:** ADR-0006 (scenario language), ADR-0007 (authoring), ADR-0008 (journal and replay), ADR-0011 (training plane), ADR-0012 (provenance), `docs/validation/EVIDENCE_RULES.md`, `docs/product/DIFFERENTIATION.md`, `docs/architecture/THREAT_MODEL.md`, `../scenario-engine/requirements.md`, `../scenario-engine/scenario.schema.json`, `../scenario-engine/perturbation.schema.json`, `../api-contracts/evaluation-report.schema.json`, `docs/architecture/CONVENTIONS.md`

## Scope

- **In scope:** automated probing (a budgeted search for the smallest disturbance that makes the policy fall); shrinking and confirmation of a found failure; storage of found failures in the failure library; the matched challenge (a person and the search compete under equal bounds and budget); the context audit (user-described place → hazard scenarios → suite run → evidence report with an explicit untested list).
- **Out of scope:** the compiler and its bounds (`specs/scenario-engine`); how an author turns text into a proposal (`specs/agent-orchestrator`); fall detection, intervals and report statistics (`specs/evaluation`); hand-push capture and the contact mapping (`specs/xr-interactions`); retraining on found failures (`specs/rl-training`, M-18).
- **Excluded by design:** the search and the audit make no claim that a robot is ready, safe or fit for a real place. A search that finds no failure is not evidence of robustness; it is a statement about the runs that were made.

### Terms used here

| Term | Meaning in this module |
|---|---|
| Probe run | One run of a `ScenarioSpec` proposed by the search, executed under a seed. |
| Failure | A run whose detector outcome is `fell` (detector defined in `specs/evaluation`). |
| Smallest valid failure | The failing valid scenario with the lowest value of the declared **disturbance measure** (below). |
| Disturbance measure | A scalar defined per probed parameter family before the search starts. For pushes it is the delivered impulse in N·s, computed as in `REQ-SCN-004`. For friction it is the friction value, where lower is a larger disturbance. For slope it is the slope in rad. Each measure's direction is fixed by the search configuration. |
| Budget | A limit on the number of probe runs and a limit on wall-clock time, both set before the search begins. |

## Requirements

### REQ-AEV-001 — The search can only propose scenario documents
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (hard rule: every generated scenario is schema-validated; ROB-15), architect recommendation (ADR-0006, ADR-0007), `docs/product/DIFFERENTIATION.md` §3.1
- **Intent:** Give the search exactly the same power as any other author, and no more.
- **Actor / trigger:** The probing component produces a candidate disturbance.
- **Preconditions:** A base scenario, a robot model with a bounds profile, and a policy artifact are named.
- **Behaviour:** The search SHALL emit each candidate only as a `ScenarioSpec` document with `generated_by.author_kind = "search"`, `author_id` naming the search component and version, and SHALL submit it to the same compiler and the same three validation layers as a human, template or model author. The search SHALL NOT call the simulator directly, read or write files, open sockets, start processes or alter bounds; runs happen only after the compiler returns `valid`. A candidate that is `rejected` SHALL be counted, logged with its messages and never executed or repaired by the search.
- **Errors and negative cases:** A search that proposes a value outside the robot bounds gets `rejected`; the rejection consumes one proposal from the proposal count but no probe run.
- **Data contract:** `scenario.schema.json` → `generated_by`, `validation`; `common.schema.json#/$defs/GeneratedBy`.
- **Acceptance:**
  - **AC-AEV-001A** Given a search configured for `force_pulse` magnitude on the trunk When it runs Then every executed run's `scenario.json` has `author_kind: "search"` and a `validation.status` of `valid` computed by the compiler.
  - **AC-AEV-001B** (negative) Given a test search deliberately configured to propose 1e6 N When it submits Then the compiler rejects it, no simulation step executes for it, and the rejection appears in the search log with path, value and limit.
  - **AC-AEV-001C** (negative) Given the search component run under a file-system and network guard When it completes a search Then the guard records no file write other than through the run-journal interface and no network call.
- **Verification:** unit + integration with a stub policy — Linux development host, headless — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** An in-process search could acquire capabilities through shared imports; the guard test in AC-AEV-001C is the check, and the module boundary is reviewed in design.

### REQ-AEV-002 — Budgets, and a stop control that halts within one run
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (ROB-15 "bounded"), architect recommendation (`THREAT_MODEL.md`: resource exhaustion through repeated authoring or search)
- **Intent:** A search never runs unattended without limit.
- **Actor / trigger:** A user starts a search, or presses stop.
- **Preconditions:** A budget is supplied; a search without both limits is not started.
- **Behaviour:** The search SHALL require a maximum number of probe runs and a maximum wall-clock time, SHALL stop at whichever is reached first, and SHALL record the reason (`run_budget`, `time_budget`, `stopped_by_user`, `converged`, `error`). A stop control available from the desktop interface (and from the headset once M-05 exists) SHALL prevent any new run from starting and SHALL end the search no later than the end of the run in progress; that run is completed or aborted per the run controller and journalled either way. The search SHALL report runs used, runs not used and time used.
- **Errors and negative cases:** A budget of zero, a negative value or a missing value → refused at start with no run. Exceeding a limit by more than the length of the one in-flight run is a defect.
- **Data contract:** a search record under `runs/` (shape TBD in design); `evaluation-run.schema.json` → `parent_run_id` links.
- **Acceptance:**
  - **AC-AEV-002A** Given a budget of 40 runs and a policy that never falls When the search runs Then exactly 40 probe runs (excluding confirmation runs, which are counted separately and shown) execute and the record states `run_budget`.
  - **AC-AEV-002B** (negative) Given stop pressed during run 7 When the run ends Then no run 8 starts and the record states `stopped_by_user`.
  - **AC-AEV-002C** (negative) Given a start request with no time limit When submitted Then it is refused and zero runs execute.
- **Verification:** integration with a fast stub policy — Linux development host — evidence in `.sdd/changes/<M-12 change>/evidence.md`. Time-limit accuracy `TBD - needs measurement (M-12)`.
- **Risk / assumption:** Whether confirmation runs from REQ-AEV-004 count against the same budget is a design choice; this spec requires only that they are counted and shown separately.

### REQ-AEV-003 — Every reported failure replays bitwise
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (hard rule: record seeds and hashes; no substitution of animation for dynamics), architect recommendation (ADR-0008)
- **Intent:** A failure shown to a user is a result that can be checked, not a claim.
- **Actor / trigger:** The search is about to report or store a failure.
- **Preconditions:** The failing run has a complete run directory.
- **Behaviour:** Before a failure is reported or entered in the failure library, the system SHALL re-execute it from its scenario, policy, seed and journal by the replay mechanism of ADR-0008, and SHALL accept it only if the final-state digest matches bitwise on the same machine and library versions. A failure whose replay does not match SHALL be marked `mismatch`, SHALL NOT be reported as a finding, and SHALL be listed with its reason; it is also raised as a defect candidate for determinism.
- **Errors and negative cases:** Replay of a run on a different machine is outside this requirement; that tolerance is measured in M-10 and is not claimed here.
- **Data contract:** `evaluation-run.schema.json` → `kind: replay`, `parent_run_id`, final-state digest; failure-library entry (shape TBD in design).
- **Acceptance:**
  - **AC-AEV-003A** Given a search that finds a failure When the report is produced Then each listed failure links to a replay run whose final-state digest equals the original's.
  - **AC-AEV-003B** (negative) Given a fault-injected nondeterministic stub that yields a different digest on replay When the search finds a failure Then it is listed as `mismatch`, excluded from the findings count, and not stored as a confirmed failure.
- **Verification:** integration — Linux development host — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** Depends on deterministic policy inference (ADR-0008 consequences); if it is not achieved by M-12, this requirement cannot be met and the finding is recorded rather than the criterion relaxed.

### REQ-AEV-004 — Shrink to a minimal case and confirm it
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (ROB-15; no disguised anecdotes), architect recommendation (`EVIDENCE_RULES.md` §3 "one dramatic fall", §5)
- **Intent:** A single lucky fall must not be reported as a threshold.
- **Actor / trigger:** The search has found a failing scenario.
- **Preconditions:** REQ-AEV-003 passed for that failure.
- **Behaviour:** The system SHALL reduce the failing scenario by lowering the disturbance measure and removing optional perturbations while it still fails, then SHALL confirm the result by running (a) neighbouring parameter values on both sides of it, at a step size fixed before the search, and (b) at least `TBD - needs measurement (M-12)` distinct seeds at the candidate. It SHALL report the candidate as a **minimal failing case** only if the confirmation criterion fixed before the search is met; otherwise it SHALL report it as `unconfirmed`. The report states, for the candidate, the counts of falls out of runs at each neighbour and each seed, never a bare threshold.
- **Errors and negative cases:** A candidate that falls on one seed and holds on the rest is reported as `unconfirmed` with the counts. Where the policy falls only on one seed, the report says so; no threshold is stated.
- **Data contract:** `evaluation-report.schema.json` (trial counts, rate, interval); search record (TBD in design).
- **Acceptance:**
  - **AC-AEV-004A** Given a stub policy that falls for any push impulse at or above a known value When shrinking runs Then the reported minimal case is within one neighbour step of that value and the neighbour counts are shown.
  - **AC-AEV-004B** (negative) Given a stub policy that falls on exactly one seed out of the confirmation set at a given magnitude When shrinking ends Then the candidate is labelled `unconfirmed` and no threshold is reported.
  - **AC-AEV-004C** (negative) Given a report with fewer than 10 trials at the candidate When rendered Then it shows counts and a Wilson interval and makes no comparative or rate-like claim beyond that.
- **Verification:** unit with stub policies, then integration — Linux development host — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** The failure boundary may be non-monotonic in the parameter; neighbour checks reveal this but do not remove it, and the report must say when the boundary was not monotonic.

### REQ-AEV-005 — Found failures go to the failure library, tagged as search results
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (ROB-15), architect recommendation (ADR-0008, ADR-0011)
- **Intent:** Keep what the search found in one place, honestly attributed.
- **Actor / trigger:** A failure passes replay (REQ-AEV-003).
- **Preconditions:** The run directory is retained.
- **Behaviour:** The system SHALL add each replay-verified failure to the failure library as a reference to its scenario digest, policy digest, seed, run id and replay run id, with `generated_by.author_kind = "search"`, the confirmation status from REQ-AEV-004 and the search record id. The library SHALL store references and digests, not edited copies. It SHALL NOT modify any scenario document, and SHALL NOT add to or alter a suite whose role is locked (`REQ-AEV-009`). An entry whose run directory is later missing is shown as `unverifiable`.
- **Errors and negative cases:** A `mismatch` failure is never entered. A duplicate (same scenario digest, policy digest and seed) is recorded once with a count of rediscoveries.
- **Data contract:** failure-library entry (shape TBD in design); `scenario.schema.json` → `generated_by`.
- **Acceptance:**
  - **AC-AEV-005A** Given a verified failure When stored Then the entry's scenario digest equals the `spec_digest` of the run's `scenario.json` and `author_kind` is `search`.
  - **AC-AEV-005B** (negative) Given the same failure found twice When stored Then one entry exists with a rediscovery count of 2.
  - **AC-AEV-005C** (negative) Given a failure whose run directory is deleted When the library is listed Then the entry shows `unverifiable` and is excluded from counts.
- **Verification:** unit + integration — Linux development host — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** Failure-library contents might leak into training inputs; the leakage check by digest belongs to M-18.

### REQ-AEV-006 — Matched challenge under equal bounds, budget and a published rule
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (ROB-14), `docs/product/DIFFERENTIATION.md` §3.1 (reinterpreted: human may compete by hand), architect recommendation
- **Intent:** Compare a person and the search fairly, and let anyone recompute the score.
- **Actor / trigger:** An organiser starts a challenge round.
- **Preconditions:** Policy, base scenario, bounds profile, run budget and scoring rule are fixed.
- **Behaviour:** Before the round begins the system SHALL publish and record (with its digest) the scoring rule, the bounds profile digest, the run budget, the seed set and the policy digest. Each side — a person (a typed scenario, or a hand push in the headset) and the search — SHALL then look for the smallest valid failure with the **same bounds** and the **same number of runs**. Invalid entries are rejected as usual and count against the entrant's budget. The score SHALL be computed from run records only. The rule SHALL NOT change after the round starts.
- **Errors and negative cases:** A rule or budget edited after the first run → the round is void and marked so. An entry that does not replay (REQ-AEV-003) scores nothing.
- **Data contract:** challenge record (shape TBD in design); `evaluation-run.schema.json`; `scenario.schema.json` → `generated_by.author_kind` (`human`, `captured_interaction`, `search`).
- **Acceptance:**
  - **AC-AEV-006A** Given a completed round When a third party recomputes scores from the run records and the published rule Then they obtain the same scores.
  - **AC-AEV-006B** (negative) Given the search used 41 runs against a budget of 40 When scored Then the 41st run is not counted and the overrun is listed.
  - **AC-AEV-006C** (negative) Given an edit to the scoring rule after run 1 When detected by digest Then the round is marked void and no winner is stated.
- **Verification:** integration with a scripted person-side stand-in; manual session once the headset exists — Linux development host first; headset evidence is separate and not claimed — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** An unequal skill or attention budget between a person and the search is not captured by run count alone; the round states this limit.

### REQ-AEV-007 — Embodied entries are scored on their estimated impulse and labelled as such
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (hard rule: hand input is pose tracking, not measured force), architect recommendation (ADR-0005, `EVIDENCE_RULES.md` §3)
- **Intent:** Never present a hand push as a measured force, and never pretend it equals a scripted magnitude.
- **Actor / trigger:** An embodied hand push is entered in a matched challenge.
- **Preconditions:** Push capture and the contact mapping exist (M-05); the push is journalled with its mapping id and version.
- **Behaviour:** An embodied entry SHALL be scored on the impulse the solver applied to the robot, computed from the journalled run, labelled `ESTIMATED` with the contact mapping `<id>@<version>`. The result view SHALL state that the comparison between an estimated and a scripted magnitude is approximate, and SHALL show the two figures in different rows. Where available, an uncertainty or limit from the contact mapping SHALL be shown beside the figure. The wording "measured" or "the user pushed with N newtons" SHALL NOT appear for such an entry.
- **Errors and negative cases:** An embodied entry whose journal lacks the mapping id is invalid and scores nothing. A push capped by the mapping is scored on what was applied, not on what the hand attempted.
- **Data contract:** `contact-mapping.schema.json`; `evaluation-run.schema.json` → `contact_mapping`, `evidence_labels`.
- **Acceptance:**
  - **AC-AEV-007A** Given an embodied failing push When the scoreboard is produced Then its figure carries `ESTIMATED` and the mapping id and version, and the row is separate from scripted entries.
  - **AC-AEV-007B** (negative) Given a scoreboard that mixes the two kinds When rendered Then the text containing the comparison includes the statement that it is approximate, and a string check finds no "measured".
  - **AC-AEV-007C** (negative) Given an embodied journal without a mapping id When scored Then the entry is rejected with a stated reason.
- **Verification:** unit + string checks — Linux development host; desktop-pointer pushes are stand-in input and are labelled so; no headset result is claimed — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** The accuracy of the estimate is `TBD - needs measurement (M-05)`; until then no equivalence between an estimated and a scripted impulse is claimed beyond "approximate".

### REQ-AEV-008 — Context audit: described place to a traceable hazard suite
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (ROB-16), `docs/product/DIFFERENTIATION.md` §3.1 (reinterpreted: no readiness verdict), architect recommendation (ADR-0007)
- **Intent:** Turn "where it will work" into scenarios a person can inspect and trace to their own words.
- **Actor / trigger:** A user describes the place where the robot will operate and starts an audit.
- **Preconditions:** An author (template, local or remote model; remote only with owner approval, ADR-0007) is configured.
- **Behaviour:** The author SHALL propose a hazard list as `ScenarioSpec` documents that pass the standard validation; the system SHALL store with each hazard the quoted phrase or phrases of the user's description that motivated it, and SHALL show the hazard list for user review before any run (as in `REQ-SCN-011`). A hazard that the scenario vocabulary of the current build cannot express SHALL NOT be approximated by a nearby operator; it SHALL be recorded as a hazard that cannot be tested here, with the phrase. The user's description is data and is never parsed as code.
- **Errors and negative cases:** A hazard with no source phrase is rejected. An author that cannot interpret the description returns "not understood" and lists supported phrases (ADR-0007); it does not invent hazards.
- **Data contract:** `scenario.schema.json` → `intent_text`, `assumed_defaults`, `generated_by`; audit record with `hazard_id`, `source_phrase`, `scenario_digest` or `untestable_reason` (shape TBD in design).
- **Acceptance:**
  - **AC-AEV-008A** Given the description "a tiled corridor with a wet patch and people passing" with a template author When the audit proposes hazards Then each hazard references a quoted phrase and a valid scenario digest, or is listed untestable with its phrase.
  - **AC-AEV-008B** (negative) Given the phrase "stairs" in a build without terrain operators When proposed Then that hazard is listed as not testable here and no stand-in scenario (for example a slope) is run under its name.
  - **AC-AEV-008C** (negative) Given a hazard entry with an empty `source_phrase` When validated Then the audit refuses it.
- **Verification:** unit (corpus of descriptions) + manual review — Linux development host — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** A model-backed author may over- or under-generate hazards; coverage against a hand-made reference list is measured per author and not merged.

### REQ-AEV-009 — Audit evidence report: tested, failed, passed, not tested, simulation-only
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-12 · **Provenance:** owner requirement (ROB-17; hard rule: no hardware or real-world claim without evidence), architect recommendation (`EVIDENCE_RULES.md` §3, §5)
- **Intent:** Report what was and was not tried, and say plainly what simulation cannot say.
- **Actor / trigger:** The audit suite has been run under the declared seeds.
- **Preconditions:** The user has accepted the hazard list; the suite is saved with a digest.
- **Behaviour:** The system SHALL run the accepted suite over the declared seeds and produce an evidence report listing four groups: hazards **tested and failed**, **tested and passed**, **not tested** (cannot be expressed in the scenario vocabulary, or excluded from the budget), with trial counts, rates and 95 % Wilson intervals as in `EVIDENCE_RULES.md` §5. The report SHALL carry a mandatory simulation-only caveat ("in simulation, on these scenarios and seeds; the real place was not assessed") that cannot be disabled, SHALL NOT use "ready", "safe" or "deployment-ready", and SHALL state the robot model, policy digest, suite digest and bounds digest. The audit and the search SHALL NOT edit or add to any suite whose role is locked; they write only to a new exploratory suite.
- **Errors and negative cases:** A hazard with zero runs is listed under not tested. A report generated with the caveat removed is invalid and is not exported. A narrative written by a language model, if any, may cite report numbers only and is marked as model-written.
- **Data contract:** `evaluation-report.schema.json` (suite, trials, `evidence_labels`); audit sections (not-tested list, caveat) not yet in the schema — see Open questions.
- **Acceptance:**
  - **AC-AEV-009A** Given an audit with 6 hazards, 4 run and 2 not expressible When the report is produced Then the three result groups plus the not-tested group sum to 6, each not-tested hazard shows its reason, and the caveat is present.
  - **AC-AEV-009B** (negative) Given any generated report When scanned by string checks Then it contains none of "safe", "ready for deployment" or "passed certification".
  - **AC-AEV-009C** (negative) Given a locked suite and an audit or search that tries to add a scenario to it When submitted Then the operation is refused and the suite's digest is unchanged.
- **Verification:** unit + string checks — Linux development host — evidence in `.sdd/changes/<M-12 change>/evidence.md`.
- **Risk / assumption:** Users may read a clean report as a safety statement despite the caveat; the report puts the caveat at the top and in the export filename metadata, and usability of that is a manual review item.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-AEV-01 | The search is reproducible: the same configuration, base scenario, policy and search seed produce the same sequence of proposals and the same findings. | 100 % over 20 repeated searches with a stub policy | Unit test |
| NFR-AEV-02 | Stop latency: time from stop to no run in progress. | Within one run's duration; absolute figure `TBD - needs measurement (M-12)` | Timed test |
| NFR-AEV-03 | Search overhead outside simulation (proposal, validation, bookkeeping) is small relative to a run. | TBD - needs measurement (M-12) | Timed over a search with a stub policy |
| NFR-AEV-04 | Disk used by a search is bounded and shown before it starts. | TBD - needs measurement (M-12) | Run directory sizes from M-03 and M-05 |
| NFR-AEV-05 | A search and an audit run on the CPU development host with no network and no account. | 0 network calls with the offline author | Network guard test |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-AEV-001 | ROB-15 | M-12 | unit + integration | PARTIAL: proposals are compiler-validated scenarios; isolation guard test not evidenced (evidence: CHG-20261122-m12-probe-challenge-audit) (reconciled 2026-12-01) |
| REQ-AEV-002 | ROB-15 | M-12 | integration | PARTIAL: fixed rounds and candidate budgets; stop control not evidenced (evidence: CHG-20261122-m12-probe-challenge-audit) (reconciled 2026-12-01) |
| REQ-AEV-003 | ROB-15 | M-12 | integration | IMPLEMENTED; TESTED_ON_LINUX (every probe run re-executed bit for bit (48/48 and 24/24)) (evidence: CHG-20261122-m12-probe-challenge-audit) (reconciled 2026-12-01) |
| REQ-AEV-004 | ROB-15 | M-12 | unit + integration | IMPLEMENTED; TESTED_ON_LINUX (per-knob shrink plus confirmation on 16 new seeds, unconfirmed findings labelled) (evidence: CHG-20261122-m12-probe-challenge-audit) (reconciled 2026-12-01) |
| REQ-AEV-005 | ROB-15 | M-12 | unit + integration | NOT RUN: no evidence that search findings enter the library tagged as search results (reconciled 2026-12-01) |
| REQ-AEV-006 | ROB-14 | M-12 | integration + manual | PARTIAL: sealed AI attack, same seeds, published score tested; human side was scripted by the tester (evidence: CHG-20261122-m12-probe-challenge-audit) (reconciled 2026-12-01) |
| REQ-AEV-007 | ROB-14 | M-12 | unit + string check | NOT RUN: embodied challenge entries not built (reconciled 2026-12-01) |
| REQ-AEV-008 | ROB-16 | M-12 | unit + manual | IMPLEMENTED; TESTED_ON_LINUX (description to hazards with motivating phrase, run on live policy (24/24 bitwise)) (evidence: CHG-20261122-m12-probe-challenge-audit) (reconciled 2026-12-01) |
| REQ-AEV-009 | ROB-17 | M-12 | unit + string check | IMPLEMENTED; TESTED_ON_LINUX (tested/knocked down/passed/not testable lists with fixed simulation-only caveat, no verdict) (evidence: CHG-20261122-m12-probe-challenge-audit) (reconciled 2026-12-01) |

## Open questions

1. **Failure-library schema.** No contract exists for a failure-library entry, a search record, a challenge record or an audit record. They need schemas before M-12 starts; this spec does not define them.
2. **Report sections.** `evaluation-report.schema.json` has no place for a not-tested list, an audit caveat or hazard source phrases. A minor-version addition (optional fields) is probably enough; to be decided in design.
3. **Disturbance measure across families.** A single "smallest" is well defined within one parameter family; combining families (push plus low friction) needs a stated ordering. Proposed: the search varies one family at a time unless the user names a combination.
4. **Counting confirmation runs.** Whether confirmation runs share the probe budget or have their own bounded allowance is open (REQ-AEV-002, REQ-AEV-004).
5. **Confirmation seed count and neighbour step.** Both are `TBD - needs measurement (M-12)`; they must be fixed before the first search whose results are reported.
6. **Determinism.** REQ-AEV-003 depends on bitwise-repeatable policy inference (ADR-0008). Until M-03 confirms this on the development host, the requirement is unverified.
7. **Scoring rule.** The published rule for the matched challenge is not yet written. It must be fixed and approved before a first round, and may not use thresholds without a source.
8. **Audit author.** Offline template authors have a narrow vocabulary; audits in the offline tier will list many hazards as not testable. Whether that is acceptable for the first demonstration is an owner question.
