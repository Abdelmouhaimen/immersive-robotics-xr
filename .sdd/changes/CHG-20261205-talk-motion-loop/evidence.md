# CHG-20261205: talk → scenario → interact → test → retrain from the headset; motion paths; sticks; quiet panel

Owner request (2026-12-05, during the Quest session): sticks; tell the robot to move ("a circle of 1 m diameter") by
TALK; the loop talk → scenario → interact → test → retrain must work from the bench; the big panel text is
disturbing (make it a debug mode); show a big microphone while TALK listens. Also: a system recenter (Meta button
hold) recenters the bench like A.

Status: **IMPLEMENTED, TESTED_ON_LINUX only. Nothing here has run on the Quest yet (NOT RUN).**

## What was built

| Piece | Where | Notes |
|---|---|---|
| Motion plans (circle, figure eight, square, turn, straight, sideways, stand still) | `host/irsp/motion.py` | Template parser, no model. Compiled to velocity-command segments. Out-of-range values are rejected with the reason (e.g. "at 0.3 m/s a 0.4 m circle needs 1.50 rad/s; the limit is 1 rad/s"), never clamped. With no stated speed, a speed that fits the turn limit is chosen and stated. Missing units are stated as an assumption. |
| Live motion on the bench | `host/irsp/interaction/motion_control.py`, `server/sandbox.py` | TALK/typed → proposal → ACCEPT. Commands are journalled as ordinary `command` entries (`source: motion`), so replay is bit for bit (test). The thumbstick, reset or STOP end a plan; finite plans end standing. The walked path is **measured** (fitted circle diameter, distance, angle) and shown next to the ideal commanded path. |
| Motion in authored scenarios | `host/irsp/authors/__init__.py` | New `motion` field in the OpenAI draft (the model gives the shape and size; our code computes the commands) and in the offline author. Becomes `robot.command` + `command_change` entries ending with "stand still". |
| "test this" | `host/irsp/interaction/loop_control.py` | Bench → ScenarioSpec: policy, gravity, friction, slope, the running motion plan (one cycle) or the current command, the last push (≤ 2 min old) as its ESTIMATED force profile. Objects are not carried over (stated). 16 seeds, an ordinary evaluation job with replay check and Wilson interval, on **3 low-priority worker processes** (`os.nice(10)` on Linux). The live bench's late steps during the test are reported with the result. |
| "retrain on this" | same + `training/retrain.py` | Microduck only. Needs a finished test with ≥ 1 knock-down and a mapped failure family (push, now including captured push profiles by net impulse; low friction). 40 iterations × 128 envs (the M-18 setting, about 49 min). **Queued until the headset leaves VR** (or the live session closes, or the desktop "Start now" button), then the existing 4-part gate. Promotion stays a human action on the desktop. |
| Sticks | `interaction/objects.py` (limits `bench-objects@1.2.0`), `authors/objects.py`, `object_control.py`, STICK pad | Capsule/cylinder half-length up to 0.25 m (was 0.10). Default stick 2 cm × 32 cm, 60 g, laid down across in front of the robot. A 60 cm stick is refused. Slot count unchanged (one capsule), so older sessions keep their model layout. |
| Quiet panel, debug mode | `client/src/xr.ts` | Short panel by default (status chip with "forces estimated", proposal, walking/test/retrain chips, held object, last push estimate, flash). **INFO** pad (or `?debug=1`, remembered) shows the full panel: latency, rates, help line, events. The panel background only covers its text. |
| Microphone | `client/src/xr.ts` | While TALK records: a big blue microphone 0.5 m in front of the eyes with a ring that follows the voice level. |
| Path drawing | `client/src/xr.ts` | Blue tube = commanded path, green = walked; a mat under the path where it leaves the 1.2 × 0.8 m bench (the physics floor is unbounded). Also shown in the desktop 3D view. |
| Desktop | `client/src/sandbox.ts`, `index.html` | Motion/test/retrain proposals with Accept; status line under the environment; presets (Stick, Circle 1 m, Turn 90°, Stand still, Test this, Retrain on this). |
| System recenter | `client/src/xr.ts` | The reference space `reset` event recenters on the next frame, as A does. |

## Measured evidence (Linux, 2026-12-05)

- `uv run pytest`: **134 passed** (11 new in `tests/unit/test_motion_loop.py`: compile, rejection reasons, circle fit, author compile + validation, live plan run + measurement + thumbstick cancel + bit-for-bit replay, finite plan + STOP, "test this" spec and job submission (fake job manager), retrain refusal before a test, push-profile mapping, sticks).
- Client: `tsc --noEmit` + build OK; 6 client tests pass.
- `validate_foundation.py`, `validate_contracts.py`: PASS.

