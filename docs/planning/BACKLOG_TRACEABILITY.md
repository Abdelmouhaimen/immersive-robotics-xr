# Backlog traceability — every capability to a milestone

**Status:** PROPOSED (2026-11-11). Not owner-approved. **All rows are planned, none implemented.**
**Source ledger:** `docs/project/CAPABILITY_INVENTORY.md` (75 capabilities). **Roadmap:** `MILESTONES.md`. **Checked by:** `scripts/validate_foundation.py` (every capability ID must appear here with a milestone or `PARKED`).

Column meanings: **First** = milestone where the capability first exists in usable form; **Grows in** = later milestones that extend it; **Minimal testable behaviour** = the smallest observable thing that would count; **Evidence** = what will show it.

## I. Language-driven simulation and agency

| Capability | First | Grows in | Spec module | Minimal testable behaviour | Evidence |
|---|---|---|---|---|---|
| SIM-01 | M-06 | M-08 | scenario-engine, agent-orchestrator | A typed sentence from the supported vocabulary yields a valid numeric scenario | Request-corpus results |
| SIM-02 | M-08 | — | agent-orchestrator | Spoken request is transcribed on the host, shown, then authored | Transcription accuracy and latency measurements |
| SIM-03 | M-09 | M-15 | object-authoring | A request yields a validated set of primitive objects with bounded properties | Object spec validation tests |
| SIM-04 | M-08 | M-09 | agent-orchestrator | "Lower gravity" mid-run produces a new validated spec applied at a step boundary and journalled | Journal entry and replay |
| SIM-05 | M-06 | M-08 | scenario-engine | Review screen shows every parameter with unit and marks assumed defaults | UI test |
| SIM-06 | M-06 | — | scenario-engine | Out-of-bounds or unknown-field spec is rejected with path, value and limit; nothing runs | Must-reject examples; property test |
| SIM-07 | M-03 | — | physics-runtime, evaluation | Same spec and seed give an identical final-state digest | Determinism test |
| SIM-08 | M-06 | M-11, M-15 | scenario-engine | A spec combining friction, slope, payload and a push compiles and runs | Integration test |
| SIM-09 | M-08 | — | agent-orchestrator | Two authors are swapped by configuration with no runtime change | Corpus run per author |

## II. Human presence and XR interaction

| Capability | First | Grows in | Spec module | Minimal testable behaviour | Evidence |
|---|---|---|---|---|---|
| XR-01 | M-04 | — | xr-runtime | Robot seen at true scale on a real Quest 3 | Device record sheet |
| XR-02 | M-05 | — | xr-interactions | A slow hand push registers as a bounded contact and moves the robot by physics | Calibration tests; device push protocol |
| XR-03 | M-05 | M-09 | xr-interactions, object-authoring | Controller prod registers as contact (M-05); controller grabs and throws (M-09) | Same |
| XR-04 | M-05 | M-19 | xr-interactions | Per-side input mode is unambiguous; emergency stop disengages all proxies within one control step | Stop test |
| XR-05 | M-09 | — | object-authoring | "Ball in my right hand" spawns a ball in the tracked palm or asks to retry | Spawn tests |
| XR-06 | M-09 | — | object-authoring | Grab, release, throw, collide with bounded forces | Grasp and throw tests |
| XR-07 | M-09 | M-19 | object-authoring | Pinch grabs; two-hand gesture confirms | Gesture tests with recorded streams |
| XR-08 | M-14 | — | mr-and-real-object | Passthrough session on request with the bench anchored | Device record sheet |
| XR-09 | M-16 | — | mr-and-real-object | Real held object associated after two-hand confirmation, approximation disclosed | Research report |
| XR-10 | M-16 | — | mr-and-real-object | Object motion follows with stated uncertainty, or is declared infeasible | Research report |
| XR-11 | M-16 | — | mr-and-real-object | A real object is outlined and selected by gesture | Research report |
| XR-12 | M-16 | M-19 | mr-and-real-object, connectors | A physical prop drives a simulation input | Research report |
| XR-13 | M-19 | — | connectors | Selecting the robot yields a generated panel bound to validated actions | Binding validation tests |
| XR-14 | M-13 | — | dataset-recording | Head pose recorded in world frame with timestamps and gap mask | Export validation |
| XR-15 | M-13 | — | dataset-recording | Hand joints recorded per sample with validity | Export validation |
| XR-16 | M-13 | — | dataset-recording | Head-forward direction provided and labelled as such; no gaze or expression claim | Wording check |
| XR-17 | M-04 | M-14 | xr-runtime | Recenter, seated or standing use, frame-rate budget met, no forced locomotion | Device record sheet |
| XR-18 | M-05 | — | xr-interactions | Overlay shows real hand, proxy, tether and estimated force | UI test; device observation |

