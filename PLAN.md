# Engineering plan — start here

**Date:** 2026-11-11 · **Status:** delivered for owner review (milestone M-00). **Nothing is implemented.** No physics, headset or policy code exists in this repository; nothing below has been run except two document validators.
**Working name:** Immersive Robotics Simulation Platform.

> **Update 2026-11-22 (later) — Nemesis parity reached on Linux, Microduck only.** The host (`host/irsp/`) and web lab (`client/`) now implement every row of `NEMESIS_PARITY.md` §3b except a second robot (DEFERRED by the owner) and moderation (DEFERRED; local tool). Tested on Linux only. The sentence "Nothing is implemented" below describes 2026-11-11. Evidence: `.sdd/changes/`.
>
> **Update 2026-11-22 — direction changed (DEC-019):** first reach **Nemesis feature parity** on the desktop with Microduck, OpenAI and Deepgram, then the Quest track. Read [`docs/planning/NEMESIS_PARITY.md`](docs/planning/NEMESIS_PARITY.md) first; it supersedes the build order in §4 below. The rest of this page still describes the foundation and the long-term plan.

## 1. Planning status

| Status | Items |
|---|---|
| **CONFIRMED** (owner; `.sdd/context/DECISIONS.md`) | Hackathon + research tool + possible startup (DEC-001) · audience: robotics developers and researchers (DEC-002) · full vision kept (DEC-003, DEC-012) · first experience is physically testing a simulated robot in VR (DEC-004) · training can wait and is never faked (DEC-005) · Quest 3 (DEC-006) · simulated Microduck first (DEC-009) · hands, controllers, gestures, objects, language all wanted (DEC-010) · record head and hand motion (DEC-011) · architect chooses sequencing (DEC-013) · spec-driven repository (DEC-014) · **development for now on a Linux PC without a GPU (DEC-017, new on 2026-11-11)** |
| **INTERPRETATION awaiting your confirmation** | DEC-018: "for now" means the Windows + RTX 4070 machine remains a later target, so everything stays OS-neutral and Windows is verified in M-10 |
| **ARCHITECT RECOMMENDATION** (12 ADRs, all awaiting approval) | Linux-first, OS-neutral commands (ADR-0001) · WebXR client in Quest Browser (0002) · one authoritative MuJoCo on the host (0003) · WebSocket + validated JSON, USB by default (0004) · force-limited proxy for hand/controller pushes, forces logged as estimates (0005) · scenarios are typed data, rejected not clamped (0006) · offline template author by default, models optional (0007) · run journal and replay by re-execution (0008) · Markdown + JSON Schema, no external spec tool yet (0009) · repository layout and pinning (0010) · training deferred and decoupled (0011) · ideas-not-code from the inspiration projects, assets fetched not committed (0012) |
| **NEEDS VALIDATION** (read in documentation or upstream source; not tested) | Microduck loads and walks under its policy on this machine · the policy behaves without the upstream actuator model · the headset link works and how fast · hand tracking is good enough for pushes · the proxy contact is stable on a 0.74 kg robot · everything fits on a disk with 5.7 GiB free · Windows · full list in `.sdd/context/assumptions.md` |
| **DEFERRED** (in the roadmap, not built early) | Language-model authoring and voice (M-08) · objects in hand (M-09) · Windows verification (M-10) · suites and comparison (M-11) · automated probing (M-12) · dataset capture (M-13) · mixed reality (M-14) · photo-to-scenario (M-15) · real objects (M-16) · training (M-17, M-18) · control panels and connectors (M-19, M-20) · more robots (M-21) |

## 2. The product in three sentences

A robot test bench you can stand at: describe a test in a sentence, review the numbers, then put on the headset and push a physically simulated robot with your own hand or a controller. The push is a bounded contact inside the real simulation, so the robot's reaction is physics, and the force is reported as a model-based estimate. Every run is logged so it can be re-executed and checked, repeated across seeds, and a push made by hand can be saved as a repeatable test case.