## Not verified / open

- **Nothing on the headset yet**: panel readability, microphone icon, STICK grip/poke, path drawing, Meta recenter (session plan rows A4b, M1–M9).
- Whether 3 low-priority workers keep the live bench at 50 Hz on this PC: the result reports the live bench's late steps; check it on the device. This deliberately relaxes the earlier practice "no batch jobs while someone is in the headset" for the 16-seed test only; retraining still waits for the headset to leave.
- The measured circle diameter on the real policy (velstand tracks yaw-rate commands imperfectly; the fit is shown, not assumed).
- A held stick poking the robot: forces go through the 5 N grasp spring and are ESTIMATED like every contact.

## Round 2 (same day, after the first device try)

Owner report: the circle was drawn but the robot went far away and was not on the blue line; placing the bench on
the floor in MR put it underground with the pads out of reach; no reset in MR.

Findings (from the saved sessions, re-executed on the PC):
- Every live session started with a 0.2 m/s walk command: the robot walked off the bench by itself (session
  `01a245b1`: 22 min of walking forward). **Fixed:** sessions start standing; desktop Walk slider starts at 0.
- Open-loop velocity commands drift because velstand tracks them loosely: about half the commanded speed and 20-36 %
  of the commanded turn rate, worse at gentle rates (upstream notes agree: almost no turning at 0.3 rad/s, weak turning
  on the spot). Session `01a245c7`: the 0.6 m circle stayed within 0.3 m of the line; the 2 m circle drifted **5.8 m**
  in 163 s. **Fixed:** a deterministic path follower (`motion.Follower`, `pure-pursuit@1.0.0`) steers the walking
  command onto the path every control step; turns are tight walking arcs (the policy barely turns on the spot).
  Re-simulated on the PC: 0.6 / 1 / 2 m circles within 1-3 cm of the path, 50 cm square within 6 cm, 1 m straight
  within 2 cm, 90 deg turn within 3.4 deg in 4 s. The walk is slow (about 0.08 m/s at a 0.2 m/s command); the panel
  shows the measured speed and distance from the path.
- Batch runs: new perturbation `path_follow` (schema + validator + runtime), used by authored motions and "test
  this", so tests steer like the bench; deterministic (same digest twice, tested).
- Lap count used the ideal clock ("lap 3" during lap 1). **Fixed:** counted by the angle actually turned / follower laps.
- Thumbstick: returning to centre could be dropped by the 150 ms throttle, leaving the robot walking. **Fixed.**
- MR floor placement: hit tests a few cm low put the robot below the real floor and the pads at floor level.
  **Fixed:** floor placements snap to the floor and the pads go on a hand-height console between the user and robot.
- **RESET** pad added (VR and MR).
- **Open (pre-existing, not from this change):** sessions with objects do not always re-execute bit for bit
  (`01a24594`, recorded before today's changes, and `01a245c7`); sessions without objects do (`01a245b1`,
  `01a2458f`). To investigate; until then "Save & verify" may say NOT identical when a ball or stick was used.

Tests after round 2: 135 Python tests pass (12 in `test_motion_loop.py`), client build and tests pass, contracts PASS.

## Round 3 (same day): the demo path, recording → retrain

Owner request: a demo video recorded in the headset. Place the robot on a table in MR, ask it by voice to walk a circle on a
slippery ("icy") floor, press REC, keep pushing it, say the recordings can be used to retrain. Later, the browser
shows the recording with a Retrain button.

