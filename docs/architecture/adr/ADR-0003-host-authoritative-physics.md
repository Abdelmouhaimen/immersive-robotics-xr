# ADR-0003 — One authoritative physics state on the host; clients are views and input devices

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval.
- **Date:** 2026-11-11
- **Resolves:** ARCH-002 (authority and time), ARCH-003 (inference stack).

## Decision

1. **One MuJoCo instance on the host owns all physical state.** Robot, ground, objects and hand/controller proxies all live in that one model. Clients never simulate, predict or correct physics.
2. **CPU MuJoCo (official Python bindings) + ONNX Runtime (CPU)** run the robot. The robot-specific observation/action code sits behind a small adapter (`specs/robot-microduck/requirements.md`).
3. **Fixed-step loop.** Physics advances in fixed timesteps taken from the robot manifest; the policy runs every `control_decimation` steps. The loop is paced to wall-clock for live sessions and unpaced for batch evaluation. Same code path for both.
4. **Inputs are latched at step boundaries.** Anything that can change physics — an XR input sample, a scripted perturbation, a run-control command, a scene edit — takes effect at an integer `sim_step`, and that step is written to the journal. Between boundaries, nothing external touches the state.
5. **Clients render what the host says.** The host publishes body poses at a fixed rate. The client buffers and interpolates between received snapshots with a small, displayed render delay. It does not extrapolate the robot.
6. **The only client-side immediacy is the user's own hands**: the client draws the user's tracked hand/controller at its true tracked pose every frame, and separately draws the host-reported proxy. A visible gap between the two is information (the proxy is blocked or force-limited), not an error to hide.
7. **Overrun is measured, never hidden.** If a step misses its real-time deadline the host records it. It does not skip steps or silently change the timestep.

## Why

- Mixing a browser physics engine with MuJoCo would produce two answers to "did it fall?", and the one the user sees would not be the one in the evidence.
- Step-latched inputs make an embodied run re-executable: replaying the journal's latched inputs reproduces the run (ADR-0008). Without latching, a live session could never be checked.
- CPU MuJoCo for a single small robot is far inside the capability of the development machine; this is expected, and is measured in M-01 rather than assumed.

## Alternatives considered

| Option | Why not |
|---|---|
| Physics in the client (MuJoCo WASM) with the host only logging | Evidence would depend on the headset's browser build; no shared state for observers; WASM bindings are work-in-progress. |
| Client-side prediction of the robot to hide latency | Shows the user a state the simulator never produced. Violates the honesty rules of the demonstration contract. |
| Variable timestep tied to frame time | Destroys reproducibility. |
| GPU simulator (MuJoCo Warp / MJX) as the runtime | Needs a GPU; aimed at batched training, not one interactive robot. Remains a candidate for the training plane only (ADR-0011). |

## Consequences

- Visual latency for the robot equals network delay plus the interpolation buffer. It is measured and shown (`REQ-XRR-*`), with a budget set from M-02 and M-04 measurements (`TBD - needs measurement`).
- Haptic feedback, sound and visual effects are client cosmetics triggered by host events; they carry no physical meaning and are never logged as results.
- Multiple clients (headset participant + desktop observer) are supported naturally.

## Verification

`REQ-PHY-*` (loop, latching, overrun accounting), `REQ-EVL-*` (replay check), `REQ-XRR-*` (interpolation and latency display). Deterministic re-execution test in M-03; latency measurement in M-02 and M-04.
