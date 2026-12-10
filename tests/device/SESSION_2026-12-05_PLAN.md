# Quest 3 session plan, 2026-12-05: every feature, Microduck first

Route: **USB** (`quest_usb.py connect`; page `http://localhost:8765/?ws=live`). Latency numbers from this session say nothing about Wi-Fi.
Record results in `QUEST_SESSION_SHEET.md` (section numbers in brackets). Anything not done stays `NOT RUN`.
Forces are **estimates** from the contact model; the instrument is **MOCK**. No batch jobs on the PC while the headset is on.

Status key: **re-check** = already TESTED_ON_QUEST on 2026-11-28, quick confirmation only · **new** = never run on a headset.

## Part 1: Microduck, everything (about 60 to 75 min)

### A. Link and view (5 min) [§1b, §2, §3]
| # | Check | Status |
|---|---|---|
| A1 | Enter VR; robot upright on the bench, facing you, stays put as you walk around | re-check |
| A2 | Panel numbers after 60 s: input→ack median / p95, XR Hz, input Hz, state Hz | re-check |
| A3 | Hide a hand mid-push → `disengaged tracking lost` | re-check |
| A4 | Scale: about 25 cm next to a controller; A = recenter; seated recenter | re-check |
| A4b | Hands only (controllers down): turn 90°, hold the Meta button to recenter → the bench comes in front of you and the panel says "Recentered (headset recenter)". Same in a replay. In MR it only acts once the bench is placed (and then moves it off the table, like A) | new (2026-12-05 change) |
| A5 | Badge reads LIVE SIMULATION; STOPPED when paused | re-check |

### B. Pushes (10 min) [§4]
| # | Check | Status |
|---|---|---|
| B1 | 10 slow fingertip pushes, all registered | re-check |
| B2 | 10 controller-tip pushes (optional since DEC-023) | re-check |
| B3 | Firm push: readout climbs to about 5 N, tether visible, robot falls, then gets up | re-check |
| B4 | Fast slap near the robot: `rate limited`, no spike; a fast swing far away: no limit | re-check |
| B5 | STOP three ways: B button, STOP pad, Esc on the desktop | re-check |

### C. Objects (10 min) [§4b]
| # | Check | Status |
|---|---|---|
| C1 | BALL pad → ball in front of the robot | re-check |
| C2 | Hold with controller grip; hold with a pinch (hands only) | new for the pinch |
| C3 | "a ball in my right hand" (desktop Objects or TALK) → ball on the palm; hand hidden → clear refusal | new |
| C4 | Throw at the robot: "thrown at … m/s", "Last hit … (estimated)" | new |
| C5 | "a 300 g ball", throw hard: release refused, ball stays held | new |
| C6 | CLEAR pad removes everything | re-check |

### D. Talking to the bench (10 min) [§6]
| # | Check | Status |
|---|---|---|
| D1 | TALK, "moon gravity", TALK, read the proposal, left pinch (accept) → robot in low gravity; "normal world" resets | new |
| D2 | Propose something and do not accept → nothing changes | new |
| D3 | "make the floor icy" or "add a small curb" → proposal, left pinch (accept), robot reacts | new |
| D4 | Two-hand confirm: a change that needs it applies only after both hands pinch 0.6 s; one hand never does; dropping early cancels | new |

### E. Safety gesture (3 min) [§6]
| # | Check | Status |
|---|---|---|
| E1 | Two open palms forward for 0.3 s → STOPPED; resume needs X or RESUME | new |
| E2 | Rest your hands naturally for a minute, count false STOPs | new |

### F. Control panels (10 min) [§6]
| # | Check | Status |
|---|---|---|
| F1 | Desktop Control panels: "a slider for walking speed and a button to push it from the left" → Allow → board to the right of the bench; slider changes speed; button pushes | new |
| F2 | DISARM removes the board; STOP (pad or B) also removes it | new |
| F3 | Allow from VR with both hands instead of the desktop button | new |
| F4 | With a ball out: "pinch my right hand to set the mass" → PINCH line, mass follows the pinch | new |
| F5 | "a little keyboard instrument to play notes" → note sounds within about 0.5 s; STOP silences it | new |

### G. Recording and replay (5 min)
| # | Check | Status |
|---|---|---|
| G1 | REC pad on, push the robot for 20 s, REC off → a capture appears in `runs/captures/` | new on device |
| G2 | Replay the session in the headset (desktop replay → view in VR) | re-check |
| G3 | Desktop: Capture as test on one push → run on 16 seeds; Save & verify says "identical, bit for bit" | re-check |

### H. Mixed reality (10 to 15 min) [§4c, §6]
| # | Check | Status |
|---|---|---|
| H1 | Enter MR; acknowledge the safety reminder | new |
| H2 | Look at a real table: blue ring, trigger/pinch → robot on the table; second reminder before pushes work | new |
| H3 | Push and throw in passthrough; text readable against the room; a ball passes through a real wall | new |
| H4 | SAVE SPOT; EXIT MR; re-enter MR → bench restored within a few cm (measure the offset) | new |
| H5 | Hold a real ball in the right hand, say "my real ball is in my right hand", two-hand confirm → twin follows; hiding the hand removes it | new |
| H6 | EXIT MR pad → back to the page, live session still running | new |

### I. Protocol sign-off (headset off, 10 min, M-07)
`irsp protocol run --session <id>` on today's session, then the honesty review of the report and the rehearsal checklist in `docs/demo/OPERATOR_GUIDE.md`. Owner signs off or lists what is wrong.

