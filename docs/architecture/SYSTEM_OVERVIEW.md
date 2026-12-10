# System overview

**Status:** PROPOSED architecture (2026-11-11). Not owner-approved. **No component described here exists yet.**
Decisions and their alternatives are in `docs/architecture/adr/`. Frames, units and time bases are in `CONVENTIONS.md`.

## 1. The shape of the system

One host process owns the physics and the evidence. Clients show its state and send tracked poses. Authors turn language into data that the host validates. Training, when it exists, is a separate process.

```
                         ┌───────────────────────────── HOST (Python 3.12, CPU) ─────────────────────────────┐
                         │                                                                                   │
  text / voice ──▶ ┌──────────────┐  ScenarioSpec   ┌──────────────────┐  model + schedule                   │
                   │   Authors    │ ───(proposal)──▶│ Scenario compiler │ ───────────────┐                    │
                   │ template │   │                 │ schema · bounds · │                │                    │
                   │ local LLM│   │ ◀──rejection────│ semantics · digest│                ▼                    │
                   │ remote LLM   │                 └──────────────────┘     ┌───────────────────────┐       │
                   └──────────────┘                          ▲               │   Simulation runtime   │       │
                    (no tools, no                            │ accept/reject │  fixed-step MuJoCo     │       │
                     file or sim access)                     │ by the user   │  step-latched inputs   │       │
                                                             │               │                        │       │
  ┌────────── CLIENTS ──────────┐      WebSocket             │               │  ┌──────────────────┐  │       │
  │ Quest Browser (WebXR)       │  JSON, schema-validated    │               │  │ Robot adapter    │  │       │
  │ Desktop browser (viewer)    │ ◀── scene, state ──────────┼───────────────│  │ obs → ONNX → act │  │       │
  │ Test harness (headless)     │ ── xr_input, control ─────▶│  Session      │  └──────────────────┘  │       │
  │                             │                            │  server       │  ┌──────────────────┐  │       │
  │  frame adapter X↔W          │                            │  validate ·   │─▶│ Proxies + contact │  │       │
  │  interpolation + overlays   │                            │  latch · sync │  │ mapping (bounded) │  │       │
  └─────────────────────────────┘                            └───────────────┘  └──────────────────┘  │       │
                                                                             │  ┌──────────────────┐  │       │
                                                                             │  │ Perturbations    │  │       │
                                                                             │  │ (scripted)       │  │       │
                                                                             │  └──────────────────┘  │       │
                                                                             └───────────┬───────────┘       │
                                                                                         │ every step        │
                                                                             ┌───────────▼───────────┐       │
                                                                             │ Evaluation             │       │
                                                                             │ detectors · journal ·  │──▶ runs/<run_id>/
                                                                             │ replay check · reports │       │
                                                                             └───────────────────────┘       │
                         └───────────────────────────────────────────────────────────────────────────────────┘

                         ┌──────────── TRAINING PLANE (future, separate process, GPU) ───────────┐
                         │ scenario digests + parent policy ──▶ PPO ──▶ new policy + TrainingJob │
                         └────────────────────────────────────────────────────────────────────────┘
```

## 2. Authority: who is allowed to decide what

| Question | Decided by | Never decided by |
|---|---|---|
| Where is the robot, did it fall | Simulation runtime (MuJoCo) and the fall detector | Client, author, animation |
| What force reached the robot | Contact solver, read back by the host | Client, a formula in the UI |
| What a scenario may contain | Schema + robot bounds, in the compiler | The author |
| Whether a scenario runs | The user (interactive) or a budgeted batch runner | The author |
| What the robot does | The policy file named in the run manifest | Scripted motion |
| Whether a policy was trained here | Existence of a `TrainingJob` record | A label in the UI |
| Whether a result is evidence | Replay check + evidence rules | A screenshot or video |

## 3. Data flow of an embodied push (the central path)