More: `docs/product/PRD.md`, `docs/product/DIFFERENTIATION.md`.

## 3. Architecture in one paragraph

One host process (Python 3.12, CPU) runs MuJoCo and the robot's ONNX policy in a fixed-step loop and owns all physical state and all evidence. Clients — a WebXR page in the Quest browser and a desktop browser viewer — render the host's state and send tracked poses over a WebSocket. Tracked hands and controllers drive small force-limited proxy bodies inside the simulation; MuJoCo computes the contact. Language input becomes a typed scenario document that trusted code validates against the robot's limits; nothing a model writes is executed. Training, when it exists, is a separate process on GPU hardware.

More: `docs/architecture/SYSTEM_OVERVIEW.md`, `docs/architecture/TECHNOLOGY_DECISIONS.md`, `docs/architecture/adr/`.

## 4. Roadmap

| Milestone | What it proves | Needs |
|---|---|---|
| M-00 | Plan approved | Your review |
| **M-01** | Microduck walks under its real policy in CPU MuJoCo on this machine; licences recorded | This PC, network |
| **M-02** | A real Quest 3 exchanges poses with the host; latency measured | Quest 3 + USB cable |
| M-03 | Scripted pushes, fall/recovery metrics, journal, bitwise replay, multi-seed report | — |
| M-04 | The live simulation seen at true scale in the headset and on the desktop | Quest 3 |
| M-05 | Hand and controller pushes through the bounded proxy; push capture | Quest 3 |
| M-06 | Typed scenarios from plain text (offline), bounds, rejection, review | — |
| **M-07** | **First demonstration gate** — the full flow passes a quantitative protocol | Quest 3 |
| M-08 … M-21 | Voice and models · objects · Windows · suites · probing · datasets · MR · perception · training · controls · more robots | see roadmap |

M-01 to M-07 is the hackathon path; none of it needs a GPU, a model or a network service. Details, gates, demonstration scripts and fallbacks: `docs/planning/MILESTONES.md`.

## 5. Four findings from the research that you should know

1. **The Microduck meshes are non-commercial** (CC BY-NC-SA 4.0); the code, MJCF and policies are Apache-2.0. Fine for the hackathon and research with attribution; must be resolved before any commercial product. (`RISK-002`, ADR-0012)
2. **The robot's walking model has collision shapes only on its feet.** A hand would pass through the body. The plan adds push-target shapes that cannot affect walking, with a test that proves it. (ADR-0005)
3. **The upstream policy was trained with a specific actuator model** from a separate library whose licence and standalone install are unchecked. M-01 tests with and without it. (`RISK-003`)
4. **This machine can build a WebXR client but not a Unity one**, and hand tracking in the headset browser is about 30 Hz with no confidence value. Controllers are the precision instrument for fast pushes; hands for slow-to-moderate ones. (ADR-0002, `RISK-006`)

Also: Nemesis has no licence file, so nothing may be copied from it — ideas only. The robot is small (about 0.74 kg, 25 cm), so forces are a few newtons, not hundreds.

## 6. What was written

```
PLAN.md                                   this page
CLAUDE.md, AGENTS.md, README.md           updated for the Linux / no-GPU direction
.sdd/context/                             DECISIONS (DEC-017, DEC-018 added), assumptions, project
.sdd/changes/CHG-20261111-foundation-plan/   proposal + evidence for this planning pass
docs/product/                             PRD, DIFFERENTIATION (every source idea: retain / reinterpret / postpone / exclude)
docs/architecture/                        CONVENTIONS, SYSTEM_OVERVIEW, TECHNOLOGY_DECISIONS, THREAT_MODEL,
                                          PLATFORM_COMPATIBILITY_MATRIX, adr/ADR-0001 … ADR-0012
docs/planning/                            MILESTONES, BACKLOG_TRACEABILITY (75 capabilities), RISK_REGISTER
docs/validation/                          EVIDENCE_RULES, TEST_STRATEGY (incl. first-demonstration protocol)
specs/<16 modules>/requirements.md        194 requirements, each with milestone, acceptance criteria, verification
specs/**/*.schema.json                    14 JSON Schema contracts
specs/**/examples/                        18 valid examples, 11 must-reject examples
scripts/validate_foundation.py            structure, IDs, traceability, no-shell-scripts rule
scripts/validate_contracts.py             schemas and examples
```

