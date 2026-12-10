# Decision register — USER-CONFIRMED vs proposed

This file captures facts the owner already gave. Never convert an agent preference into a user confirmation. Future decisions must record author, date, alternative and impact.

| ID | Status | Statement | Source / consequence |
|---|---|---|---|
| DEC-001 | **CONFIRMED** | Build for hackathon, potential startup, and substantive ongoing project. | Balance demonstrability with scalable foundations. |
| DEC-002 | **CONFIRMED** | Focus on robotics developers, engineers and researchers. | Evaluation credibility matters more than generic entertainment. |
| DEC-003 | **CONFIRMED** | Vision includes AI-generated interactive physics playgrounds, VR, optional MR, robotics simulation, RL and training. | Do not delete features from roadmap simply because not MVP. |
| DEC-004 | **CONFIRMED** | Main reliable first experience is **VR testing a robot physically**, inspired by Nemesis-style stress tests. | Physical push/interaction + meaningful dynamics + evidence is the north star. |
| DEC-005 | **CONFIRMED** | Real RL retraining can wait; initial loop supports Nemesis-style scenario/evaluation **with VR testing**. | Do not claim new policy improvement until PPO actually runs. |
| DEC-006 | **CONFIRMED** | Target Meta Quest 3. | Determine and verify native XR runtime. |
| DEC-007 | **CONFIRMED** | Host is Windows with NVIDIA RTX 4070. | Native Windows setup commands and local GPU limits. |
| DEC-008 | **CONFIRMED** | **No WSL**; everything runs on the owner's Windows machine. | Do not rely on Linux, WSL, Docker Linux images or cloud as required paths. |
| DEC-009 | **CONFIRMED** | Microduck is initial robot; simulation only (no physical Microduck available). | Use documented Microduck model and policy assets; simulate and verify. |
| DEC-010 | **CONFIRMED** | The user wants hands, controllers, gestures, real objects, language object creation, and other means of interaction in the product. | Sequencing is delegated, not an invitation to remove choices. |
| DEC-011 | **CONFIRMED** | Human hand poses and head/face orientation should be recorded for potential downstream robot learning. | Design typed capture data with privacy/consent and accurate sensor semantics. |
| DEC-012 | **CONFIRMED** | Include the breadth of Nemesis and ControlAnything concepts, then make the resulting product independently distinctive. | See capability provenance matrix. |
| DEC-013 | **CONFIRMED** | Claude should choose which feature enters which milestone. | No further forced questionnaires/option menus. |
| DEC-014 | **CONFIRMED** | Repo should use detailed skills and spec-driven development. | Include Claude skills, owner context, spec architecture and gated validation. |
| DEC-015 | **CONFIRMED** | Native MuJoCo support on Windows is relevant. | Verify actual dependency chain; basic MuJoCo Windows != whole RL stack. |
| DEC-016 | **INTERPRETATION** | 'Face orientation' likely head orientation measured by headset, not facial-expression recognition. | Preserve wording; verify data available; avoid claiming facial capture. |
| DEC-017 | **CONFIRMED** (2026-11-11) | Development happens **for now on the owner's Linux PC, which has no GPU**. Owner's words: *"we will developp for now in this linux pc which doesnt have a gpu but will use it."* | **Amends DEC-007 and DEC-008 for the current phase** (see "DEC-017 detail" below). Every required path must run CPU-only on Linux. |
| DEC-018 | **INTERPRETATION** of DEC-017 (architect, needs owner confirmation) | "For now" means the Windows + RTX 4070 machine remains a later target rather than being abandoned; DEC-008's *intent* (no WSL on Windows, no required cloud) still holds. | Code and commands stay OS-neutral so the Windows target is not broken; nothing may require a GPU; GPU-dependent work (RL training, large local models) is deferred until GPU hardware is in play. |
| DEC-019 | **CONFIRMED** (2026-11-22) | **First step: full Nemesis feature parity**, reproduced in our own code after studying their source — "we reproduce it not copy paste it; it may be similar in some essential behaviour" — with our own UI, our robots and our experience goals. Immersive (Quest) work continues after. Owner's view: "mainly change of UI and robots and experiences target". | Re-sequences the roadmap: desktop web parity track first (see `docs/planning/NEMESIS_PARITY.md`), XR milestones after. Does not change DEC-004 as the long-term north star. |
| DEC-020 | **CONFIRMED** (2026-11-22) | **OpenAI** may be used as the LLM (and vision) provider and **Deepgram** for speech-to-text and text-to-speech; the owner supplied keys in the git-ignored `.env`. | Answers the remote-model question (PLAN §8 Q5): remote providers are approved for these two services. Model output is still only data validated by the compiler (ADR-0006). Keys are read at run time, never logged or committed. The offline template author remains as a fallback. |
| DEC-021 | **CONFIRMED** (2026-11-22) | Nemesis source may be kept in a local folder "as sources or inspiration". | Stored in `inspiration/nemesis/` (git-ignored). It has **no licence file**, so it is study material only: no code, prompt or UI copying, no redistribution (ADR-0012 still applies). |
| DEC-022 | **CONFIRMED** (2026-11-27) | Next is the Quest track ("let's move to the quest next milestone"). The headset is **not available for now**, and the owner **cannot enable developer mode** because they are not the device's owner. | The headset route is Wi-Fi + HTTPS (`irsp serve --lan`: self-signed certificate + pairing code, ADR-0004 point 3), which needs neither developer mode nor a cable; USB/`adb reverse` becomes optional. Headset work proceeds against the IWER emulator (labelled MOCK) until a device session; on-device criteria stay `NOT RUN` (`tests/device/QUEST_SESSION_SHEET.md`). **Update 2026-11-28:** the owner connected a Quest 3 by USB with developer mode on ("I connected the headset and dev mode activated"). Both routes are now usable: USB (`scripts/quest_usb.py`, sheet §1b) and Wi-Fi. Each latency figure records its route. |
| DEC-023 | **CONFIRMED** (2026-11-28) | "We don't care much about the controller for now." | Demonstration protocol `first-demo@1.1.0`: block E (controller pushes) is optional and reported when run; the "embodied input usable" measure scores block D (fingertip) only. Amended after the first device run (E 6/10); every report under 1.1.0 states this. |
| DEC-024 | **CONFIRMED** (2026-11-28) | M-13 for a proof of concept: record head position and direction, hand joints, controller position and buttons, and what happened in the simulation; press record / stop recording at will; keep until deleted; no licence for now; video and audio are not stored. | Consent notice `capture-notice@1.0` (`docs/product/CAPTURE_CONSENT_NOTICE.md`, now approved): scopes head_pose, hand_joints, controller_pose, sim_events only; retention `manual`; no `export_license`; passthrough_video and audio not offered. Pressing REC with the scopes shown is the participant's opt-in; local storage only (`runs/captures/`). |
| DEC-025 | **CONFIRMED** (2026-12-01) | "Continue implementing until you finish all milestones and all required features, and leave only testing for me. Add a new humanoid robot and the robot dog; find trained ones (we are on a CPU PC), easy ones like the duck mini or cooler robots; reuse Nemesis policies if they have." | M-21 is no longer deferred: add a humanoid and a quadruped with pre-trained policies that run on CPU, from licensed public sources (Nemesis trains its own Go1/G1 weights on GPU and has no licence, so none are reused). Claude builds every remaining milestone that needs no hardware or approval; the owner tests. Still needing the owner: M-10 (a Windows machine), M-20 real devices (explicit approval), M-07 sign-off. |

