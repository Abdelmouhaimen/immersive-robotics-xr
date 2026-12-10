# Evidence: M-19 spatial control panels and M-20 device path (one simulated device)

```
Commands:    uv run pytest -q tests/unit/test_connectors.py      (5 passed)
             uv run pytest -q tests/unit/test_multi_robot.py     (11 passed; includes panel ranges per robot)
             uv run pytest -q                                    (120 passed, whole suite, 2026-12-01)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12; mujoco 3.10.0
Date:        2026-12-01
Labels:      TESTED_ON_LINUX (host logic through the live-bench message path). NOT RUN on the Quest. NOT RUN on Windows.
             The only device is MOCK (a simulated instrument inside the host process). Forces unchanged (ESTIMATED).
```

## What exists

| Piece | Where |
|---|---|
| Panel proposal from text, schema + driver-declaration check, dry run, permission prompt, arming, input, disarm, expiry, watchdog, audit | `host/irsp/interaction/connectors.py` |
| Driver declarations per robot (action ranges come from each robot's own limits) | `connectors.drivers_for` |
| One device: `virtual-instrument@1.0.0` (kind `external_device`, risk class low, 8 Hz rate limit, receipt timeout 0.5 s, safe action `all_notes_off`, MOCK) | `connectors.py` (`VirtualInstrument`) |
| Desktop **Control panels** step; **Allow** dialog shows the host-written prompt | `client/src/sandbox.ts`, `client/index.html` |
| VR control board to the user's right of the bench: sliders follow a fingertip or controller tip, buttons are poked, **DISARM**; two-hand allow | `client/src/xr.ts` |
| Notes of the instrument played by the user's browser with WebAudio | client |
| Audit log, schema `connector-audit@1.1.0`, one line per state change and action, with the binding digest | `runs/connectors/audit.jsonl` |

## Requirements

| Requirement | What the code does | Status |
|---|---|---|
| REQ-CNX-001 bindings are data, code never executed | A document with a `code` field fails the schema check and cannot be dry-run | IMPLEMENTED; TESTED_ON_LINUX (`test_refusals`) |
| REQ-CNX-002 authors choose declared actions only | An undeclared `action_id` ("launch_missiles") is refused; an unknown driver id is refused | IMPLEMENTED; TESTED_ON_LINUX |
| REQ-CNX-003 panels for a selected simulated robot or object | Text such as "a slider for walking speed and a button to push it from the left" becomes `spatial_slider` and `spatial_button` controls bound to command, push, gravity and friction actions; ranges are the robot's own | IMPLEMENTED; TESTED_ON_LINUX (desktop and host); VR board device NOT RUN |
| REQ-CNX-005 state machine, human arming, prompt | proposed -> dry_run_passed -> armed -> disarmed. Arming is refused without a dry run, without `confirm` of `button` or `two_hand`, and with a wrong prompt digest. The prompt text is built by host code from validated fields. `permission.granted_by: human` is recorded. Permission expires after 30 minutes (`PERMISSION_TTL_S`); an expired panel is disarmed and its permission removed | IMPLEMENTED; TESTED_ON_LINUX with `confirm: "button"`. `two_hand` is accepted by the host but only the client sends it; no test sends it |
| REQ-CNX-006 rate, range and watchdog | An output range outside the action's range is rejected (1.0-40.0 against 1.0-15.0 is refused, not clamped); rate limit (the instrument: 8 Hz); a watchdog returns walk and turn to rest after 5 s without input in the test | IMPLEMENTED; TESTED_ON_LINUX |
| REQ-CNX-007 global stop disarms all | An `estop` disarms every panel, sets walk to 0 and, for the instrument, sends all-notes-off | IMPLEMENTED; TESTED_ON_LINUX; STOP from the headset NOT RUN |
| REQ-CNX-008 dry run before arming | `panel_dry_run` returns the outputs the controls would give (for example `[-0.4, 0.4]`); arming without one is refused | IMPLEMENTED; TESTED_ON_LINUX |
| REQ-CNX-009 receipts, before/after verification | Each instrument action records a receipt and a before/after observation in `verification[]`; "sent and confirmed" and "sent, not confirmed" are separate messages; a failed check disarms | IMPLEMENTED against the MOCK instrument; TESTED_ON_LINUX. No real device |
| REQ-CNX-010 append-only audit | Lines carry `connector-audit@1.1.0` and `binding_digest`; the test checks the first six events in order (proposed, dry_run, permission_refused, permission_granted, armed, action) | IMPLEMENTED; TESTED_ON_LINUX. Append-only is by construction (file opened for append), not tamper-evident |
| REQ-CNX-011 first device low-risk; physical robot parked | The instrument is class low, reviewer "Claude Code draft; owner review pending". `midi-out` (and other real-device drivers: serial, Bluetooth) are refused with "needs the owner's approval (DEC-025)"; `physical_robot` is always refused | IMPLEMENTED for the refusals and the low-risk MOCK; TESTED_ON_LINUX. Real device NOT RUN; owner review of the driver PENDING |
| REQ-CNX-004 gesture bindings | `pinch` built (added later on 2026-12-01): trigger on the rising edge, continuous from thumb–index closure (9 cm = 0, 1 cm = 1) through the declared mapping, only while the side is `tracked`; `swipe`, `palm_pose`, `head_pose` and `voice_phrase` refused as not built. AC-CNX-004A/B: `test_pinch_binding_sets_object_mass_and_stops_when_hand_lost`, `test_unbuilt_gestures_are_refused` | TESTED_ON_LINUX (synthetic hand stream, MOCK); device NOT RUN |

## Observed (`tests/unit/test_connectors.py`)

- **Lifecycle:** input before arming is refused; arming without a dry run is refused; arming without the confirmed prompt is refused; after arming, a slider value 0.75 sets the command to 0.2 m/s and a button starts a 10-step push pulse; STOP gives `disarmed` and command 0. The session then replays bit for bit (20 further steps, `identical`).
- **Refusals:** out-of-range output, undeclared action, `external_device` with no driver, `midi-out`, `physical_robot` and a smuggled `code` field are each refused with the reason; a refused document cannot be dry-run.
- **Watchdog:** walk speed 0.4 m/s returns to 0 after the timeout.
- **Instrument:** a note is "sent and confirmed" with two passing observations; a device patched to acknowledge without sounding gives "sent, not confirmed", the panel disarms and the safe-state line records `confirmed: false` (the faulty device also ignored all-notes-off); after re-arming, STOP leaves the instrument silent and the safe-state line records `confirmed: true`.
- **Expiry:** after the time-to-live the panel is refused and disarmed.

## Not done, not claimed

- **No real device.** Real-device drivers (midi-out, serial, Bluetooth) are not installed. Using one needs the owner's explicit approval (DEC-025). Physical robot actuation is refused always.
- **The virtual instrument is MOCK.** It lives in the host process and the browser plays its notes; the receipts show that the host's discipline works, not that any physical device obeyed.
- **The VR board and two-hand allow have not run on the Quest** (sheet section 6). Slider tracking, poke reach and readability are unknown.
- **Only the `pinch` gesture is built** (REQ-CNX-004). Swipe, palm pose, voice phrase and head pose bindings are refused at validation, not accepted and left unfired. Pinch closure on the device is `UNVERIFIED`.
- **Object edits from a panel (or by language) used to make a resting object vanish**: the respawn touched the floor and the overlap check refused it. Fixed 2026-12-01 in `object_control.py` (respawn lifted 3 mm, then 1 cm, then 3 cm, first free); regression test `test_edit_of_a_resting_object_respawns_it_clear_of_the_floor`.
- **The audit log is local and not signed.**

## Open findings

1. **Driver review by the owner is pending.** `virtual-instrument@1.0.0` carries reviewer "Claude Code draft; owner review pending".
2. `generated-connector.schema.json` still lacks `permission.expires_at` and a two-hand input kind (spec open questions 3 and 4); the host enforces both outside the schema.
3. **Replay `within_tolerance` across platforms is weaker than REQ-EVL-005** (pre-existing; belongs to M-10).
4. Panel outputs reach the physics through the existing validated paths, so panel sessions replay; the audit file is separate from the session journal and is not part of the session bundle.