| Piece | Where | Notes |
|---|---|---|
| One sentence for floor + walk | `server/sandbox.py` (`_propose_combo`) | "walk in a circle of half a metre on a slippery floor, friction 0.3" makes one proposal ("floor friction 0.3, then walk a circle 0.5 m across…"). Both parts are checked separately; if either is rejected, both are. ACCEPT applies the floor, then the walk, at the same step boundary. Spoken sizes "half a metre" and "a metre" are parsed. |
| Pushes saved with a recording | `interaction/capture.py` (`write_pushes`), `sandbox.capture_stop` | Only when the sim_events scope is granted: `pushes.json` holds the pushes of the capture window (ESTIMATED, same records as the push list), and `bench.json` holds the bench settings at the end (policy, floor, gravity, slope, motion plan). These are derived files, not manifest streams. `pushes.json` is rewritten once the last push's outcome is judged (2 s after it ends) or when the session closes. |
| Recording chip | `client/src/xr.ts` | "● RECORDING m:ss · N pushes recorded (K knocked it down)"; the scopes are shown in debug mode. |
| "use these recordings to retrain" | `interaction/loop_control.py` (`_propose_retrain_recording`, `recording_target`, `retrain_plan`) | Microduck only. The target is the recorded push with the largest net horizontal impulse **among those that knocked the robot down**. The retraining push range is sized from it, so it covers every smaller recorded push. The target scenario = bench settings + motion plan (one pass, steered) + that push's force profile. It is validated, checked against `overrides_for` and `available()`, and refused with the reason when no push knocked it down, nothing was recorded, the scope is missing, or a job is running. ACCEPT stops and saves the recording, then queues the job (40 × 128, the 4-part gate). The job starts when the headset leaves VR, as before. The headset shows a short line; the desktop shows the full summary. The journal records `retrain_queued` with the capture and push ids, and the recording gets `retrain.json`. |
| Desktop "Retrain on this recording" | `server/app.py` (`GET/POST /api/captures/{id}/retrain`), `client/src/sandbox.ts` | Each row lists pushes, knock-downs and peak force (estimated). The button opens a dialog with the summary, then starts training. It is refused while a Quest is sending poses to a live session (last sample under 3 s ago) or while another training job runs. The row then shows the job phase and the gate result; promotion stays on the Policies view. |

The floor for the demo: our parser maps "icy" to friction 0.05. At that value the robot falls on its own (17-48 falls in
45 s without any push, both policies), and at 0.2 it cannot steer (2.5 m off a 50 cm circle). At 0.3-0.6 it walks the
50 cm circle within 3-8 cm with no falls. "Icy" was **not** remapped. The demo says "slippery, friction 0.3".

Tests: `tests/unit/test_recording_retrain.py` (4 tests):
- one-sentence proposal, and the rejection of either part;
- headset path: chip counts, strongest knock-down push chosen, summary wording, ACCEPT saves the recording, files written, queued, started on `xr_ended` with 40 × 128;
- refusals: nothing recorded, scope missing, no knock-down, push still being judged; `pushes.json` rewritten after the outcome;
- desktop endpoint: preview, refused in VR, started, listed, one job at a time.

Pushes in these tests are injected records; the contact model has its own tests. **Nothing here ran training; nothing ran on the Quest (NOT RUN).**
`uv run pytest`: 139 passed. Client: tsc + build + 6 tests pass. `validate_foundation.py` and `validate_contracts.py` PASS.

Push size on the demo floor: friction 0.3, 50 cm circle with the path follower, one sideways force pulse of 0.3 s at 6 s, 6 seeds each (scripted force_pulse, not a headset push):

| Push | velstand_665ae4eb | velstand |
|---|---|---|
| 2.0 N | 1/6 knocked down | 1/6 |
| 3.5 N | 6/6 | 5/6 |
| 5.0 N | 6/6 | 6/6 |
| 7.0 N | 6/6 | 6/6 |

So on this floor a gentle push mostly stays up and a firm one (about 3.5 N or more on the readout) knocks it down.

## Round 4 (same day): "touching doesn't work in MR, speech failed"

Findings (PC side):
- The headset **rebooted at about 12:58** (`adb shell uptime`: up 9 min at 13:07). A reboot clears `adb reverse`, so
  the page could not reach the PC: no input, no state, and no speech (TALK posts the audio to the PC). `adb reverse --list`
  was empty at 13:04; re-added at 13:05.
- No headset session reached the server after 11:48. No Deepgram call since 11:42 (provider ledger); TALK had worked
  six times between 11:35 and 11:42. So the recent "speech failed" was the lost link, not Deepgram.
- The link monitor did not hang: its output was block-buffered, so lines reached the file in bursts.
- In MR, touch and pads stay off until the second safety acknowledgement (REQ-MRO-005), which is easy to miss.

Fixes:
- `scripts/quest_usb.py watch` re-adds the USB forward whenever the headset is present and the forward is missing,
  says so, and flushes every line.
- Headset panel: DISCONNECTED with what to do, also before the first host state (it said LIVE SIMULATION) and on
  the MR placement screens (they always said LIVE SIMULATION).
- MR acknowledgement: a green **OK · START** button 0.38 m ahead of you (poke it, or pinch/trigger/A as before), and a
  "TOUCH OFF" line until it is acknowledged. The reminder text is unchanged.
- TALK refuses when the PC is not reachable, catches an empty recording, and shows the PC's reason when speech-to-text
  fails. Deepgram errors now carry their HTTP status and message, and the server prints them.

