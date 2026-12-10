# Evidence: M-13 opt-in motion capture (proof of concept, DEC-024)

```
Commands:    uv run pytest -q tests/unit/test_capture.py   (3 passed; full suite 87 passed)
             headless Chrome + IWER emulator: Record → 14.5 s → Stop; manifest validated; deleted afterwards
Date:        2026-11-28
Labels:      TESTED_ON_LINUX (host, synthetic samples) and emulator MOCK. NOT RUN on the Quest yet.
Owner:       DEC-024: head pose, hand joints, controller pose and buttons, simulation events; record and stop at will;
             keep until deleted; no licence; no video, no audio. Notice capture-notice@1.0 (docs/product/CAPTURE_CONSENT_NOTICE.md).
```

## What exists

- **Start and stop:** Record and Stop are on the desktop Live bench (**Recording** step: the four scopes, each can be unticked, plus a participant code) and on the bench in VR (red **REC** pad). While recording, a red **● RECORDING m:ss** chip with the scopes shows in the headset and on the desktop.
- **What is recorded:** the XR samples the live bench has already accepted (frame W). Each sample keeps three clocks: the headset's `t_xr_ms`, the host's `t_host_ns` and the control step at receipt.
- **Streams:**

  | Stream | Contents |
  |---|---|
  | `head_pose` | position and quaternion |
  | `hand_joints` | 25 joints per hand: positions, orientations, radii, pinch |
  | `controller_pose` | grip and aim poses, 16 buttons, 8 axes, an emulated flag |
  | `sim_events` | the journal entries of the window as JSONL, plus `robot_state` per control step: trunk pose and status |

- **Gaps:** a missing pose or joint is NaN in the data and False in the `*.mask.npz` mask, per sample and per joint. Nothing is interpolated.
- **Manifest:** `manifest.json` validates against `motion-capture-session.schema.json`. It carries the consent (scopes, pseudonymous code, notice version), the device, the calibration history (`calibration.json`), a digest per stream, measured rates, missing fractions, a synchronisation note, the retention (`local_only`, `manual`) and the retargeting notice.
- **Storage and export:** recordings live in `runs/captures/<id>/` until deleted. `GET /api/captures/{id}/export.zip` exports one; `DELETE /api/captures/{id}` removes every file.
- **Refused:** video and audio scopes, a participant code that looks like an email or name, a second start, and stop without start. A refused request creates nothing.
- **Disconnect:** a recording in progress is saved up to the disconnect and marked `ended_by: disconnect`. There is a 30-minute cap per recording.
- **Physics:** recording never touches physics. A session that was recorded still replays bit for bit (tested).

## Observed

- **Tests:**
  - granting `head_pose` + `hand_joints` produces exactly those two streams and no controller, video or audio files;
  - masks match injected gaps (3 tracking-lost samples mask the whole hand; one missing joint masks only that joint);
  - the measured head rate equals the injected 72 Hz;
  - the controller buttons and the simulation journal (including a push) are recorded.
- **Emulator:** 14.5 s produced 44 pose samples (about 3 Hz in headless rendering), 724 robot-state rows (50 Hz) and 157 journal entries, 0.1 MB in total. The manifest is valid. The recording was deleted afterwards.
- **Size on the Quest:** NOT measured. Expected to be a few MB per minute with hand tracking at 72 Hz (compressed float32).

## Not done, not claimed

- **On the device:** no recording has been made on the Quest yet.
- **Synchronisation (REQ-REC-008):** the error between pose and simulation events is stated from the time-sync figures, not measured against a reference.
- **Video and audio:** not offered (owner decision).
