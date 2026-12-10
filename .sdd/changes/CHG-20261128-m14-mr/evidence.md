# Evidence: M-14 mixed reality, first slice (passthrough bench on a real surface)

```
Commands:    npm test (client/)                      (6 passed: placeAt added)
             uv run pytest -q tests/unit/test_embodied_push.py -k anchor   (anchor journalled; bad anchors not recorded)
             headless Chrome + IWER emulator over CDP: Enter MR → acknowledge → place → acknowledge → live
Date:        2026-11-28
Labels:      emulator MOCK; the Quest Browser reported immersive-ar support on the real headset (2026-11-28) but the MR mode
             itself has NOT been run on the Quest. TESTED_ON_LINUX for the host and the frame math.
```

| Requirement | What was built | Status |
|---|---|---|
| REQ-MRO-001 explicit start, indicator, return | **Enter MR (passthrough)** button separate from Enter VR; the panel chip reads **PASSTHROUGH · LIVE SIMULATION** throughout; the **EXIT MR** pad or the page button leaves passthrough while the host session keeps running | emulator |
| REQ-MRO-002 anchor to a real surface or floor point | A hit test along the gaze shows a blue ring on real surfaces; trigger or pinch places the bench (`frames.placeAt`: W floor at the hit height, robot facing the user). The anchor kind (`surface_hit_test`, `floor_point` below 15 cm, or `manual` fallback) and height travel with `calibration_changed` and into `session.json` (`bench_anchor`) | host test; emulator (manual fallback, since the emulator has no hit test) |
| REQ-MRO-004 room is not geometry | Nothing from the room enters the MuJoCo model. The notice "Your room is not part of the simulation: objects pass through real furniture and walls." shows on entry and stays on the panel | done |
| REQ-MRO-005 safety reminder | The reminder must be acknowledged on entry and again after each placement; until then no XR input is sent, so no proxy can touch the robot | emulator |
| REQ-MRO-006 labels | Same panel, readouts and estimate labels as in VR, on an opaque white panel | contrast on device NOT RUN |
| Look | Transparent canvas (`alpha: true`); the virtual room is hidden; the bench becomes a faint plate without legs on the real surface | emulator |

## Not done, not claimed

- **On the device:** nothing has run on the Quest yet (sheet §4c), including how well placement works on a real table.
- **REQ-MRO-003:** persistent anchors are DEFERRED.
- **M-16:** real-object association (REQ-MRO-007…010) is not started.
- **One action back to VR:** returning to the *virtual* scene takes two actions (leave passthrough, then Enter VR), because a new immersive session needs a click on the page.
