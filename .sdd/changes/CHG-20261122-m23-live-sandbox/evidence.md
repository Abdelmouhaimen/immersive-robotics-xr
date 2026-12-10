# Evidence — M-23 live sandbox (push the running robot from the browser)

```
Commands:    uv run irsp serve; WebSocket client test (scratchpad ws_test.py) against ws://127.0.0.1:8765/ws/sandbox
             POST /api/sandbox/{session_id}/verify      (headless re-execution of the saved session)
             uv run pytest -q tests/unit/test_parity_modules.py::test_sandbox_session_reexecutes_bit_for_bit
             headless Chrome screenshots of the live stage (desktop, swiftshader WebGL)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U (14 threads), no GPU; Python 3.12.3; mujoco 3.10.0; websockets
Date:        2026-11-22
Label(s):    TESTED_ON_LINUX (desktop browser only). Pointer force = MOCK for embodied purposes: an exact applied force
             set by the UI mapping, not a measurement. Not tested on Quest; the WebXR client does not exist yet.
```

## What exists

- **Host-authoritative real-time simulation** (`host/irsp/server/sandbox.py`). One or two Microducks with different policies start in the same pose and walk live. Physics runs on the host and the browser only draws. This is the same pipe the Quest client will use (ADR-0002/0003).
  - Nemesis instead runs MuJoCo WASM and a hand-written network in the browser.
- **Inputs**: pointer drag (a force on the trunk), quick pushes, command changes, reset and emergency stop. Every input is validated, bounded and **latched at control-step boundaries**, then journalled at full precision.
  - The drag force is capped at 15 N (the robot's bounds profile).
  - Each drag gesture can deliver at most 3 N·s, the same ceiling as scripted pushes. Release and drag again to push again.
  - A drag not refreshed for 0.3 s is dropped.
  - On a MuJoCo instability warning (e.g. BADQACC) that robot is reset and the event is journalled.
- **Replay**: a saved session re-executes headless from its journal and compares final states bit for bit.
- **Client** (`client/src/sandbox.ts`, "Live" stage tab). It provides drag on the robot, quick-push buttons, A/B robots and live status, with a data-mode badge `LIVE_SIMULATION`.

## Observed

| Check | Result |
|---|---|
| Session with velstand + velstand_665ae4eb, 7 s wall | 176 snapshots (25.1 /s, target 25), sim time 7.04 s, **0 overruns**, largest gap between snapshots 47 ms |
| 7 N × 0.2 s quick push at t = 2 s, then a 40 N drag at t = 4 s | Every drag message acknowledged with `capped: true` (applied 15 N). Robots knocked down 1× and 2×, both `stable` (upright) at the end |
| Re-execution of the saved session | `identical: true` over 352 control steps |
| Unit test (drag + quick push, 120 steps) | budget limits the drag to 10 force steps (3 N·s / (15 N × 0.02 s)); re-execution identical |

## Limits

- The 25 Hz snapshot rate and the 47 ms worst gap were measured on localhost with an idle CPU. Over Wi-Fi to a headset this is UNVERIFIED (M-02).
- The pointer-to-force mapping is a UI choice. Hand pushes in VR will need the contact model of ADR-0005, labelled ESTIMATED.
