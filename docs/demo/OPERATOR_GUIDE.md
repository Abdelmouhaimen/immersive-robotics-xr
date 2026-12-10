# Operator guide: the four-minute demonstration (M-07)

Status: written 2026-11-28 from the build, **not yet rehearsed end to end on the Quest**. Update it after the first rehearsal
(what you actually clicked, what went wrong, timings).

## Before the audience arrives (about 15 minutes)

1. **Host PC:** `uv run irsp serve`, then open http://127.0.0.1:8765. The badge reads **LIVE SIMULATION** in Live bench.
2. **Headset link.** Pick one route:
   - **USB** (developer mode on): `uv run python scripts/quest_usb.py connect`.
   - **Wi-Fi** (no developer mode): start the host with `uv run irsp serve --lan` instead, then type the printed `https://…/pair/<code>` address in Quest Browser and accept the certificate once.
3. **Watch from the PC (optional):** in a second terminal, `uv run python scripts/quest_usb.py watch` prints latency, frame rate and pushes every 5 s.
4. **Device record:** `uv run python scripts/quest_usb.py info > runs/protocol/device.json` (USB), or note the headset OS and browser versions by hand.
5. **Check the headset:** put it on, press **Enter VR**, push the robot once. Then press **STOP** on the bench (or controller B) and leave VR.
6. **Prepare desktop tabs:**
   - **Test** with the sentence for step 2 typed but not run;
   - **Protocol** with the last report open.
7. **Charge:** the headset should be above 50 % (the `info` command shows the battery).
8. **Keep the PC free:** do not run the protocol, a suite or a training job while someone is in the headset. They use every CPU core and the live simulation falls behind. On 2026-11-28 the late-step count went from 0.1 % to 2 % of steps while batch jobs ran. Run the protocol after the headset part.

## The script

| # | Do | Say (one sentence) |
|---|---|---|
| 1 | Desktop **Live bench**: the robot walks. | "This is MuJoCo physics on this PC driving Pollen Robotics' own walking policy. Nothing is animated, and nothing was trained by us." |
| 2 | **Test**: run the typed sentence (for example "push it from the left with 3 N"); the review card appears; accept. | "Language only proposes numbers; they are checked against the robot's limits before anything runs." |
| 3 | Put the headset on; **Enter VR**. The robot is on the bench at true size. | "Same simulation, now in front of me at real scale." |
| 4 | Press the trunk's side gently with a fingertip; it recovers. Point at the **≈ N est.** tag. | "The headset knows where my finger is, not how hard I push: this force is an estimate from a contact model, and it is labelled as one." |
| 5 | Press harder: it falls and gets up. Controller **Y** resets. | "Past about 5 newtons it goes over." |
| 6 | Pick up a controller; a sharper prod with its tip. | "A controller tip is tracked better than a hand for fast pushes." |
| 7 | Leave VR (Meta button). Desktop: **Capture as test** on the last push. | "That push is now a repeatable test case." |
| 8 | Run it on 20 seeds; also open the Protocol report (scripted sweep). | "Here is how often that push knocks it down, with an interval, next to the scripted pushes. They are separate rows on purpose." |
| 9 | Open one run, press **VR** on the replay bar, put the headset on: the badge reads **REPLAY**. | "This is a recorded run, re-executed on the host bit for bit." |
| 10 | Protocol report → **Caveats**. | "The forces are estimates, the tracking and latency for this session are listed, the policies are upstream, and nothing was trained." |

## Choosing a robot

The **Robot** menu in the top bar picks Microduck, Unitree G1 (humanoid) or Unitree Go2 (quadruped). G1 and Go2 need `uv run python scripts/fetch_assets.py --robots`; the G1 policy also needs a one-off `uv run python scripts/convert_g1_policy.py` (it uses the optional training environment, `scripts/setup_training.py`). A robot that is not fetched is not listed. Change the robot before you start a Live bench or a test; the Live bench restarts for the new robot. In VR, G1 and Go2 stand on the real floor and the pads are on a console at hand height. Their push limits are placeholders, so do not quote them as measured. Only Microduck can be retrained or promoted. Device checks for the new robots are `NOT RUN` (sheet section 6).

## Showing the room: the observer view on a phone

While someone is in the headset (or the desktop Live bench is running), a phone on the same network can watch: with `uv run irsp serve --lan`, open the printed Quest address on the phone once (same pairing code), then add `?observe=1` to the page address (add `&session=<id>` to pick a session). It shows the newest live session read-only at about 10 frames per second; the host ignores everything an observer sends except clock sync. Do not start batch jobs while it is open if someone is in the headset.

## Control panels

1. **Desktop:** Live bench → **Control panels**. Type what you want ("a slider for walking speed and a button to push it from the left", or "a little keyboard instrument to play notes"). The host checks it against what the robot's driver declares and shows a dry run.
2. **Allow:** the **Allow** dialog shows a permission prompt written by the host from the checked values; read it, press **Allow**. Permission lasts 30 minutes.
3. **In VR:** the control board appears to the right of the bench. Move a slider with a fingertip or controller tip, poke buttons. **DISARM** or STOP removes the board. Two open palms forward also stop everything.
4. **Two-hand allow:** instead of the desktop button, pinch with both hands for 0.6 s on the headset to allow a panel.
5. **The instrument is simulated.** The "device" lives in the host, and the browser plays its notes: say so. No real device driver is installed, and none may be used without the owner's approval. Say "sent and confirmed" only where the panel does.

## If something goes wrong

| Symptom | Do |
|---|---|
| Quest page does not load (Wi-Fi) | Company Wi-Fi often isolates devices. Use a phone hotspot for both machines and restart `serve --lan`. Or use the USB route. |
| **Enter VR** greyed out | The page is not secure. Over USB use `http://localhost:8765`; over Wi-Fi use the `https://` address. |
| Panel shows **DISCONNECTED** | Host or link dropped. Leave VR, reload the page, press **Enter VR**. The session up to the drop is saved. |
| Robot stands off the bench | Press controller **A**, or poke **RECENTER**. |
| Proxy sphere trails your finger | That is the speed limit near the robot (1 m/s), and it is intended. Move slower. |
| Headset unavailable on the day | Present with the desktop pointer and the emulator (`?xr=emulate`), and say so on screen and aloud. Device items stay `NOT RUN`. This is a weaker demonstration. |

## After the demonstration: the protocol run (gate M-07)

1. **In VR, Live bench:** poke the **10 HAND** pad and do one slow fingertip press on the trunk side per trial. The panel counts the 10 trials and resets the robot between them. Then poke **10 CTRL** and do the same with a controller tip.
2. **Leave VR.** The session is saved when you leave Live bench or press **Save & verify**.
3. **Run the protocol.** On the desktop: **Protocol** → tick that session → **Run the protocol**. It takes about 3–4 minutes. Or from a terminal: `uv run irsp protocol run --session <id> --device runs/protocol/device.json`.
4. **Recompute independently:** `uv run python scripts/recompute_protocol.py runs/protocol/<report>/report.json`.
5. **Sign off:** a reviewer reads the report for any claim above proof level P5 (the "Honesty check" row), and the owner signs off.
