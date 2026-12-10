# Evidence: M-08 live edits, M-09 scripted objects and two-hand confirm, M-14 persistent anchors, M-16 real-object twin, two-palm STOP

```
Commands:    uv run pytest -q tests/unit/test_env_control.py     (2 passed)
             uv run pytest -q tests/unit/test_objects.py         (7 passed; includes the twin test)
             uv run pytest -q tests/unit/test_scenario.py tests/unit/test_embodied_push.py   (29 passed together)
             uv run pytest -q                                    (120 passed, whole suite, 2026-12-01)
             npm test (client/)                                  (6 passed; frame adapter)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12; mujoco 3.10.0
Date:        2026-12-01
Labels:      TESTED_ON_LINUX for host logic (unit tests through the live-bench message path). Client-only parts
             (TALK and ACCEPT pads, pinch-both-hands, persistent anchor save/restore, palm gesture, the VR board) are
             IMPLEMENTED in `client/src/xr.ts` and have NO automated test and NO device run. Every headset check is NOT RUN.
             The instrument and the emulator are MOCK. Forces ESTIMATED.
```

Earlier evidence still applies and is not repeated: M-09 objects on the live bench (`CHG-20261128-m09-objects`), M-14 passthrough first slice (`CHG-20261128-m14-mr`), M-13 capture (`CHG-20261128-m13-capture`).

## What exists

| Piece | Where | Test |
|---|---|---|
| **M-08 live environment edits** by text or voice: gravity, friction, slope, reset. Rejected when out of bounds (jupiter gravity, a 0.5 rad slope), proposed, applied only after accept, at the next step boundary, journalled `env_changed` with the gravity vector, replayed | `host/irsp/interaction/env_control.py`, `host/irsp/server/sandbox.py` | `tests/unit/test_env_control.py` (parse, bounds, nothing changes before accept, replay `identical`) |
| **VR TALK** (push-to-talk through Deepgram, poke to start, poke again to send) and **ACCEPT** pads; shown only in live mode | `client/src/xr.ts` | none automated; device NOT RUN |
| **M-09 scripted objects in Test runs** (`environment.objects`): placed at start, drop, contact begin and end journalled, bounds enforced (a 3 kg object is rejected), in-hand placement refused in runs ("in-hand objects need the live bench") | `host/irsp/sim/runtime.py` | `test_scripted_objects_drop_journal_and_bounds`, `test_unsupported_features_are_refused_honestly` in `tests/unit/test_scenario.py` |
| **Two-hand confirm** (REQ-OBJ-008): pinch with both hands for 0.6 s; required for a real-object twin (host refuses `object_accept` and accepts `proposal_accept` with `via: two_hand_confirm`); other proposals may use ACCEPT or the same gesture | `host/irsp/interaction/object_control.py` line 91, `client/src/xr.ts` | host side in `test_real_object_twin_needs_two_hand_confirm_and_stays_disclosed`; the gesture itself not tested |
| **M-14 persistent anchors** (REQ-MRO-003): **SAVE SPOT** pad saves an anchor under a visible name, kept in this browser (`irsp.mr.anchors`) and restored at the next passthrough session; **Forget** list on the desktop; messages when the browser cannot restore or the spot is missing | `client/src/xr.ts`, `client/src/main.ts` | none automated for save/restore (browser feature `anchors`, `UNVERIFIED` on device); the host side of the anchor (kind and height journalled with calibration) is tested in `test_calibration_records_the_bench_anchor` |
| **M-16 first deliverable, real-object twin** (REQ-MRO-007/008): "my real ball is in my right hand" becomes a hand-relative object (`hand_relative_fixed_offset`, kind `real_object_twin`), two-hand confirm, panel notice that the real object is not tracked and not measured, a pinch cycle does not release it, and it is removed (journalled "hand tracking lost: real-object twin removed", no invented drop) when hand tracking is lost; replays bit for bit | `host/irsp/interaction/object_control.py` (`twins`, `auto`), `host/irsp/authors/objects.py` | `test_real_object_twin_needs_two_hand_confirm_and_stays_disclosed` |
| **XRI-009 two open palms facing forward for 0.3 s = STOP** (`estop` reason `two_palm_gesture`); re-arms after the hands drop | `client/src/xr.ts` (`palmForward`, `palmStop`) | none automated; device NOT RUN |

## Requirements

| Requirement | Status |
|---|---|
| REQ-XRI-009 emergency stop | PARTIAL to IMPLEMENTED: pad, controller B, Esc (earlier) plus the two-palm gesture (client code only). Device NOT RUN; false-trigger rate unknown |
| REQ-MRO-003 anchor persistence | IMPLEMENTED (client); not unit-tested; device NOT RUN. Depends on the browser's anchors feature, `UNVERIFIED` |
| REQ-MRO-007 hand-relative twin | IMPLEMENTED; TESTED_ON_LINUX; device NOT RUN |
| REQ-MRO-008 two-hand confirm of a real-object association | IMPLEMENTED (host enforcement tested; the gesture is client code); device NOT RUN |
| REQ-MRO-009, REQ-MRO-010 | NOT RUN (not part of this change) |
| REQ-OBJ-008 two-hand confirm | IMPLEMENTED for twins and as an alternative to ACCEPT; pinch and grip as before; device NOT RUN |
| M-08 mid-run edits by language (gravity, friction, slope) | IMPLEMENTED; TESTED_ON_LINUX. Note: these are environment edits at a step boundary, not the appended-perturbation `ScenarioSpec` amendment of REQ-AGT-010, whose status is left unchanged |

## Not done, not claimed

- **Nothing here has run on the Quest** (sheet section 6): TALK and ACCEPT, two-hand confirm, SAVE SPOT and restore, the twin, the two-palm STOP, and comfort.
- **The twin is an approximation, disclosed as such.** The real object is not tracked; no object-tracking claim is made. The M-16 research questions (headset camera, accuracy, native client) were not investigated.
- **Palm gesture thresholds** (palm normal within about 53 degrees of forward, 0.3 s) are untuned; a false trigger would stop the session, a missed one would not. Only the other stop paths are verified (with the earlier evidence).
- **Anchors live in the browser** that saved them; a different browser or cleared data loses them, and a restored anchor's accuracy is unmeasured.
- Speech goes to Deepgram (DEC-020); with no key, TALK reports it cannot transcribe.

## Open findings

1. **No palm proxy** (REQ-XRI-002): hands push through fingertip and controller-tip proxies only.
2. **Replay `within_tolerance` across platforms is weaker than REQ-EVL-005** (pre-existing; belongs to M-10).
3. The client-only gestures (palm STOP, pinch both hands, SAVE SPOT) have no automated test; `npm test` covers only the frame adapter (6 tests).