Tests: 139 Python tests pass; client tsc + build + 6 tests pass. **Device behaviour of these changes: NOT RUN.**

## Round 5 (same day): "slippery" without a number

Owner direction: saying "slippery" must not require "friction 0.3". Session `01a2462b`: "Please walk around the circle
in a slippery ground" gave ONE proposal (floor friction 0.2 + a 0.6 m circle, path follower), and the robot drifted far
from the line. 0.2 is below the friction at which the Microduck can steer (round 3: 2.5 m off a 50 cm circle at 0.2;
3-8 cm at 0.3).

Change (`interaction/env_control.py`):
- "slippery", "slippier", "slick", "wet" → **0.3**;
- "very/really/extremely/super slippery" → 0.2;
- "icy" → 0.05 (unchanged);
- a number always wins.

Any friction below 0.3 now carries a warning in the proposal text (measured Microduck behaviour). Tests updated (`test_env_control`, `test_motion_loop`, `test_recording_retrain`: "walk in a circle of half a metre on a slippery floor" → friction 0.3 + 0.5 m circle). 139 Python tests pass. Headset: NOT RUN.

## Round 6 (same day): the floor shows its friction

Owner request: the slippery floor must be visible in the UI (e.g. the floor turns blue). This is our own design; the idea
is common, and nothing was taken from the Nemesis source.

- `client/src/viewer.ts` `setSurface(mu)`. Normal friction (0.8-1.2) looks as before. Lower friction turns the bench
  top, the desktop floor and the path mat pale ice-blue and glossy: friction 0.3 is mostly blue, 0.05 fully. Higher
  friction (grippy) turns them darker and matte.
- In MR the plate on the real surface goes from 18 % to up to 58 % opaque when slippery (about 47 % at friction 0.3).
- The room floor is tinted only for floor-staged robots (G1/Go2), where it is the simulation floor.
- Driven by the live state (`env.friction_mu`) on the desktop and in the headset. Saved runs show their scenario's
  starting friction.
- Headset panel: a FLOOR line whenever the environment is not normal ("slippery · friction 0.3 (normal 1)", plus
  gravity or slope).

Checks: tsc, build and 6 client tests pass. **Not looked at yet: no screenshot here (no browser available to the
assistant); headset NOT RUN.**

## Round 7 (same day): AR with the G1, floor look in AR, REC chip

Findings:
- Session `01a24633` (Microduck, MR on a table, friction 0.3): 19 pushes registered, so pushes do work in AR.
- Session `01a24637` (**G1**, mapping floor-push-g1, cap 80 N) in AR: 70 XR frames/s but **0 input samples/s** (32 in
  total). In AR that happens only before the final acknowledgement, so the headset was on a placement or acknowledgement
  step. Which step could not be seen from the PC. A likely trigger: with floor-staged robots the pad console sits between
  user and robot, and a hand reaching past it could fire PLACE, which returns to placement and turns input off.
- With the G1 in AR the friction look had nowhere to show: the robot stands on the real floor, and the only tinted
  surface was the console, which is not the floor.

Changes (client only; served on reload):
- Pads fire on a poke from above: the fingertip must have hovered 3-15 cm over the pad in the last 0.8 s. STOP keeps
  the old rule.
- PLACE says that touch is off until you place again and poke OK · START.
- The headset reports `xr_kind`, the AR step (`mr_state`) and the last pad poked in its link stats, also from the
  placement screens; `quest_usb.py watch` prints them.
- Floor-staged robots in AR: a translucent patch (1.6 m radius) on the real floor around the robot shows the friction
  look when it is not normal. The console is never tinted.
- REC chip in plain words, always shown: "recording headset, hands (25 joints each), controllers, simulation (robot,
  pushes, objects) · no video, no audio", plus the push count.

Checks: tsc, build, 6 client tests, 139 Python tests pass. **Headset: NOT RUN.**

## Round 8 (same day): accept = left pinch

Owner: the ACCEPT pad did not work for accepting; use a left-hand pinch only. The ACCEPT pad is removed.
- A left pinch held 0.5 s accepts the proposal on the panel (`via: "left_pinch"`); with controllers, the left trigger does.
- It does nothing when there is no valid proposal, while the left hand holds an object, while an armed pinch control
  uses the left hand, or while the right hand also pinches (the two-hand confirm handles that).
- Proposals that need both hands (real-object twins, REQ-MRO-008) still need both.
- The panel says "Proposal (pinch your LEFT hand to accept)". The desktop Accept button is unchanged.

Client tsc, build and 6 tests pass. Headset: NOT RUN.