## Not yet user-approved / architect to research

- ARCH-001: Unity + OpenXR + Quest SDK vs WebXR/Three.js vs other client stacks.
- ARCH-002: Headset-host network transport, state authority and runtime time synchronization.
- ARCH-003: Policy inference engine and native Windows dependency stack.
- ARCH-004: How the live hand/controller push maps to mass, contact impulse or force profile.
- ARCH-005: Local agent provider and which model APIs are used; local Windows only does not guarantee local model availability.
- ARCH-006: Head/hand capture rates, sensor access, missing data handling, consent and data format.
- ARCH-007: Actual method for identifying/tracking real balls/props (not hand pose alone).
- ARCH-008: Support level for local GPU PPO training on 4070 and future hardware.
- ARCH-009: Project brand/name and external visual identity.

## Tension recorded with DEC-019 (2026-11-22)

The owner's first brief asked for a project inspired by the two hackathon winners "without looking it was taken from them"; DEC-019 asks for a full Nemesis feature clone. These are compatible if **features and methods** are reproduced while **code, names, interface, visual design and storytelling** stay original — which is how DEC-019 is worded ("change of UI and robots and experiences target", "reproduce it not copy paste it"). Nemesis has no licence, so copying its code would not be permitted in any case. The names-to-avoid list in `docs/product/DIFFERENTIATION.md` stays in force.

