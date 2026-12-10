# Evidence: headset track without a headset (M-02 emulator step, M-04 and M-05 host/client parts)

```
Commands:    uv run pytest -q                                   (67 passed; 11 in tests/unit/test_embodied_push.py, 7 in test_lan.py)
             npm test  (client/)                                (5 passed: frame adapter, node --test)
             npm run build (client/)                            (tsc --noEmit + vite build, clean)
             headless Chrome + IWER 2.8.0 emulator, driven over CDP (scratchpad cdp.py):
               /?ws=live&xr=emulate&autoenter=1&script=push&speed=0.15&depth=0.06&gfx=low
             uv run irsp serve --lan --port 8899 + scratchpad lan_e2e.py (HTTPS, pairing, WSS from the LAN address)
             replay of 3 pre-existing evaluation runs (bitwise_match) after the runtime change
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12; mujoco 3.10.0; Node 24.11; three 0.170.0;
             iwer 2.8.0 (MIT, dev dependency only); cryptography 50.0.2; Google Chrome headless (SwiftShader WebGL)
Date:        2026-11-27
Labels:      TESTED_ON_LINUX for the host and the desktop page. Headset input from the IWER emulator is MOCK
             (source_device = desktop_emulator). NOTHING here is TESTED_ON_QUEST: no headset was available.
             Contact forces are ESTIMATED (bench-push@1.0.0), never measurements of a hand.
```

## Why this was possible without the headset

