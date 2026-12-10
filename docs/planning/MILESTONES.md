# Milestones — dependency-ordered roadmap with gates

**Status:** PROPOSED (architect recommendation, 2026-11-11). Not owner-approved. **Implementation status is given per milestone (the `Status` lines below); a milestone without one is not built.** Statuses use the evidence vocabulary of `docs/validation/EVIDENCE_RULES.md`; nothing is `TESTED_ON_WINDOWS`.
**Sequencing authority:** delegated to the architect by DEC-013. The owner approves the plan as a whole and any consequential change.
**Platform:** Linux, CPU-only development host (DEC-017, ADR-0001). Windows verification is M-10.

Effort figures are **rough hypotheses** in focused working days for one developer with an AI coding assistant. They are not commitments and carry no dates. A milestone is finished when its gate evidence exists, not when time is spent.

> **Current sequence (2026-11-22, DEC-019):** Nemesis feature parity on the desktop comes first. The build order is now
> M-01 → M-03 → M-06 → **M-22** → **M-23** → M-11 → M-15 → M-12 → M-17 → M-18 → **M-24**, then the immersive track
> (M-02, M-04, M-05, M-07, M-09, M-13, M-14, M-16, M-10, M-19–M-21). Rationale, the feature map and the Microduck envelope are in
> [`NEMESIS_PARITY.md`](NEMESIS_PARITY.md). Milestone IDs are unchanged so requirements stay traceable; the detailed
> sections below still describe each milestone's scope, except that M-06 now includes the OpenAI author (formerly M-08)
> and requirement milestone tags will be re-checked when each milestone is planned.

## 1. Overview

| ID | Title | Phase | Depends on | Effort (hypothesis) | Gate in one line |
|---|---|---|---|---|---|
| M-00 | Plan and foundation approved | 0 Foundation | — | done on approval | Owner approves plan, ADRs, DEC-018 |
| M-01 | Spike: Microduck walks under its real policy on this machine | 1 Feasibility | M-00 | 1–2 | Policy-driven walking in CPU MuJoCo, measured, with licences recorded |
| M-02 | Spike: headset link | 1 Feasibility | M-00 | 1–2 (+ headset access) | Poses round-trip between a real Quest 3 and the host, latency measured |
| M-03 | Evaluation kernel | 2 Core loop | M-01 | 3–5 | Scripted pushes, fall/recovery metrics, journal, bitwise replay, multi-seed report |
| M-04 | Live view | 2 Core loop | M-02, M-03 | 3–4 | Authoritative robot visible in desktop browser and Quest, latency shown |
| M-05 | Embodied push | 2 Core loop | M-04 | 4–6 | Hand and controller pushes via bounded proxy, logged, replayable, capturable as test cases |
| M-06 | Scenario language | 2 Core loop | M-03 | 3–4 | Typed scenarios, bounds, rejection, offline text author, review-and-confirm |
| M-07 | **First demonstration gate** | 2 Core loop | M-05, M-06 | 2–3 | The full demonstration contract passes its quantitative protocol |
| M-08 | Language models and voice | 3 Language & objects | M-07 | 3–5 | Optional model author and host-side speech, same validation path |
| M-09 | Object workspace | 3 Language & objects | M-07 | 4–6 | "Ball in my hand", grab, throw, object-to-robot impacts |
| M-10 | Windows verification | 4 Research platform | M-03 (earliest), hardware | 1–3 | Full suite on native Windows; cross-platform replay tolerance measured |
| M-11 | Suites, policy registry, comparison, run bundles | 4 Research platform | M-07 | 4–6 | Locked suites, paired policy comparison, failure library, export/import |
| M-12 | Automated probing, matched challenge, context audit | 4 Research platform | M-08, M-11 | 5–8 | Budgeted search finds minimal failures; human-vs-search on equal terms; audit report |
| M-13 | Motion capture dataset | 4 Research platform | M-05 | 3–5 | Opt-in, consented, synchronised head/hand export with gap masks |
| M-14 | Mixed-reality mode | 5 MR & perception | M-05 | 3–5 | Robot and bench anchored in the real room in passthrough |
| M-15 | Photo-to-scenario and terrain | 5 MR & perception | M-06, M-08 | 6–10 | Photo → proposed terrain with stated uncertainty, user-confirmed |
| M-16 | Real-object association and tracking | 5 MR & perception | M-09, M-14 | research | Real held object confirmed and mapped, with honest pose uncertainty |
| M-17 | Spike: training feasibility | 6 Learning | M-11, **GPU hardware** | 2–4 | A real training run changes a checkpoint on available hardware, or a documented "not feasible" |
| M-18 | Failure-targeted fine-tuning with gated promotion | 6 Learning | M-17 | 6–10 | Genuine PPO fine-tune, evaluated on frozen suites, human-recorded promotion |
| M-19 | Spatial controls and declarative bindings (simulation only) | 7 Controls & ecosystem | M-09 | 4–6 | Generated control panels bound to validated simulation actions |
| M-20 | External device connectors | 7 Controls & ecosystem | M-19 | research | Reviewed drivers, permissions, dry-run, stop — one low-risk device |
| M-21 | More robots, plug-in contracts, extra observers | 7 Controls & ecosystem | M-11 | 5–8 per robot | A second robot passes the adapter contract tests |
| M-22 | Web lab (desktop parity: stress test by text or voice, replay, seeds, spoken results, cost ledger) | 2b Parity | M-03, M-06 | 5–8 | A sentence or spoken request becomes a validated scenario, runs over seeds, and is shown as replay + measured results in the browser |
| M-23 | Live sandbox (host-streamed interactive simulation, pointer pushes, two policies side by side) | 2b Parity | M-03, M-22 | 3–5 | Browser shows the authoritative simulation live; bounded pointer pushes are logged and replayable |
| M-24 | Share and export (bundles, share page, clips) | 2b Parity | M-22, M-11 | 2–4 | A run can be exported, shared and re-checked elsewhere |

