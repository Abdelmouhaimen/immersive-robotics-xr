# Differentiation and source-idea mapping

**Status:** PROPOSED (2026-11-11). Not owner-approved.
**Rule:** ideas may be learned from the inspiration projects; code, text, names, prompts, schemas and interface designs are not taken from them (ADR-0012). Descriptions of those projects below come from the owner's transcripts and from reading their public repositories through a page summariser on 2026-11-11; they are the authors' claims, not verified here.

## 1. What is original here

| # | Original element | Why it matters |
|---|---|---|
| 1 | **The tester is inside the test.** A person disturbs the robot with their own hands at true scale, in the same simulation that produces the evidence. | Physical intuition about where and how to unbalance a robot is hard to type as vectors and timings. |
| 2 | **Push capture.** A hand push becomes a named, replayable test case that can be run on any policy and seed. | Connects exploratory, embodied testing to repeatable evaluation. |
| 3 | **A bounded, declared contact model.** Force-limited virtual coupling, versioned and calibrated, with the solver's contact force logged as an estimate. | Makes hand interaction physically coherent and honestly describable. |
| 4 | **Limits are part of the display.** The user sees their real hand, the simulated proxy, and the gap between them when the model caps the push. | Turns a tracking limitation into legible information. |
| 5 | **Replay by re-execution, with a checker.** Every run, including embodied ones, can be re-run and verified bitwise on the same machine. | Evidence instead of footage. |
| 6 | **Reject, don't clamp.** Out-of-bounds requests are refused with the limit and reason. | The logged scenario is always the one the user asked for. |
| 7 | **A proof ladder in the product.** Each result states the level of proof behind it. | Prevents the usual slide from demo to overclaim. |
| 8 | **Runs on a CPU laptop with no account.** Offline default author, no GPU path required. | Usable by anyone with a headset and a computer. |
| 9 | **Bench-scale interaction.** A small robot on a virtual bench at arm's length. | A different feel from an arena of large robots: closer to handling a lab instrument. |

Outward framing avoids "X in VR" and "X plus Y". The product is described by what the user does: stand at the bench, push the robot, keep the evidence.

## 2. Names and phrases not to reuse

From Nemesis: Break it; Real places; Autopilot; Live deployment; Readiness report; You vs Muse; Playground; Quick shove; Open mode; "Train it to survive this"; "Teach it this shove"; "Physics wins"; gauntlet; counterexample bank.

From ControlAnything: Annotate / Control; Now panel; wrist menu; Connector Workshop; Motion lab; Buddy; Air Theremin; sim room; LIVE / FIXTURE / TEMPLATE badges; "Give me knobs for this"; "Play it with my hands".

Our vocabulary instead:

| Concept | Our term |
|---|---|
| Hands-on session with the robot | **Bench session** |
| Seeded batch evaluation | **Protocol run** |
| Saving a hand push as a test | **Push capture** |
| Stored failing runs | **Failure library** |
| Locked scenario sets | **Suites** (nominal, target, regression, held-out) |
| Automated search for failures | **Automated probing** |
| Human versus search | **Matched challenge** |
| Describe a workplace, get hazards tested | **Context audit** |
| Report | **Evidence report** |
| Data provenance indicator | **LIVE SIMULATION / REPLAY / MOCK** |
| Objects by voice and hand | **Object workspace** |
| Generated controls | **Control panels** and **bindings** |

(The capability ledger `CAPABILITY_INVENTORY.md` keeps its original row labels; those are internal references, not product names.)

## 3. Mapping of every source idea

Disposition: **Retain** (same intent, our own design) · **Reinterpret** (changed to fit this product) · **Postpone** (kept, later milestone) · **Exclude** (not built, reason given).

### 3.1 From Nemesis

| Source idea | Disposition | Our form | Milestone | Capability IDs |
|---|---|---|---|---|
| Say or type an attack; it becomes real physics | Retain | Typed scenario with numeric review and accept; voice later | M-06, M-08 | SIM-01, SIM-02, ROB-05 |
| Validated structured program, never executed code | Retain, stricter | Declarative spec; reject instead of clamp; robot-scaled bounds | M-06 | SIM-06 |
| Timed shoves on the trunk | Retain | `force_pulse` at a body point, direction relative to world or robot heading | M-03 | ROB-05 |
| Friction, slope, payload, motor strength, latency, sensor noise and bias | Retain, staged | Core operators in M-03/M-06; sensing and actuation operators in M-11 | M-03, M-06, M-11 | SIM-08 |
| Stairs, curbs, courses, ice patches | Postpone | Terrain operators | M-15 | VIS-05 |
| Simulator-decided fall; fall rate over seeds | Retain | Detector with robot-specific thresholds; Wilson intervals; recovery time | M-03 | ROB-06, ROB-07 |
| Locked scenario set × seeds | Retain | Suites with roles, locked by digest | M-11 | DATA-08 |
| PPO retraining on found failures | Postpone | Separate training plane; genuine runs only; needs GPU | M-17, M-18 | ROB-10, ROB-11 |
| Promotion gate: better on target, still walks, no regression | Retain | Frozen suites, paired seeds, held-out leakage check, human decision | M-18 | ROB-12 |
| Model explains how the robot fixed its balance | Reinterpret | Narrative may cite only computed numbers and is marked as model-written; no causal story without measurement | M-08, M-11 | SIM-05 |
| Photo → segmented steps → estimated grip → 3D scene | Postpone, reinterpret | Proposed terrain with uncertainty ranges and user confirmation; friction is never "measured" | M-15 | VIS-01, VIS-03 |
| Routes across several surfaces | Postpone | Route operator | M-15 | VIS-05 |
| Human versus model, smallest realistic change wins | Reinterpret | Matched challenge under equal bounds and budget, with a published scoring rule; the human may compete **by hand** | M-12 | ROB-14 |
| Describe a workplace; hazards generated and tested; report | Reinterpret | Context audit with tested / failed / untested lists and a mandatory simulation-only caveat; no readiness verdict | M-12 | ROB-16, ROB-17 |
| Fully autonomous failure hunting | Retain, bounded | Automated probing with run and time budgets and a stop control; proposes specs only | M-12 | ROB-15 |
| Browser sandbox with real-time physics in the page | Reinterpret | Desktop browser is a **viewer** of host physics, plus pointer pushes labelled as stand-in input; no in-page physics | M-04, M-05 | ROB-18, DATA-11 |
| Quadrupeds and humanoids | Postpone | Second robot through the adapter contract | M-21 | ROB-19 |
| Run everything locally on one large GPU | Exclude as a requirement | Core runs on CPU; large local models are optional and unverified | — | — |
| Before/after: original falls, trained survives | Postpone | Only after M-18, with paired seeds and intervals; before that, comparing two upstream policies is labelled as such | M-11, M-18 | ROB-08 |