Spec modules: scenario-engine · physics-runtime · robot-microduck · xr-runtime · xr-interactions · evaluation · agent-orchestrator · object-authoring · mr-and-real-object · perception-realto-sim · dataset-recording · rl-training · autonomous-evaluation · connectors · platform-devex · api-contracts. All are `PROPOSED`.

Renamed from the original deliverables list, with reason (DEC-017): `specs/windows-devex` → `specs/platform-devex`; `WINDOWS_COMPATIBILITY_MATRIX.md` → `PLATFORM_COMPATIBILITY_MATRIX.md` (Windows rows and a Windows verification plan are kept inside).

## 7. The first engineering spike, exactly (M-01) — not started

Runs on this PC. Disposable code under `spikes/m01_microduck_cpu/`. Expected to need under 1 GiB of disk; free space is checked first.

1. Create a Python 3.12 environment with `uv` containing only `mujoco==3.10.0`, `onnxruntime==1.24.4`, `numpy==2.4.1` (the versions the robot's authors lock) and a test runner.
2. Fetch, at pinned revisions, into a git-ignored directory: the Microduck model directory from `pollen-robotics/microduck_rl` and the policy files from `pollen-robotics/microduck-policies`. Record SHA-256 digests. Read every licence file directly.
3. Load each model variant; print joints, actuators, sensors, mass, timestep; compare with the values read from upstream (14 joints, 0.737 kg, 0.005 s).
4. Run the upstream inference script unmodified as the reference.
5. Write a minimal independent adapter and compare its actions with the reference step by step.
6. Run with and without the upstream actuator model; record the difference.
7. Measure real-time factor headless; run twice and compare final-state digests.
8. Apply one scripted push to the trunk as a smoke test.
9. Write the evidence file, the provenance register, and draft robot and policy manifests. Decide go / change plan.

Pass criteria A-1 … A-7 are in `docs/planning/MILESTONES.md` §4. M-02 (headset link) can run in parallel once a Quest 3 is connected.

## 8. Decisions I need from you

| # | Question | If you say nothing, the plan assumes |
|---|---|---|
| 1 | Is the Windows RTX 4070 machine still a later target (DEC-018)? | Yes |
| 2 | Do you approve ADR-0001 … 0012, in particular WebXR (0002) and the push model (0005)? | Not approved; no implementation starts |
| 3 | May I start M-01 on this PC (network download of upstream assets, about 1 GiB of disk)? | No |
| 4 | Is a Quest 3 available for M-02? | Yes, soon |
| 5 | May an optional remote language model be used later (M-08)? | No — offline author only |
| 6 | Is the non-commercial mesh licence acceptable for the hackathon, and how should the commercial case be handled later? | Acceptable for now; revisit before any commercial step |
| 7 | Product name — "Jostle" is my recommendation (`docs/product/PRD.md` §9) | Keep the neutral working name |
| 8 | Should this folder become a git repository now, so evidence can cite revisions? | Not initialised |

## 9. Using the skills in Claude Code

Open this folder in Claude Code; `CLAUDE.md` and `.claude/skills/` load automatically. Useful entry points: `/sdd-drive` (what to do next), `/sdd-plan` then `/sdd-implement` for an approved milestone slice, `/sdd-verify` and `/sdd-review` before a gate, `/sdd-change` to alter an approved requirement, and the `/project-*` skills for domain checklists. Before any change: `python3 scripts/validate_foundation.py` and `python3 scripts/validate_contracts.py`.