```
M-00 ─┬─ M-01 ── M-03 ─┬─ M-06 ───────────┐
      │                ├─ M-10 (when a Windows machine is available)
      └─ M-02 ─────────┴─ M-04 ── M-05 ───┴─ M-07 ─┬─ M-08 ─┬─ M-12
                                    │              ├─ M-09 ─┼─ M-19 ── M-20
                                    ├─ M-13        ├─ M-11 ─┼─ M-17 ── M-18
                                    └─ M-14 ───────┴────────┴─ M-15, M-16, M-21
```

### Two paths over one architecture

- **Demonstration path (hackathon):** M-01 → M-02 → M-03 → M-04 → M-05 → M-06 → **M-07**. Stretch, in order of audience impact per unit of risk: M-09 (ball in hand), then M-08 (voice and model author). Everything shown is real simulation and real policy inference; nothing on this path requires a GPU, a model or a network service.
- **Platform path (research tool / startup):** M-10, M-11, M-12, M-13, then M-14 onward. This is where locked suites, comparison, automated probing, datasets and learning arrive.

Both paths use the same host, contracts and evidence rules. No demonstration-only shortcuts are planned.

### Why this order

1. **Retire the two existential risks first, independently.** "Does the robot actually walk under its policy here?" (M-01) and "Does the headset actually talk to the host?" (M-02) do not depend on each other. Either failing changes the plan, so both come before any product code.
2. **Evidence before spectacle.** The evaluation kernel (M-03) comes before the headset view (M-04). Once it exists, everything a person later does in the headset is automatically logged, replayable and measurable.
3. **The differentiator next.** The embodied push (M-05) is the product's reason to exist and its hardest interaction problem; it gets attention before language features that are better understood.
4. **Language after physics.** The scenario language (M-06) needs the perturbation operators from M-03 to compile to. It can proceed in parallel with M-04/M-05 because it needs no headset.
5. **Learning last, and only on real hardware.** Training needs a GPU that is not present (ADR-0011) and suites that do not exist until M-11.

## 2. What must be real and what may be an openly labelled stand-in

| Aspect | From which milestone it must be real | Permitted stand-in before that, always labelled |
|---|---|---|
| Robot dynamics (MuJoCo) | M-01 | none — there is no milestone where animation is acceptable |
| Policy inference driving the robot | M-01 | none |
| Scripted disturbance as an applied force | M-03 | none |
| Fall and recovery from simulator state | M-03 | none |
| Headset rendering of host state | M-04 on device (M-02 proves the link with a test object) | desktop browser view, labelled as desktop |
| Hand/controller input | M-05 on device | desktop pointer or emulator input, recorded as `source_device: desktop_pointer / desktop_emulator`, evidence label `MOCK` for the input only |
| Natural-language authoring | M-06 template author (real, limited vocabulary) | — |
| Model-backed authoring and voice | M-08 | template author; "not available in this build" message |
| Training | M-18 | none — until then the command answers "training is not available in this build" |
| Windows | M-10 | `UNVERIFIED` |

## 3. Phase 0 — Foundation

### M-00 — Plan and foundation approved

- **Objective:** an agreed plan, architecture and specification base before any product code.
- **Delivered by this planning pass:** product documents, 12 ADRs, conventions, 16 specification modules, 13 JSON Schema contracts with valid and must-reject examples, this roadmap, traceability, risk register, threat model, test strategy, evidence rules, updated agent instructions, two validators.
- **Gate (D1/D2):** the owner (a) confirms or corrects DEC-018, (b) approves or amends ADR-0001…0012, (c) approves starting M-01 and M-02. Specs remain `PROPOSED` until approved; approval can be per module.
- **Evidence:** `python scripts/validate_foundation.py` and `scripts/validate_contracts.py` pass (results recorded in `.sdd/changes/CHG-20261111-foundation-plan/evidence.md`).

## 4. Phase 1 — Feasibility spikes

Spike code lives in `spikes/`, is disposable, and exists to produce evidence. Each spike ends with a short evidence file and a go / change-plan decision.

### M-01 — Spike: Microduck walks under its real policy on this machine

- **Objective:** show, on the development host, that the upstream Microduck model loads in CPU MuJoCo and that an upstream policy drives it to walk — and write down exactly which files, versions and licences were involved.
- **Value:** converts assumptions A-001 and A-002 into observations; fixes the robot manifest values every later milestone depends on.
- **Prerequisites:** M-00; network access to fetch upstream files; about 1 GiB free disk (no training stack).
- **In scope:**
  1. Python 3.12 environment with only `mujoco`, `onnxruntime`, `numpy` at the versions upstream locks, plus the upstream actuator-model library if it installs standalone.
  2. Fetch the upstream model directory and policy files at pinned revisions into a git-ignored directory; record digests.
  3. Load each model variant; print bodies, joints, actuators, sensors, total mass, timestep; compare with what was read from upstream files.
  4. Run the upstream inference script unmodified (Linux) as the reference behaviour.
  5. Write a minimal independent adapter (observation assembly, action application) and compare its actions step-by-step with the reference for the same start state and command.
  6. Run with and without the upstream actuator model; record the difference in behaviour.
  7. Measure real-time factor, single-threaded, headless.
  8. Apply one scripted external force to the trunk and observe a fall or recovery, as a smoke test only.
  9. Read and record every licence directly (policies repository, actuator-model library).