## III. Robot simulation, evaluation and training

| Capability | First | Grows in | Spec module | Minimal testable behaviour | Evidence |
|---|---|---|---|---|---|
| ROB-01 | M-01 | M-03 | robot-microduck | Upstream model loads; facts match manifest | Spike evidence |
| ROB-02 | M-03 | — | physics-runtime | Fixed-step dynamics with contacts; applied forces match specification | Force-exactness test |
| ROB-03 | M-01 | M-03 | robot-microduck | Policy drives walking; adapter matches upstream reference | Action-comparison test |
| ROB-04 | M-05 | M-09 | xr-interactions | Tracked push becomes bounded simulated contact, logged | Calibration tests |
| ROB-05 | M-06 | M-08 | scenario-engine | "Push from the right" becomes a `force_pulse` (scripted form exists from M-03) | Corpus results |
| ROB-06 | M-03 | — | evaluation | Fall and recovery detected from simulator state; agrees with labelled runs | Detector tests |
| ROB-07 | M-03 | M-11 | evaluation | N seeds produce fall rate with interval and replay links | Report recomputation |
| ROB-08 | M-11 | M-18 | evaluation | Paired comparison yields a permitted claim | Self-comparison null test |
| ROB-09 | M-11 | — | evaluation | Failing runs stored and searchable with provenance | Library tests |
| ROB-10 | M-18 | — | rl-training | A genuine training run produces a new checkpoint with a `TrainingJob` record | Job record; digest change |
| ROB-11 | M-18 | — | rl-training | Training distribution built from the failure library | Job inputs record |
| ROB-12 | M-18 | — | rl-training, evaluation | Promotion only through frozen suites and a human decision | Promotion record |
| ROB-13 | M-11 | M-18 | evaluation, rl-training | Policy registry with digests, origin and lineage | Registry tests |
| ROB-14 | M-12 | — | autonomous-evaluation | Person and search compete under equal bounds with reproducible scoring | Scoring reproduction |
| ROB-15 | M-12 | — | autonomous-evaluation | Budgeted search returns a minimal failing scenario that replays | Search tests |
| ROB-16 | M-12 | — | autonomous-evaluation | Context description yields validated hazard scenarios | Audit run |
| ROB-17 | M-12 | — | autonomous-evaluation | Report lists tested, failed and untested hazards with the simulation-only caveat | Report check |
| ROB-18 | M-05 | M-09 | xr-interactions, object-authoring | Free interaction with robot (M-05) and objects (M-09) | Session journals |
| ROB-19 | M-21 | — | robot-microduck (contract) | A second robot passes adapter contract tests | Contract test run |
| ROB-20 | M-11 | — | evaluation | Policy switched within a session; manifest records it | Integration test |
| ROB-21 | PARKED | — | dataset-recording (note) | — | Needs M-13 data, M-18 training and a retargeting method |
| ROB-22 | M-04 | — | xr-runtime | Product states simulation-only and shows data mode at all times | UI test |

## IV. Real-to-sim and environment understanding