### M. New today: talk → move → test → retrain, sticks, quiet panel (15 min; all new, 2026-12-05 change)
Reload the page first (exit VR, reload, Enter VR). Evidence: `.sdd/changes/CHG-20261205-talk-motion-loop/evidence.md`.

| # | Check | Status |
|---|---|---|
| M1 | Panel is short (status, proposal, last push); poke **INFO** → full panel with latency and help; poke again → short. Is it still disturbing? | new |
| M2 | Poke **TALK**: a big blue microphone appears in front of you, its ring moves with your voice; poke TALK again → it disappears, "Heard: …" | new |
| M3 | Say "walk in a circle of 1 meter diameter" → proposal shows speed and turn; left pinch (accept) → robot walks the circle, blue path drawn (mat beyond the bench), green walked trail, panel "walked circle ≈ … m across (measured)" after most of a lap | new |
| M4 | Say "turn 90 degrees right", "walk forward 50 centimetres", "a square of 40 centimetres", "stand still"; then move the thumbstick during a plan → plan ends | new |
| M5 | Say "a circle of 20 centimetres radius at 0.3 metres per second" → rejected with the reason (no clamping) | new |
| M6 | During a circle, push the robot once, then say "test this" → proposal lists slippery/gravity if set, the circle, your push; left pinch (accept) → TEST chip counts to 16 while you keep using the bench; note any stutter and the "late steps" on the desktop | new |
| M7 | If the test knocked it down: say "retrain on this" → proposal "starts when you leave VR"; left pinch (accept) → RETRAIN queued. Leave VR → desktop shows retraining running (about 50 min; don't re-enter VR meanwhile unless you accept lag) | new |
| M8 | Poke **STICK** → a stick lies in front of the robot; grip or pinch it, poke the robot with it; "Last hit … (estimated)" | new |
| M9 | Say "a long stick in my right hand" → appears in the hand; "a 60 cm stick" → refused | new |

> **2026-12-05 change:** the ACCEPT pad is gone. To accept a proposal, pinch your LEFT hand for 0.5 s (with controllers: the left trigger). Proposals that need both hands still need both. Wherever a row below says "left pinch (accept)", that is what to do.

### N. Demo path: recording → retrain from the headset (10 min; all new, 2026-12-05 round 3)
Policy picker on the desktop: **velstand_665ae4eb** (the policy retraining starts from), then Live bench → Enter MR.

| # | Check | Status |
|---|---|---|
| N0 | After placing the bench: green OK · START button in front of you; poke it → the TOUCH OFF line goes and pushes work. Unplug/replug the cable: the watch says the forward was re-added; reload → DISCONNECTED goes away | new (round 4) |
| N1 | Robot placed on a real table; TALK "walk in a circle of half a metre on a slippery floor, friction 0.3" → ONE proposal "floor friction 0.3, then walk a circle 0.5 m across…" → left pinch (accept) → floor changes and the circle starts | new |
| N2 | Poke REC → chip "● RECORDING · 0 pushes recorded"; each push adds one; "(K knocked it down)" updates about 2 s after a push | new |
| N3 | TALK "use these recordings to retrain" → proposal "Retrain on this recording: K of N pushes knocked it down (forces estimated) · about 50 min, starts when you leave VR · a gate checks the result"; with no knock-down → rejected with the reason | new |
| N4 | left pinch (accept) → recording stops and is saved; RETRAIN chip "queued from your recording" | new |
| N5 | Leave VR → retraining starts (desktop Recording list: "retraining: …"); do not re-enter VR while it runs | new |
| N6 | Desktop Recording list: the row shows pushes, knock-downs, peak (estimated); on a recording without a queued job, "Retrain on this recording" → dialog → Start (refused while a headset is in VR) | new |

## Part 2: Unitree G1 (about 15 min)
Top bar **Robot → Unitree G1**, then Live bench → Enter VR. Expected differences: no get-up after a fall (end of trial, press RESUME); objects are capped at Microduck sizes (8 cm, 0.3 kg); terrain at 3 cm.

| # | Check | Status |
|---|---|---|
| J1 | Stands on the real floor at true size (pelvis about 0.77 m), nothing below the floor | new |
| J2 | Console pads at hand height: STOP, RESUME, RECENTER, BALL, CLEAR each act once | new |
| J3 | Fingertip push on the torso side: "≈ N est.", proxy at or below the ceiling shown, robot reacts | new |
| J4 | Walk speed with the stick: up to 0.8 m/s; walk around it safely (clear space!) | new |
| J5 | TALK "moon gravity" → left pinch (accept) works for the G1 too | new |
| J6 | Control panel slider and push button use the G1 range | new |

## Part 3: Unitree Go2 (about 10 min)
Same as Part 2 with **Robot → Unitree Go2** (base about 0.33 m). Repeat J1 to J4 as K1 to K4.

## Part 4: Observer and comfort (10 min)
| # | Check | Status |
|---|---|---|
| L1 | Observer on a second screen: on the PC open `http://localhost:8765/?observe=1` while you are in VR; it follows read-only; headset Hz unchanged. (The phone variant needs `serve --lan` and a Wi-Fi restart of the session; do it only if time allows.) | new |
| L2 | 10 minutes with G1 and Go2: nausea, scale, readable panels | new |

## After the session (me, on the PC)
Collect `runs/sandbox/<session>/session.json` link stats, the watch log, captures and push lists; fill the evidence file; update `QUEST_SESSION_SHEET.md`, MILESTONES and CLAUDE.md with only what you actually saw.