- **Out of scope:** any reusable runtime, journal, metrics, networking, rendering beyond MuJoCo's own viewer.
- **Deliverables:** `spikes/m01_microduck_cpu/`; draft `assets/manifests/microduck.robot.json` and one `*.policy.json`; `docs/references/PROVENANCE_REGISTER.md`; evidence file with commands, versions, outputs.
- **Demonstration script:** (1) one command creates the environment; (2) one command fetches assets and prints digests; (3) one command opens the viewer with the robot walking forward under the policy; (4) the operator changes the velocity command and the robot responds; (5) a scripted shove is applied and the robot visibly reacts; (6) the same run headless prints real-time factor and a final-state digest; (7) the run is repeated and prints the same digest.
- **Acceptance criteria:**
  - A-1 The model loads without modification; reported joint count is 14 actuated plus a floating base, and total mass is within 5 % of 0.737 kg (the value computed from upstream XML). Any difference is explained.
  - A-2 Under the policy with a forward command, the base travels forward for 20 simulated seconds without the fall condition (tilt > 40° or base height < 0.08 m — upstream's own stand-and-walk thresholds). Commanded versus achieved speed is recorded.
  - A-3 The independent adapter's actions match the upstream script's to within 1e-5 for 500 consecutive control steps from the same state, or the difference is explained.
  - A-4 Two identical headless runs give identical final-state digests.
  - A-5 Real-time factor ≥ 1 with margin to spare; the number is recorded. (Expectation, not yet measured: far above 1 for one small robot.)
  - A-6 Licences of every fetched file class are recorded from the licence text itself.
  - A-7 The effect of the actuator model (with/without) is recorded, and the manifest states which configuration matches training.
- **Deterministic tests:** digest repeatability; adapter-versus-reference action comparison; model facts versus manifest.
- **Hardware/software:** development host only.
- **Risks and fallbacks:**
  - Actuator-model library does not install standalone → try vendoring only its inference-time function if its licence allows; else run with native actuators, **label the policy behaviour as off-nominal**, and measure how far walking degrades. If walking fails without it, this becomes the blocking issue to solve before M-03.
  - Policy files not downloadable or licence unclear → use only what is clearly licensed; if nothing is, stop and raise with the owner (this would be a genuine blocker).
  - Observation layout mismatch (walking fails) → use the upstream script as the oracle and bisect channel by channel.
  - Policies trained on a different model variant than assumed → record per-policy variant; choose the variant that matches.
- **Definition of done:** evidence file committed; manifests drafted; A-1…A-7 each marked PASS / FAIL with output; go or change-plan decision recorded. **Proof level reached: P2** (policy-driven dynamics), `TESTED_ON_LINUX`.

### M-02 — Spike: headset link

- **Objective:** show that a WebXR page in Quest Browser on a real Quest 3 can hold an immersive session, receive poses from the host, and send head, hand and controller poses back, with measured rates and latency.
- **Value:** converts A-003 into an observation and validates ADR-0002 and ADR-0004 before a client is built on them.
- **Prerequisites:** M-00; **physical access to a Quest 3 on the same Wi-Fi as the host.** Developer mode and a USB cable are optional: they only enable the `adb reverse` route. The Wi-Fi route (`irsp serve --lan`: HTTPS with a self-signed certificate + pairing code) needs neither (amended 2026-11-27: the owner cannot enable developer mode on the available headset).
- **Status 2026-11-27:** everything up to and including the emulator step is done (`.sdd/changes/CHG-20261127-m02-m05-headset-emulated/evidence.md`); B-1…B-7 are `NOT RUN` on the device; protocol in `tests/device/QUEST_SESSION_SHEET.md`.
- **Status 2026-11-28:** first real Quest 3 session over USB (`.sdd/changes/CHG-20261128-m07-quest-session/evidence.md`). B-1, B-2, B-4 (USB route only) and B-5 are `TESTED_ON_QUEST`: 77,208 samples, 0 rejected; input→ack median about 18 ms, p95 about 23 ms; 72 Hz. B-3, B-6 and B-7 wait on the owner's observations. The Wi-Fi route is still `NOT RUN`.
- **In scope:**
  1. A minimal host process: serves one page, one WebSocket, echoes time-sync, publishes the pose of a test object moving on a known trajectory at 60 Hz, logs received input.
  2. A minimal page: enters `immersive-vr`, renders the test object and the user's tracked hands/controllers, sends input samples, shows received rate and round-trip latency.
  3. The single frame-conversion function (`X` ↔ `W`) with unit tests.
  4. Desktop run with an emulator first; then the same page on the headset over Wi-Fi with a self-signed certificate (no developer mode); USB (`adb reverse`) only if developer mode becomes available.
  5. Observations on device: hand joint update rate; behaviour of simultaneous hands and controllers; what the API reports when a hand is occluded or leaves view; available refresh rates; microphone permission prompt.
- **Out of scope:** the robot, physics, any interaction, any persistent client architecture.
- **Deliverables:** `spikes/m02_xr_link/`; evidence file including headset OS and browser versions; filled `tests/device/` record sheet; measured values entered into the budgets marked `TBD - needs measurement` in the XR specs.
- **Demonstration script:** (1) start the host; (2) open the page on the desktop with the emulator — the test object moves, emulated hand poses arrive at the host; (3) connect the headset by USB and open the page; (4) enter VR and see the object move smoothly; (5) wave hands — host log shows 25 joints per hand; (6) pick up controllers — host log shows controller poses; (7) the on-screen panel shows input rate, snapshot rate and round-trip latency with uncertainty; (8) repeat over Wi-Fi.
- **Acceptance criteria:**
  - B-1 Immersive session starts on Quest 3; versions recorded.
  - B-2 Host receives hand-joint samples and controller samples that pass `xr-input-sample.schema.json`.
  - B-3 A known host-side pose appears at the expected place and orientation in the headset (frame conversion correct, checked with an asymmetric test object and a printed checklist).
  - B-4 Round-trip latency (input sample → host → snapshot acknowledging it → client) measured over at least 60 s: median, 95th percentile and clock-offset uncertainty recorded for USB and Wi-Fi. **No pass threshold is set before measurement**; the result sets the budget.
  - B-5 Measured hand-joint update rate and controller rate recorded.
  - B-6 Behaviour on tracking loss recorded (null poses, emulated flag).
  - B-7 Disconnect and reconnect leaves the host running and the log consistent.
- **Deterministic tests:** frame-conversion unit tests; schema validation of captured input; a scripted socket client reproducing the session without a headset.
- **Hardware/software:** development host, Quest 3, USB cable, Wi-Fi network both devices share.
- **Risks and fallbacks:**
  - No headset access yet → complete everything up to the emulator step, mark B-1…B-7 `NOT RUN` for the device, and proceed with M-03/M-06 (which need no headset) while access is arranged. M-04's device gate cannot pass until this is done.
  - Hand tracking unusable for interaction at measured rates → controllers become the primary push instrument for M-05; hand push is limited to slow contact; native-client fallback evaluated (ADR-0002).
  - Wi-Fi jitter too high → USB tethering is the supported demonstration mode; transport upgrade recorded as a later change.
- **Definition of done:** evidence file with all measurements; go / change-plan decision on ADR-0002. **Proof level: link only** (no robot), `TESTED_ON_QUEST` for the items observed on device.

## 5. Phase 2 — Core loop (demonstration path)

### M-03 — Evaluation kernel

- **Objective:** a headless, deterministic evaluation core: run the robot under a policy, apply scripted disturbances, decide fall/recovery, write evidence, re-execute and check it, and aggregate over seeds.
- **Value:** this is the measured-evidence backbone (ROB-02, ROB-06, ROB-07, DATA-01, SIM-07). After it, every later feature inherits logging and replay.
- **Prerequisites:** M-01 go decision.
- **In scope:** robot adapter rewritten against `specs/robot-microduck`; fixed-step runtime with step-latched events; perturbation operators `force_pulse`, `friction_change`, `payload`, `gravity_change`, `command_change`; fall/recovery detector with the robot's thresholds; run directory, journal and trace; replay-by-re-execution with digest check; multi-seed batch runner; `EvaluationReport` with interval estimates; contract tests of code against schemas; hand-written `ScenarioSpec` files (no author yet).
- **Out of scope:** networking, clients, natural language, embodied input, sensor-noise and actuator operators (M-11), terrain shapes (M-15).
- **Deliverables:** `host/irsp/{contracts,robots,sim,evaluation}`; CLI `eval run`, `eval replay`, `eval report`; a small nominal-sanity suite; unit, integration and contract tests.
- **Demonstration script:** (1) show a hand-written scenario file: walk forward, 3 N push from the right at 2 s for 0.2 s; (2) run it once — the report line says fell or recovered, with recovery time; (3) run 20 seeds — fall rate with a 95 % interval; (4) open a run directory and show manifest, journal and trace; (5) replay one run — "bitwise match"; (6) edit the push to 500 N — the run is refused with the bound and the reason; (7) sweep push magnitude and print fall rate versus force.
- **Acceptance criteria:**
  - C-1 Nominal: on flat ground with no disturbance, 0 falls in 20 seeds × 20 s. If not, the baseline is not meaningful and the gate fails.
  - C-2 A scripted `force_pulse` is applied at the stated body, direction, magnitude and time: the journal's applied-force record matches the spec exactly, and the integrated impulse equals magnitude × duration within one physics step's worth.
  - C-3 Fall detection agrees with a hand-labelled set of at least 10 recorded runs (falls, recoveries, near-falls).
  - C-4 Replay of any run on the same machine gives a bitwise-identical final-state digest.
  - C-5 Same spec and seed → identical result; different seeds differ only through declared randomisation.
  - C-6 A spec violating the robot's bounds is rejected with path, value and limit; nothing is simulated.
  - C-7 An aborted run still leaves a valid manifest with status and reason.
  - C-8 Every report number is recomputable from the listed runs by an independent script.
- **Deterministic tests:** all of the above are automated and run headless in seconds to minutes on CPU.
- **Risks and fallbacks:** ONNX inference nondeterminism across threads → force single-thread deterministic execution; baseline falls in nominal conditions → revisit model variant / actuator model from M-01 before proceeding; detector thresholds unsuitable → thresholds are data in the manifest, tuned against the labelled set and versioned.
- **Definition of done:** tests pass; evidence file; requirements touched marked `IMPLEMENTED`, then `VERIFIED` after independent verification. **Proof level: P4** (repeatable evaluation) for scripted disturbances, `TESTED_ON_LINUX`.

### M-04 — Live view

- **Objective:** see the authoritative simulation live, at correct scale, in a desktop browser and in the headset, with latency and data provenance on screen.
- **Value:** XR-01, XR-17, ROB-22, DATA-11 (desktop observer), DATA-12.
- **Prerequisites:** M-03; M-02 (device gate needs the headset).
- **In scope:** host server (`serve`) publishing `scene_description` and `state_snapshot`; client application skeleton (net, frames, view, xr, ui); robot rendered from fetched upstream meshes with attribution; snapshot interpolation with displayed render delay; **bench placement** (robot on a virtual bench at a comfortable height, 1:1 scale) and recenter; permanent data-mode badge (`LIVE SIMULATION` / `REPLAY` / `MOCK`); status panel (snapshot rate, real-time factor, latency ± uncertainty); observer role; start/pause/reset from the desktop; viewing a replay.
- **Out of scope:** any input that affects physics; passthrough; voice.
- **Deliverables:** `host/irsp/server`, `client/`; device record sheet; measured budgets written into `specs/xr-runtime`.
- **Demonstration script:** (1) `serve` starts and prints a local address; (2) desktop browser shows the robot walking; (3) headset opens the same address and enters VR; (4) the robot stands on a bench in front of the user at true size; (5) the user walks around it; (6) the desktop operator fires the scripted push from M-03 — both views show the reaction; (7) the badge reads LIVE SIMULATION; (8) the operator starts a replay of that run — the badge reads REPLAY and the motion matches; (9) recenter moves the bench in front of the user; (10) pulling the cable shows a clear "disconnected" state, and reconnecting resumes viewing.
- **Acceptance criteria:**
  - D-1 Body poses in the client match host state: an automated test client reconstructs poses from snapshots within 1e-6 m; on device, an asymmetric calibration object appears at the expected place.
  - D-2 Scale is 1:1 by default: a 0.10 m reference cube measures 0.10 m against the controller (manual check, recorded).
  - D-3 Headset frame rate is recorded over a 5-minute session; the comfort budget is set from M-02/M-04 measurement (`TBD - needs measurement`; the acceptance value is fixed in the spec before the gate is assessed).
  - D-4 Displayed latency equals the independently logged value within the stated uncertainty.
  - D-5 The data-mode badge is always visible and always correct across live, replay and mock sources (automated UI test in the desktop build).
  - D-6 Network drop → visible disconnected state within 1 s; no frozen robot presented as live.
  - D-7 The robot's motion shown is never extrapolated beyond the newest snapshot.
- **Risks and fallbacks:** mesh loading or rendering cost on the headset → simplified visual geometry (kept under the mesh licence terms) or primitive stand-ins, labelled; Wi-Fi jitter → USB mode.
- **Definition of done:** automated tests pass; device sheet completed on a real Quest 3. **Proof level: P2 displayed live**; on-device items `TESTED_ON_QUEST`.

### M-05 — Embodied push

- **Objective:** a person pushes the simulated robot with a bare hand or a controller; the push is a bounded physical contact inside the simulation; it is visible, logged, replayable, and convertible into a repeatable test case.
- **Value:** the core differentiator. XR-02, XR-03 (push/poke), XR-04, XR-18, ROB-04, CON-05 (stop behaviour), ROB-18 (first form).
- **Prerequisites:** M-04; ADR-0005 approved.
- **In scope:** contact mapping v1 and its calibration tests; proxies for palm, index fingertip and controller tip; push-target collision shapes on trunk and head (documented model modification, identity-tested); input pipeline (validate → latch → drive proxies); all guard rails (rate limit, teleport, tracking loss, stale input, saturation); emergency stop (controller button, two-open-palms gesture, desktop key); contact overlay (real hand, proxy, tether, estimated-force readout, tracking-quality indicator); interaction events in the journal; replay of embodied runs; **push capture** — export an interaction as a `force_profile` perturbation; desktop pointer push for development, labelled; optional controller vibration on contact as a cosmetic.
- **Out of scope:** grabbing, lifting or throwing (M-09); objects; language.
- **Deliverables:** `host/irsp/interaction`; client XR input and overlay; contact-mapping file with calibration evidence; `tests/device/` push protocol.
- **Demonstration script:** (1) robot walking on the bench in VR; (2) the user slowly presses its side with a fingertip — the proxy touches, the tether stays short, the readout shows about 1 N (estimated), the robot leans and recovers; (3) a firmer sustained push — the readout rises to the ceiling, the tether stretches, the robot falls; (4) reset; (5) a fast slap — the overlay shows "rate-limited", no force spike; (6) the same with a controller as a prod; (7) hand moved out of view mid-push — the proxy disengages, event shown; (8) emergency-stop gesture pauses everything; (9) on the desktop, the last push is listed with peak force and impulse (estimated) and outcome; (10) "capture as test case" turns it into a scenario, which is then run on 20 seeds from the command line.
- **Acceptance criteria:**
  - E-1 Ceiling: sustained contact force on the robot never exceeds the mapping's ceiling beyond the calibrated tolerance, in synthetic tests and across all recorded device sessions.
  - E-2 Impact bound: delivered impulse in the synthetic impact test is within the predicted bound.
  - E-3 Each guard rail fires on its synthetic trigger and produces its event, with no force above the ceiling.
  - E-4 Identity: with no proxy present, the modified model reproduces the unmodified model's run exactly.
  - E-5 An embodied run re-executed from its journal gives a bitwise-identical final state on the same machine.
  - E-6 Every force shown to the user or written to a report from an embodied interaction carries the estimated label and the mapping id and version (automated check over UI strings and report output).
  - E-7 Emergency stop disengages all proxies within one control step of receipt and pauses the run.
  - E-8 On a real Quest 3, a scripted protocol of 10 slow hand pushes and 10 controller pushes each registers as a contact (hit rate recorded), with input age and tracking gaps reported per push. Thresholds for "usable" are set from M-02 data before the gate is assessed.
  - E-9 A captured push, replayed as a `force_profile` on the same seed and policy, applies the recorded force history exactly (journal comparison).
- **Deterministic tests:** E-1…E-7 and E-9 automated with synthetic and recorded input streams; no headset needed.
- **Risks and fallbacks:** hand input too coarse → controller-first, hand limited to slow contact; proxy instability (oscillation, tunnelling on a small light robot) → larger proxy shapes, lower stiffness, the weld-constraint variant from ADR-0005, sub-stepping; users find the force ceiling unsatisfying → adjustable profiles ("gentle", "firm") as separate mapping versions, never an unbounded mode.
- **Definition of done:** automated suite passes; device protocol sheet completed; mapping marked `CALIBRATED_IN_SIM`. **Proof level: P5** (embodied, on device) once E-8 is observed on the headset; before that, P3 with `MOCK` input.

### M-06 — Scenario language

- **Objective:** a typed, bounded, inspectable scenario language with a compiler, plus an offline text author and a review-and-confirm step.
- **Value:** SIM-01 (constrained form), SIM-05, SIM-06, SIM-08, ROB-05.
- **Prerequisites:** M-03. Independent of M-04/M-05; can proceed in parallel.
- **In scope:** compiler with three validation layers and reject-not-clamp; canonical serialisation and digest; `assumed_defaults`; template author covering the version-1 vocabulary (task and speed; floor friction; slope; gravity; payload; push direction, strength, time, duration; embodied testing on/off); "not understood" responses that list supported phrases; desktop review screen showing every number, defaults highlighted, accept/reject; text entry from the desktop (and an in-headset panel if cheap); explanation of each parameter in plain language with units.
- **Out of scope:** language models, voice, live mid-run edits (M-08); objects (M-09).
- **Deliverables:** `host/irsp/scenario`; request corpus with expected outcomes; review UI.
- **Demonstration script:** (1) type "walk forward on a slippery floor and push it from the right with 3 newtons after 2 seconds"; (2) the review screen shows friction, command speed, push vector, start and duration, with assumed values marked; (3) accept — it runs; (4) type "apply ten billion newtons" — rejected, showing the robot's limit and why; (5) type "make it dance" — "not understood", with the supported phrases; (6) edit one number in the review screen and re-validate; (7) show that the saved scenario file is the same document the kernel ran, by digest.
- **Acceptance criteria:**
  - F-1 Every request in the corpus produces its expected outcome class (valid spec with specified fields / rejection with specified code / not understood).
  - F-2 No out-of-bounds value is ever executed or silently altered (property test over generated specs).
  - F-3 A spec containing an unknown field, a code-like string in any field, or a path is rejected at the schema layer.
  - F-4 The digest is stable across runs and platforms for the same content.
  - F-5 Every assumed value appears in `assumed_defaults` and on the review screen.
  - F-6 Nothing executes without an accept decision in interactive mode.
- **Risks and fallbacks:** template coverage feels narrow → acceptable for the gate; the vocabulary list is shown in the UI, and M-08 widens it.
- **Definition of done:** tests pass; corpus results recorded. **Proof level:** authoring `IMPLEMENTED` with a deterministic author.

### M-07 — First demonstration gate

- **Objective:** the integrated experience in `docs/project/DEMONSTRATION_CONTRACT.md` works end to end and passes a quantitative protocol.
- **Prerequisites:** M-05, M-06.
- **In scope:** integration; an evidence report view (desktop) with scripted and embodied results kept separate; the locked nominal-sanity suite; an About panel with licences and attributions; a rehearsed operator guide; fixes found in rehearsal. No new capability.
- **Demonstration script (the hackathon demonstration, about four minutes):**
  1. Desktop: the robot walks under its policy; the badge reads LIVE SIMULATION; one sentence on what is real.
  2. Type a scenario in plain language; the numeric review appears; accept.
  3. Put on the headset; the robot is on the bench at true size.
  4. Push it gently with a finger: it recovers; the estimated force is shown.
  5. Push harder: it falls. Reset.
  6. Use a controller for a sharper prod: outcome shown.
  7. Capture the last push as a test case.
  8. Desktop: run that captured push and the typed scripted push across 20 seeds; fall rates with intervals appear, scripted and captured in separate rows.
  9. Replay one run in the headset; the badge reads REPLAY; the checker reports a bitwise match.
  10. Show the report's caveats: forces are model-based estimates; tracking gaps and latency for this session; policies are upstream pre-trained; nothing was trained.
- **Quantitative protocol and success measures:** defined in `docs/validation/TEST_STRATEGY.md` §"First-demonstration protocol". In brief: nominal suite passes; force-sweep curve produced with intervals; scripted repeatability exact; embodied session re-executes exactly; tracking and latency statistics reported; every claim on screen maps to a proof level.
- **Acceptance criteria:** all gates C, D, E, F still pass on the integrated build; the protocol's report is generated from runs made in one sitting on a real Quest 3; an independent re-computation of the report matches.
- **Fallback if the headset gate cannot be met in time:** present with the desktop pointer and the emulator, stated plainly as such on screen and in speech, with the device items marked `NOT RUN`. This is a weaker demonstration and is described as one.
- **Definition of done:** protocol report archived with the run bundle; owner sign-off. **Proof level: P5.**
- **Status 2026-11-28:** machinery built.
  - **Built:** the protocol runner `irsp protocol run` with fixed conditions; guided trials D and E (VR pads **10 HAND / 10 CTRL**); the Protocol report view; replay in the headset; the About panel; the operator guide; the independent recompute `scripts/recompute_protocol.py`.
  - **Scripted dry run:** A, B and G pass on fresh seeds; 320/320 runs bitwise; 0 recompute mismatches.
  - **Open:** blocks D, E, F and H on the Quest by the owner, the rehearsal, the honesty review and sign-off.
  - **2026-11-28 later:** protocol report `01a22022…` at **P5** under protocol 1.1.0 (DEC-023: controller block optional). Remaining: honesty review, rehearsal, owner sign-off.
  - Evidence: `.sdd/changes/CHG-20261128-m07-quest-session/evidence.md`.

## 6. Phase 3 — Language and objects

### M-08 — Language models and voice

- **Objective:** widen authoring beyond templates, and add speech, without widening what can be executed.
- **Scope:** `ScenarioAuthor` adapters for an optional local model and an optional remote API (off by default, owner-approved, key supplied at run time); schema-constrained output; rejection-and-repair loop shown as successive proposals; host-side speech-to-text from headset microphone audio with the transcript shown before use; mid-run edits ("lower gravity", "make the floor grippier") applied as new validated specs at a step boundary and logged; plain-language explanation of results that cites only computed numbers.
- **Exclusions:** the author gets no tools and no access to tracking data or files.
- **Acceptance:** the M-06 corpus plus a free-form corpus, reported per author; every out-of-bounds or hostile request ends in rejection, never execution; transcription accuracy and latency on the development CPU measured and reported; with no author configured the system says so.
- **Risks:** no local model fits the disk or runs acceptably on CPU → local tier recorded as infeasible on this machine and re-tested on GPU hardware; remote tier needs owner approval → without it, M-08 delivers speech + templates only.
- **Capabilities:** SIM-01 (full), SIM-02, SIM-04, SIM-09.

- **Status 2026-12-01:** live environment edits by text or voice (gravity, friction, slope, reset; applied at a step boundary after accept, journalled, replayed) and the VR TALK / ACCEPT pads. TESTED_ON_LINUX for the host; the pads are client code, headset NOT RUN. Evidence: `.sdd/changes/CHG-20261201-m08-m09-m14-m16-xr/evidence.md`.

### M-09 — Object workspace

- **Objective:** create and handle physics objects by voice or text and by hand: the "ball in my hand" experience.
- **Scope:** object operators (sphere, box, capsule, cylinder) with mass, size and friction bounds; spawn in hand or at a place; grasp as a force-limited constraint between proxy and object; release and throw with velocity from the proxy's simulated motion; object-to-robot impacts logged as interaction events with source `object`; pinch to grab, two-hand confirm gesture, controller grip; property edits by language; object count and energy limits.
- **Honesty points:** throw velocity comes from the simulated proxy, which is rate-limited — fast throws are capped and shown as capped; the hand is tracked at a modest rate.
- **Acceptance:** spawn-in-hand lands in the tracked palm or gives a clear retry when the hand is not tracked; held object's constraint force bounded; thrown object's launch velocity equals the proxy's within tolerance; impacts on the robot appear in the journal and replay exactly; limits enforced.
- **Capabilities:** SIM-03, XR-03 (grab/throw), XR-05, XR-06, XR-07, ROB-18.
- **Status 2026-11-28:** live-bench objects built (`.sdd/changes/CHG-20261128-m09-objects/evidence.md`): typed proposals with an explicit accept, the limits `bench-objects@1.0.0`, spawn in the hand or at a pose, a 5 N grasp, throw at the proxy's velocity, the energy limit, impacts recorded as ESTIMATED, bit-for-bit replay. All TESTED_ON_LINUX with synthetic input. The device checks (sheet §4b) are `NOT RUN`. The two-hand confirm, implements and objects in scripted runs are DEFERRED.

- **Status 2026-12-01:** scripted objects in Test runs (`environment.objects`, contact begin/end journalled) and the two-hand confirm gesture are now built (the 2026-11-28 DEFERRED note for these is superseded; implements stay DEFERRED). TESTED_ON_LINUX; device NOT RUN. Evidence: `.sdd/changes/CHG-20261201-m08-m09-m14-m16-xr/evidence.md`.

## 7. Phase 4 — Research platform

### M-10 — Windows verification (floating)

- **Trigger:** a Windows machine is available. Can run any time after M-03; repeated after M-07.
- **Scope:** install and run using the same commands in PowerShell without WSL; full deterministic suite; measure cross-platform replay differences and set the tolerance; headset connection from Windows (`adb`, firewall, certificate); record GPU presence without requiring it; write the Windows setup guide from what was actually typed.
- **Acceptance:** suite passes on Windows; cross-platform tolerance measured and written into `specs/evaluation`; any Windows-only defect recorded and fixed or listed. Evidence label `TESTED_ON_WINDOWS`.
- **Capabilities:** DATA-09.

### M-11 — Suites, policy registry, comparison, run bundles

- **Scope:** locked suites with roles and digests; policy registry with lineage and origin labels; switching policies in a session; paired-by-seed comparison with exact tests and permitted-claim levels; failure library (searchable store of runs that ended in falls, with their scenarios); additional operators `sensor_noise`, `actuator_scale`, `action_delay`; export and import of run bundles with integrity check; trial counts and margins derived from measured variance.
- **Acceptance:** comparing a policy with itself yields "no difference"; comparing two upstream policies yields a result labelled as two pre-trained policies; a tampered bundle is rejected; suite digests change when content changes.
- **Capabilities:** ROB-08, ROB-09, ROB-13, ROB-20, DATA-02 (export), DATA-06, DATA-08, SIM-08 (extended).

### M-12 — Automated probing, matched challenge, context audit

- **Scope:** a budgeted search over scenario parameters for the smallest disturbance that causes a fall, with shrinking to a minimal case; a challenge format in which a person (embodied or typed) and the search each look for the smallest valid failure under the same bounds and budget, scored by a stated rule; a context audit — the user describes where the robot will operate, an author proposes a hazard list as validated scenarios, the suite is run, and a report states what was tested, what failed, and what simulation cannot say about the real place.
- **Exclusions:** the search proposes specs only; it has no other capability. No real-world readiness claim.
- **Acceptance:** search respects its budget and bounds; found failures replay; the minimal case is verified by re-running neighbours; challenge scoring is reproducible; audit report lists untested hazards and carries the simulation-only caveat.
- **Capabilities:** ROB-14, ROB-15, ROB-16, ROB-17.

### M-13 — Motion capture dataset

- **Scope:** explicit opt-in with a visible recording indicator and one-gesture stop; head pose, hand joints, controller poses, and synchronised simulation events; per-sample validity masks; measured rates; export with manifest (`motion-capture-session.schema.json`); local-only storage, deletion; optional passthrough video as a separate consent, subject to the browser's camera permission.
- **Capability boundary, stated in the product:** the headset provides head position and orientation. It does not provide facial expression, and eye gaze is not available on this headset; "where the face points" is the head-forward direction. Raw human motion is not robot actions.
- **Acceptance:** nothing is stored without consent; export validates; gap masks match injected gaps; deletion removes all files; synchronisation error between pose and simulation events measured and stated.
- **Capabilities:** XR-14, XR-15, XR-16, DATA-03, DATA-04.

## 8. Phase 5 — Mixed reality and perception

- **Status 2026-11-28:** proof of concept built (DEC-024; `.sdd/changes/CHG-20261128-m13-capture/evidence.md`): Record/Stop on the desktop and the REC pad in VR; head, hands, controllers, simulation; gap masks; validated manifest; export; delete. TESTED_ON_LINUX and in the emulator; on the device `NOT RUN`.

### M-14 — Mixed-reality mode
Passthrough session on request; bench anchored to a real surface or floor point; anchor persistence; safety boundary reminders; all physics still host-side with a flat virtual support (the real room does not become collision geometry in this milestone). **Capabilities:** XR-08, VIS-04.

- **Status 2026-11-28:** first slice built (`.sdd/changes/CHG-20261128-m14-mr/evidence.md`): explicit Enter MR, passthrough chip, safety acknowledgements, gaze hit-test placement on a real surface, anchor journalled, EXIT MR keeps the run. Emulator only; device checks in sheet §4c `NOT RUN`. Persistent anchors DEFERRED.

- **Status 2026-12-01:** persistent anchors built (SAVE SPOT pad, restore at the next MR session, Forget list). Client code; no automated test; emulator/device NOT RUN. Evidence: `.sdd/changes/CHG-20261201-m08-m09-m14-m16-xr/evidence.md`.

### M-15 — Photo-to-scenario and terrain
Terrain operators (steps, ramps, patches, routes) with bounds; photo → proposed terrain parameters by a perception component, each with stated uncertainty and the label `ESTIMATED`; user confirmation before use; perception runs locally where feasible, otherwise only with owner-approved services; uploaded images treated as sensitive. Requires compute not present on the current machine for local segmentation — feasibility assessed at the start. **Capabilities:** VIS-01, VIS-03, VIS-05.

### M-16 — Real-object association and tracking (research)
Questions to answer before promising anything: can the browser's headset-camera feed (reported about 1280×960) support detecting a held ball; what pose accuracy is achievable; does a native client become necessary. First deliverable is a **hand-relative approximation** (the object is assumed to be in the tracked hand, disclosed as such), with two-hand confirmation; true 6-DoF object tracking only if measured accuracy supports it. **Capabilities:** XR-09, XR-10, XR-11, XR-12, VIS-02, VIS-06.

- **Status 2026-12-01:** first deliverable built: a disclosed hand-relative real-object twin with two-hand confirm, removed when hand tracking is lost. TESTED_ON_LINUX (host); device NOT RUN. The research questions (headset camera, accuracy, native client) are not started. Evidence: `.sdd/changes/CHG-20261201-m08-m09-m14-m16-xr/evidence.md`.

## 9. Phase 6 — Learning

### M-17 — Spike: training feasibility
As specified in ADR-0011. **Gate:** a real run on available hardware changes a checkpoint and throughput is measured — or a documented finding that no local path works, with the export fallback adopted. Requires GPU hardware not present today.

### M-18 — Failure-targeted fine-tuning with gated promotion
Training plane; perturbation distributions built from the failure library; `TrainingJob` records; evaluation on suites frozen before training; leakage check by digest; human-recorded promotion; before/after presented with paired seeds, intervals and the permitted-claim rule. **Capabilities:** ROB-10, ROB-11, ROB-12.

## 10. Phase 7 — Controls, connectors, ecosystem

### M-19 — Spatial controls and declarative bindings (simulation only)
Select the robot or an object and get a generated panel (knobs, sliders, buttons, pads) bound to **validated simulation actions** (command velocity, friction, gravity, object properties). Bindings are data (`generated-connector.schema.json`), proposed by an author, shown, then armed by the user. Gesture-to-action bindings for virtual objects. Global stop. **Capabilities:** XR-13, CON-01, CON-02, CON-05, CON-07.

- **Status 2026-12-01:** panels from text, dry run, host-written permission prompt, arming, 30-minute expiry, watchdog, global stop, audit log; desktop Allow dialog, VR control board and two-hand allow. TESTED_ON_LINUX (host); VR parts NOT RUN. Gesture bindings not built. Evidence: `.sdd/changes/CHG-20261201-m19-m20-connectors/evidence.md`.

### M-20 — External device connectors (research; highest safety sensitivity)
Reviewed, installed drivers expose a fixed action list; agents choose among those actions and never write code; permission prompts, rate and range limits, watchdog, dry run, receipt verification, before/after observation; one low-risk device first (for example a MIDI instrument). Physical robot actuation (CON-06) stays parked behind a separate safety case and owner decision. **Capabilities:** CON-03, CON-04, VIS-07.

- **Status 2026-12-01:** device path built and exercised against ONE simulated device (`virtual-instrument@1.0.0`, MOCK): receipts, before/after observation, confirmed safe state. Real-device drivers are not installed and need the owner's approval (DEC-025); physical robot actuation refused. Owner review of the driver pending. Evidence: `.sdd/changes/CHG-20261201-m19-m20-connectors/evidence.md`.

### M-21 — More robots, plug-in contracts, extra observers
Robot adapter contract tests; a second robot (chosen for permissive licensing) passing them; scenario operator and robot plug-in documentation; phone or webcam observer view. **Capabilities:** ROB-19, DATA-07, DATA-11 (phone/webcam).

- **Status 2026-12-01 (DEC-025):** Unitree G1 humanoid and Go2 quadruped added with pre-trained CPU policies, a generic legged-robot module, contract tests over three robots, per-robot contact mappings, floor staging in VR, robot picker, observer view (`?observe=1`), plug-in guide. TESTED_ON_LINUX; headset and Windows NOT RUN. G1/Go2 bounds are placeholders. Evidence: `.sdd/changes/CHG-20261201-m21-robots/evidence.md`.

## 11. Parked research (kept in the vision, not scheduled)

| Capability | Why parked | What would unpark it |
|---|---|---|
| ROB-21 demonstration-informed robot learning | Needs M-13 data, M-18 training and a retargeting method that does not exist here | A concrete task where human hand motion maps to this robot's actions |
| DATA-05 embodiment retargeting | Open research problem; robot-specific | Same |
| CON-06 physical robot actuation | No robot available (DEC-009); high safety risk | A robot, a safety case and an owner decision |

## 12. Gate discipline

- A gate is assessed against criteria fixed **before** the measurements are taken. Where a threshold is `TBD - needs measurement`, the preceding spike supplies the number and the spec is updated before the gate is assessed.
- A failed gate is a result. It is recorded with its evidence and leads to a fix, a fallback named above, or a change proposal — never to a relabelled pass.
- Each milestone has a change workspace under `.sdd/changes/` holding its plan, evidence and review.