## DEC-017 detail — current development host (recorded 2026-11-11)

- **Author:** owner, in the planning session of 2026-11-11. **Recorded by:** Claude.
- **What changed:** DEC-007 named a Windows + RTX 4070 host and DEC-008 excluded Linux from required paths. The owner has now directed that development proceeds on a Linux PC without a GPU. Because the two conflict, the conflict is recorded here rather than silently resolved.
- **Observed development host (2026-11-11, `OBSERVED`):** Ubuntu 24.04.4 LTS, kernel 7.0, Intel Core Ultra 5 225U (14 threads), Intel Arrow Lake-U integrated graphics, no NVIDIA GPU, 30 GiB RAM, **5.7 GiB free disk (99 % full)**, Python 3.10/3.12/3.13, `uv` 0.12.1, Node 24.11, `adb` present, no PowerShell, no Quest attached at inspection time.
- **Alternatives considered:** (a) keep Windows-only and wait for that machine — rejected, it blocks all progress; (b) Linux-only from now on — rejected, the owner said "for now"; (c) **Linux-first, OS-neutral, Windows kept as a verified-later target** — adopted as DEC-018, pending owner confirmation.
- **Impact:** ADR-0001 (platform policy), ADR-0002 (XR client choice — a Unity toolchain does not fit this machine), ADR-0011 (training deferred, no GPU), `specs/platform-devex/`, `docs/architecture/PLATFORM_COMPATIBILITY_MATRIX.md`, and the evidence vocabulary (`TESTED_ON_LINUX` added).
- **Open questions for the owner (non-blocking):** Is the Windows RTX 4070 machine still planned, and roughly when? May a remote LLM API be used as an *optional* scenario author given this machine cannot run a local model (see ARCH-005, ADR-0007)?

## Architect recommendations awaiting owner approval (2026-11-11)

Recorded as ADRs in `docs/architecture/adr/`. None is owner-approved until the owner says so.

| Open item | Recommendation | ADR |
|---|---|---|
| ARCH-001 XR client stack | WebXR + Three.js in Quest Browser; wire protocol kept client-agnostic so a native client can be added later | ADR-0002 |
| ARCH-002 transport / authority / time sync | Host-authoritative MuJoCo; WebSocket; inputs latched at step boundaries; measured clock offset | ADR-0003, ADR-0004 |
| ARCH-003 policy inference stack | CPU MuJoCo + ONNX Runtime behind a thin robot adapter | ADR-0001, ADR-0010 |
| ARCH-004 push → perturbation mapping | Force-limited virtual-coupled proxy; solver contact force logged as `ESTIMATED`; captured pushes replayable as scripted perturbations | ADR-0005 |
| ARCH-005 agent / model provider | Provider-agnostic author; offline template author is the default; LLM tiers optional | ADR-0007 |
| ARCH-006 capture rates / consent / format | Specified in `specs/dataset-recording/`; thresholds `TBD - needs measurement` | — |
| ARCH-007 real-object tracking | Research milestone; no method selected | — |
| ARCH-008 local GPU PPO | Deferred; decoupled training plane with explicit feasibility spike | ADR-0011 |
| ARCH-009 name / identity | Three candidates in `docs/product/PRD.md`; neutral working name retained | — |

## Priority rule

When a proposed technical decision conflicts with a **CONFIRMED** decision, **the confirmed decision wins**. Where two confirmed decisions conflict (DEC-007/008 vs DEC-017), the later explicit owner direction governs the current phase and the conflict stays visible here. Raise an explicit infeasibility finding instead of silently substituting WSL, a GPU-required path or required cloud compute, or allowing mocked RL to pass as real.