### 3.2 From ControlAnything

| Source idea | Disposition | Our form | Milestone | Capability IDs |
|---|---|---|---|---|
| Quest 3 hand tracking as primary input | Retain | Hands and controllers drive bounded proxies | M-05 | XR-02, XR-03 |
| Pinch to select | Retain | Pinch to grab objects; two-hand confirm | M-09 | XR-07 |
| Segmentation outlines of real objects, pinch to tag | Postpone | Research milestone with honest pose uncertainty | M-16 | XR-11, VIS-02 |
| Ask for a control; agent builds it | Reinterpret | Agent proposes a **declarative binding** to actions a reviewed driver exposes; no generated code | M-19 | CON-01, CON-02, XR-13 |
| Agent with terminal and file tools writes, tests, deploys a connector | **Exclude** | An agent that writes and runs code with the user's permissions is outside this product's safety model. Replaced by reviewed drivers plus declarative bindings, dry run and receipts. | M-20 (replacement) | CON-03, CON-04 |
| Controls sent back as knobs, keys, pads, or a hand program | Retain (panels), reinterpret (hand program) | Generated panels; gesture bindings as data, not scripts | M-19 | XR-13, CON-07 |
| Touching a simulation shown on a laptop screen | Reinterpret | The simulation is in the headset at true scale; the hand reaches the robot itself | M-05 | XR-02 |
| Third-party application control by gesture | Postpone | Host-application driver, permissioned | M-20 | CON-03 |
| USB MIDI instrument | Postpone | Candidate first low-risk device | M-20 | CON-03 |
| Bluetooth gimbal following head motion | Postpone | Later device driver; range and rate limits | M-20 | CON-03 |
| Physical object controls a virtual thing | Postpone | After real-object association | M-16, M-19 | XR-12, VIS-06 |
| Showing a real object to a virtual avatar; generated sticker | Exclude | Entertainment feature without evaluation value for this audience. Revisit only if an education audience is pursued. | — | — |
| Export of video, head and hand poses as training data | Retain, stricter | Consent scopes, gap masks, measured rates, sync uncertainty, retargeting notice | M-13 | XR-14, XR-15, DATA-03, DATA-04 |
| Labelling of live-generated, recorded and templated behaviour | Retain the principle, own design | Data-mode indicator, author kind on every scenario, evidence labels on every run | M-03, M-04 | DATA-12 |
| Stop gestures and "stop all" | Retain | Emergency stop by gesture, button and key; global stop for bindings | M-05, M-19 | XR-04, CON-05 |
| Output clamps, rate limits, watchdog | Retain | In contact mapping (M-05) and in bindings (M-19/M-20) | M-05, M-19 | CON-05 |
| Works with a phone or webcam instead of a headset | Reinterpret | Desktop viewer first; phone or webcam observer later | M-04, M-21 | DATA-11 |
| Companion computer on macOS | Exclude | Host is Linux now and Windows later; nothing macOS-specific | — | — |
| All models from one vendor | Exclude as a requirement | Authors are provider-agnostic; offline default | — | SIM-09 |

### 3.3 From the owner directly

| Owner idea | Our form | Milestone |
|---|---|---|
| "Make a ball in my hand" by voice | Object spawned in the tracked palm; typed first, voice with M-08 | M-09 |
| Controller sticks like a ping-pong game | Controller as a prod in M-05; as a held implement (paddle-like box proxy) in M-09 | M-05, M-09 |
| Physically holding a real ball, confirming with the other hand | Hand-relative association with two-hand confirmation; true tracking only if measured accuracy allows | M-16 |
| Be inside the simulation created by text | Journey A | M-07 |
| Record head ("face") orientation and hands for training other robots | Dataset capture with head pose; boundary stated; retargeting parked | M-13 |

## 4. Coverage statement

Every row of `docs/project/CAPABILITY_INVENTORY.md` is assigned to a milestone or to parked research in `docs/planning/BACKLOG_TRACEABILITY.md`; `scripts/validate_foundation.py` fails if any capability is unassigned. Three source ideas are excluded outright, each with its reason above: the code-writing agent, the avatar-and-sticker feature, and vendor- or platform-specific requirements.