1. The headset samples head, hand joints and controllers each display frame. The **client frame adapter** converts them to world frame `W` and sends an `xr_input` message.
2. The **session server** validates the message, stamps host time, estimates input age from the clock mapping, and hands the newest valid sample to the runtime.
3. At the next **step boundary** the runtime latches the sample: proxy targets are updated (after rate-limit and teleport checks) and the latch is written to the journal with its `sim_step`.
4. Each physics step: the coupling pulls each proxy toward its target with a clamped force; MuJoCo resolves contacts between proxies, objects and the robot; the robot adapter builds observations, the policy produces actions, actuators apply them.
5. The **evaluation** component reads solver contact forces on the robot, updates interaction events (begin, sustain, saturated, end), updates detector state (stable, disturbed, fallen), and appends to the journal.
6. The server publishes a `state_snapshot` (robot bodies, objects, proxies, robot status, newest latched input sequence number). The client interpolates and draws: robot, the real hand at its tracked pose, the proxy at its simulated pose, the tether between them, and the estimated force.
7. At the end, the run directory holds everything needed to re-execute the run and check that the outcome reproduces.

## 4. Components and their specifications

| Component | Responsibility | Spec module | First milestone |
|---|---|---|---|
| Contracts | Schemas, validation, versioning | `specs/api-contracts` | M-00 (schemas), M-03 (code) |
| Robot adapter (Microduck) | Asset manifest, observation/action, actuator model, reset | `specs/robot-microduck` | M-01 |
| Simulation runtime | Fixed-step loop, latching, perturbations, pacing | `specs/physics-runtime` | M-03 |
| Evaluation | Detectors, journal, replay, suites, reports | `specs/evaluation` | M-03 |
| Session server | Serving, sockets, time sync, pairing, liveness | `specs/xr-runtime`, `specs/api-contracts` | M-02 / M-04 |
| Client | Rendering, frame conversion, interpolation, overlays, comfort | `specs/xr-runtime` | M-04 |
| Interaction | Proxies, contact mapping, guard rails, stop, push capture | `specs/xr-interactions` | M-05 |
| Scenario compiler | Validation layers, digest, compile to model and schedule | `specs/scenario-engine` | M-06 |
| Authors and speech | Template, model-backed authors, transcription | `specs/agent-orchestrator` | M-06 / M-08 |
| Objects | Primitive objects, grasp, throw | `specs/object-authoring` | M-09 |
| Dataset capture | Consent, streams, export | `specs/dataset-recording` | M-13 |
| Mixed reality and real objects | Passthrough, anchoring, object association | `specs/mr-and-real-object` | M-14 / M-16 |
| Perception | Photo to terrain, uncertainty | `specs/perception-realto-sim` | M-15 |
| Automated evaluation | Search, challenge, context audit | `specs/autonomous-evaluation` | M-12 |
| Training plane | PPO, lineage, promotion | `specs/rl-training` | M-17 / M-18 |
| Controls and connectors | Declarative bindings, drivers, permissions | `specs/connectors` | M-19 / M-20 |
| Developer experience | OS-neutral commands, pinning, CI, Windows verification | `specs/platform-devex` | M-01 / M-10 |

## 5. Process and deployment view

- **Development and demonstration:** one host process on the development PC; the headset connected by USB (`adb reverse`) or on the same Wi-Fi; an optional desktop browser as operator console and observer. No other machine and no internet connection are required.
- **Batch evaluation:** the same host code without the server, as fast as the CPU allows.
- **Ports and exposure:** loopback only by default; LAN listening is opt-in with a pairing token (ADR-0004).

## 6. Performance model (expectations to be measured, not facts)

| Quantity | Expectation | Measured in |
|---|---|---|
| Physics + policy for one Microduck on this CPU | Well above real time (upstream: 5 ms step, 50 Hz control) | M-01 |
| Snapshot publish rate | 60 Hz | M-04 |
| Input rate | Display rate (72–90 Hz) with hand joints updating near 30 Hz | M-02 |
| Round-trip latency over USB | Unknown; sets the budget | M-02 |
| Headset frame rate with the robot rendered | At or near the display rate; budget set after measurement | M-04 |

Every budget in the specs that depends on these is written `TBD - needs measurement` until the named milestone supplies it.

## 7. What is deliberately absent

- No physics in the client. No prediction of the robot.
- No executable content from any language model.
- No required GPU, cloud service or account.
- No database; evidence is files.
- No shell scripts; commands are the same on Linux and Windows.