| Capability | First | Grows in | Spec module | Minimal testable behaviour | Evidence |
|---|---|---|---|---|---|
| VIS-01 | M-15 | — | perception-realto-sim | Photo yields a proposed terrain spec for confirmation | Corpus of photos with outcomes |
| VIS-02 | M-16 | — | mr-and-real-object | Outlines of real objects shown in passthrough | Research report |
| VIS-03 | M-15 | — | perception-realto-sim | Every inferred quantity carries a range and the estimated label | Wording and schema check |
| VIS-04 | M-14 | — | mr-and-real-object | Bench anchored to a real surface and persists | Device record sheet |
| VIS-05 | M-15 | — | perception-realto-sim, scenario-engine | Route of several terrain segments compiles and runs | Integration test |
| VIS-06 | M-16 | — | mr-and-real-object | Real prop mapped to a virtual object with disclosed uncertainty | Research report |
| VIS-07 | M-20 | — | connectors | Before/after observation recorded for a device action | Verification record |

## V. Generated control and device bridges

| Capability | First | Grows in | Spec module | Minimal testable behaviour | Evidence |
|---|---|---|---|---|---|
| CON-01 | M-19 | — | connectors | Selecting a simulated thing shows a panel of its supported actions | Binding tests |
| CON-02 | M-19 | M-20 | connectors | Author proposes a binding as data; user arms it | State-machine tests |
| CON-03 | M-20 | — | connectors | One low-risk external device driven through a reviewed driver | Research report; receipts |
| CON-04 | M-20 | — | connectors | Proposal → dry run → human arming → receipt | State-machine tests |
| CON-05 | M-05 | M-19, M-20 | xr-interactions, connectors | Global stop halts proxies (M-05) and bindings (M-19) | Stop tests |
| CON-06 | PARKED | — | connectors (note) | — | Needs a robot, a safety case and an owner decision |
| CON-07 | M-19 | — | connectors | Hand gesture bound to a virtual object action | Binding tests |

## VI. Data, experimentation, collaboration and platform

| Capability | First | Grows in | Spec module | Minimal testable behaviour | Evidence |
|---|---|---|---|---|---|
| DATA-01 | M-03 | M-05 | evaluation | Journal records every external influence by step | Journal schema tests |
| DATA-02 | M-03 | M-11 | evaluation | Replay by re-execution (M-03); export bundle (M-11) | Replay check; bundle integrity test |
| DATA-03 | M-13 | — | dataset-recording | Synchronised head, hand and event streams exported | Export validation |
| DATA-04 | M-13 | — | dataset-recording | Consent scopes, retention and deletion enforced | Consent tests |
| DATA-05 | PARKED | — | dataset-recording (note) | — | Open research; robot-specific |
| DATA-06 | M-11 | — | evaluation | A bundle re-runs on another machine with the same outcome | Cross-machine test |
| DATA-07 | M-21 | — | robot-microduck (contract), scenario-engine | Documented plug-in contracts with tests | Contract tests |
| DATA-08 | M-11 | — | evaluation | Locked suites with roles and digests | Suite digest tests |
| DATA-09 | M-10 | — | platform-devex | Same commands pass on native Windows (reinterpreted: OS-neutral workflow from M-01, Windows verified at M-10) | Windows evidence file |
| DATA-10 | M-00 | all | platform-devex | Specs, ADRs, validators and change workspaces in use | Validator output |
| DATA-11 | M-04 | M-21 | xr-runtime | Desktop observer view (M-04); phone or webcam observer (M-21) | Client tests |
| DATA-12 | M-03 | M-04 | evaluation, xr-runtime | Evidence labels in manifests (M-03) and data-mode indicator in the client (M-04) | Manifest and UI tests |

## Summary

| Bucket | Count |
|---|---|
| First delivered on the demonstration path (M-01…M-07) | 26 |
| First delivered in M-08…M-21 | 46 |
| Parked research | 3 (ROB-21, CON-06, DATA-05) |
| Dropped | 0 |
| **Total** | **75** |

Excluded source ideas that never were capability rows are listed with reasons in `docs/product/DIFFERENTIATION.md` §3.