The owner cannot enable developer mode on the Quest (2026-11-27: the owner is not the device's owner). Developer mode
was only needed for the USB route (`adb reverse` + `http://localhost`). WebXR itself runs in the ordinary Quest Browser.
It needs a secure page, which the host now provides on the local network (`serve --lan`: HTTPS with a self-signed
certificate plus a pairing code; ADR-0004 point 3). So the on-device tests need **no developer mode and no cable**:
only the headset, the same Wi-Fi, and someone allowed to use its browser. `tests/device/QUEST_SESSION_SHEET.md` is the protocol.

## What exists

| Piece | Where | Status |
|---|---|---|
| LAN mode: HTTPS, self-signed cert (SAN = LAN IPs), 6-digit pairing code, cookie, brute-force lockout, WebSocket origin check | `host/irsp/server/lan.py`, `irsp serve --lan`, `GET /api/lan` | IMPLEMENTED, TESTED_ON_LINUX |
| Frame adapter X ↔ W (the only conversion), recenter, W→X matrix | `client/src/frames.ts`, `frames.test.ts` | IMPLEMENTED, 5 unit tests |
| Contact mapping `bench-push@1.0.0` (4 proxies: index fingertips r 12 mm, controller tips r 20 mm; 0.05 kg; k 200 N/m; c 6 N·s/m; ceiling 5 N; 1 m/s; teleport 0.25 m; hold 0.15 s; stale 0.25 s) | `host/irsp/interaction/bench_push.contact-mapping.json` | schema-valid; CALIBRATED_IN_SIM (tests below) |
| Proxies inside MuJoCo (slide-jointed, gravity-compensated) + push-target boxes sized from the visual meshes | `host/irsp/interaction/proxies.py` | IMPLEMENTED |
| Guard rails: rate limit, teleport, tracking-loss hold, stale input, saturation flag, estop; each journalled as an interaction event | `TargetLatch` in `proxies.py` | IMPLEMENTED |
| XR input samples (25 hand joints, grip/aim, buttons) checked on every sample; full JSON-Schema check on the first 5 and every 30th | `host/irsp/interaction/xr_input.py` | IMPLEMENTED |
| Live bench: XR input, time sync, ack sequence for latency, calibration journal, push records, socket loss = estop | `host/irsp/server/sandbox.py` | IMPLEMENTED |
| Push capture: a recorded push becomes a `force_profile` scenario; the runtime now executes `force_profile` | `capture_spec`, `POST /api/sandbox/{s}/pushes/{p}/capture`, `sim/runtime.py`, `scenario.py` | IMPLEMENTED |
| Headset client: immersive-vr, bench at table height facing the user, recenter, hands (procedural spheres) and controllers, proxies + tether + "≈ N est." tags, in-VR status panel with the data-mode chip, bench pads STOP / RESUME / RECENTER, controller buttons, thumbstick walking, latency stats | `client/src/xr.ts`, `viewer.ts` | IMPLEMENTED, exercised in the emulator only |
| Snapshot interpolation (never extrapolates), 50 Hz state in VR, disconnected badge within 1 s | `viewer.ts` `pushLive/renderLive`, `sandbox.ts` watchdog | IMPLEMENTED |
| Desktop emulator `?xr=emulate` (keys J/L I/K U/O, B stop, R recenter; `&script=push` scripted press) | `client/src/emulator.ts` | dev tool; separate chunk |

## Observed

### Model identity (E-4) and the solver setting it needed

Adding four slide-jointed proxy bodies made the robot's trajectory drift from the unmodified model. The first
difference was 8.5e-14 in `qfrc_constraint` at control step 2, and it reached 6.7 cm after 10 s. The cause is MuJoCo's
dense constraint path: extra idle degrees of freedom change the floating-point summation order. With
`opt.jacobian = sparse` the robot is **bit-identical** to the unmodified model:

- 1000 control steps (20 s), for walking at 0.2 m/s and for turning at 0.5 rad/s;
- with the six push-target boxes added as well;
- body masses unchanged (every body has an explicit `<inertial>`).

The live bench therefore simulates with the sparse Jacobian. The evaluation kernel keeps MuJoCo's default; nothing
compares a live-bench session to an evaluation run bit for bit.

### Push targets

The upstream collision hulls are much smaller than the visible shell (trunk hull about 2 × 4 × 7 cm inside an
8 × 6 × 9 cm shell). Without push targets, a fingertip would sink about 2 cm into the visible robot before touching
anything. Six boxes (trunk, head, both upper and lower legs) at 95 % of the visual-mesh bounds collide only with
proxies (`contype 0 / conaffinity 8`), never with the floor or the robot.

### Calibration in simulation (`tests/unit/test_embodied_push.py`)

| Test | Result |
|---|---|
| E-1 sustained ceiling: target driven 10 cm into the robot's side at 0.3 m/s | rolling 0.1 s mean ≤ 5.25 N (ceiling 5 N + 5 %); coupling saturated; force on robot always points away from the proxy |
| E-2 impact bound: jab at 1 m/s | per-step peak ≤ 5 N + m·v·2/Δt = 10 N bound (observed 6.1 N in exploration) |
| Proxy never materialises inside the robot | target inside the trunk → proxy stays parked, `blocked`, zero force |
| E-3 guard rails | rate_limited, disengaged_teleport, disengaged_tracking_lost, disengaged_stale_input each fire on their synthetic trigger with no target spike |
| E-5 replay | a session with an emulated controller press re-executes from its journal bit for bit |
| E-6 labels | snapshot carries `force_label: ESTIMATED` and `contact_mapping: bench-push@1.0.0`; push records too; the input label says MOCK for the emulator |
| E-7 estop | every proxy disengaged immediately on receipt; run paused; `estop` event journalled |
| E-9 push capture | the captured `force_profile`, replayed on another seed, applies the recorded force history sample for sample (trace vs samples, 1e-5 N) and the journal impulse equals the sum of samples |

Exploration (scratchpad `push_exp.py`, standing robot, controller tip from its right):

- a slow 0.3 m/s press ending 6 cm inside held about 4.2 N for 0.4 s (1.7 N·s) and knocked the robot down;
- a press at head height peaked at 2.6 N; the head yields on its neck joints and the robot stayed up.

### Emulator sessions (IWER Quest 3 profile, headless Chrome, SwiftShader)

- **Session:** `immersive-vr` with `local-floor` starts. The bench appears 0.8 m below the eyes and 0.55 m in front, with the robot facing the viewer. Pads, panel and controllers are drawn (screenshot `emu_push4_mid.png`, scratchpad).
- **Scripted controller press, session `01a21f0e`:**
  - 153 XR samples, 0 rejected, 10 full schema checks, 0 failures;
  - 2 pushes recorded: 6.2 N peak over 0.32 s, and 5.3 N peak over 0.48 s, both `stayed_up`;
  - events: 26 `disengaged_stale_input`, 2 `disengaged_teleport`, 2 `rate_limited`, 1 `estop` (socket closed);
  - re-executed from its journal: **identical** (1240 steps).
- **Earlier press, session `01a21f0c`:** 4.96 N peak over 0.84 s, knocked down, got up. Captured as a test and run on 16 seeds.
- **Capture flow in the page:**
  1. In the Live bench, **Capture as test** switched to Test with the review card filled in: 24 samples × 0.020 s, peak 5.3 N estimated, contact model bench-push@1.0.0, a random start heading per seed, author `captured_interaction`.
  2. Run on 16 seeds: **knocked down 14/16** (95 % CI 64–97 %), upright at the end 16/16.
- **Finding: open-loop replay is harsher than the live push.** The same push left the robot standing live but knocked it over in 14 of 16 open-loop replays.
  - **Why:** a live contact eases off as the robot gives way, while the replay keeps applying the recorded force wherever the robot is. Contacts on the legs are also re-applied to the trunk at the same point.
  - **Status:** this is the ADR-0005 caveat ("the same force history, not the same person pushing again"), now measured once. It is stated in the scenario's intent text.
- **Frame rate:** 1.4–8 frames per second in headless software rendering (shadows off with `&gfx=low`).
  - At those rates many samples arrive more than 0.25 s apart, and the stale-input guard disengages the proxy, as designed.
  - The input→ack latency measured there (median 242 ms, p95 390 ms) is dominated by the slow headless main thread. **It says nothing about the Quest.**

### LAN mode from the LAN address (10.106.93.4, standing in for the Quest)

| Check | Result |
|---|---|
| certificate served | yes (self-signed, SAN with LAN IPs) |
| `GET /` without pairing | 403 |
| `GET /pair/000000` | 403 |
| `GET /pair/<code>` | 303 → `/?ws=live`, cookie `irsp_pair` set (HttpOnly, Secure, SameSite=Strict) |
| `GET /api/lan` from the LAN | `{"lan": true}`, no code |
| WSS `/ws/sandbox`, paired, same origin | welcome (bench-push@1.0.0), then `LIVE_SIMULATION` state |
| WSS, paired, foreign Origin | refused, HTTP 403 |

### Regression

- **Runtime change:** `xfrc_applied[trunk, 3:]` is now set (torque from `force_profile`) and zeroed every step. Three evaluation runs recorded before the change still replay `bitwise_match`.
- **Tests:** full suite 67 passed; client frame tests 5 passed.

## Not done, not claimed

- **On the device (Quest 3):** B-1…B-7, D-2/D-3 and E-8 are `NOT RUN`. Real hand-joint rate, latency over Wi-Fi, comfort frame rate, whether Quest Browser keeps WebXR on a page whose self-signed certificate the user accepted (ADR-0002 lists it as documented; `UNVERIFIED` here), and corporate Wi-Fi client isolation are all unknown until then.
- **Gesture estop:** the two-open-palms gesture is not implemented. STOP is a pad on the bench, controller B, or Esc on the desktop.
- **Wire format:** the live-bench socket still uses its own flat messages, not the PROPOSED `wire-message.schema.json` envelope. The XR sample payload itself conforms to `xr-input-sample.schema.json`. Drift recorded for `/sdd-reconcile`.
- **Fast hand strikes:** with hands at about 30 Hz (ADR-0002), fast strikes will mostly be rate-limited. Controllers are the instrument for fast pushes.
- **npm audit:** 18 advisories (3 low, 14 moderate, 1 high) in the existing dev toolchain, all needing semver-major updates (vite and related). Untouched; the shipped runtime bundle is `three` only.
