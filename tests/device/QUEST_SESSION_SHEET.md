# Quest 3 session sheet: M-02 headset link, M-04 live view, M-05 embodied push

Fill this in on a real Quest 3. Each line you complete may be labelled `TESTED_ON_QUEST`; anything left blank stays `NOT RUN`.
**No developer mode and no cable are needed.** You need the headset, the PC running the host, and both on the same Wi-Fi.

## 0. Record first

| Field | Value |
|---|---|
| Date, tester | |
| Headset OS version (Settings → System → About) | |
| Quest Browser version (Browser → ⋮ → About) | |
| Wi-Fi: same network as the PC? (name / band 2.4 or 5 GHz) | |
| Host commit / build date of `client/dist` | |

## 1. Connect (about 3 minutes)

1. On the PC: `uv run irsp serve --lan`. It prints a **Quest address** like `https://10.x.x.x:8765/pair/123456`.
2. On the Quest, open **Browser** and type the Quest address **including `https://`**.
3. A certificate warning appears (the host made its own certificate). Choose **Advanced → Proceed**. You only need to do this once per certificate.
4. The bench opens on **Live bench**. Press **Enter VR**, then allow the permission prompt.

If the page never loads, the Wi-Fi probably isolates devices from each other (common on company networks). Use a phone hotspot or a small travel router that both the PC and the Quest join, then restart `serve --lan` so it prints the new address. Record what happened:

### 1b. USB route (only when developer mode is on)

No certificate or pairing code: over USB the page is `http://localhost`, which the browser treats as secure.

1. Linux only, once per PC: give your user access to the headset's USB device, then unplug and replug the cable.
   ```
   echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="2833", MODE="0660", GROUP="plugdev"' | sudo tee /etc/udev/rules.d/51-quest.rules
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```
2. Put the headset on and accept **Allow USB debugging** (tick *Always allow from this computer*).
3. On the PC, with `uv run irsp serve` running:
   `uv run python scripts/quest_usb.py info` (fills §0), then `uv run python scripts/quest_usb.py connect` (opens the bench in Quest Browser).
4. `uv run python scripts/quest_usb.py watch` prints the headset's link stats and pushes every 5 s while you test.

Record the route used (Wi-Fi or USB) with every latency number: USB latency says nothing about Wi-Fi.

| Check | Result |
|---|---|
| Route | Wi-Fi (`--lan`) / USB (`adb reverse`) |
| Page loaded over `https://<LAN IP>` after accepting the certificate (Wi-Fi), or `http://localhost` (USB) | yes / no |
| **Enter VR** button enabled (WebXR available on a self-signed HTTPS page) | yes / no, message shown |
| B-1 Immersive session started | yes / no |

## 2. Link (M-02)

The in-VR panel behind the bench shows input→ack latency, clock uncertainty and rates. The desktop page shows the same numbers under **Headset**. The host also stores them in `runs/sandbox/<session>/session.json` (`link_stats`).

| Check | How | Result |
|---|---|---|
| B-2 Host receives hand and controller samples | Desktop: `session … · N XR samples, 0 rejected`. Hold controllers, then put them down and show your hands | samples: ___ rejected: ___ |
| B-3 Frame conversion | The robot stands on the bench, upright, facing you, at the table edge (not floating, not sideways). Walk around it: it stays put | ok / wrong (describe) |
| B-4 Round-trip latency, ≥ 60 s (note the route) | Read after one minute in VR: median / p95 / clock ± | ___ / ___ / ± ___ ms |
| B-5 Rates | XR frames ___ Hz · input ___ Hz · state ___ Hz · hand data L ___ / R ___ Hz (hands only) | |
| B-6 Tracking loss | Hide a hand behind your back during a push: the proxy should let go (event `disengaged tracking lost` on the panel) | seen / not seen |
| B-7 Disconnect | Turn the PC's Wi-Fi off for 5 s, then on: the panel shows **DISCONNECTED** within about a second; the host keeps running | ok / not ok |

## 3. Live view (M-04)

| Check | How | Result |
|---|---|---|
| D-2 Scale 1:1 | Hold a controller next to the robot: the robot is about 25 cm tall | about ___ cm |
| D-3 Frame rate, 5 minutes | Note XR frames Hz at 1, 3 and 5 min. Any stutter or discomfort? | ___ / ___ / ___ Hz |
| D-5 Badge | The panel always shows **LIVE SIMULATION** (amber "STOPPED" when paused) | ok / not |
| Recenter | Press **A** (or poke RECENTER on the bench): the bench moves in front of you | ok / not |
| Seated | Sit down and recenter: the bench comes down to about 0.8 m below your eyes | ok / not |

## 4. Embodied push (M-05, E-8)

Push the robot's side gently. Forces shown are **estimates** from the contact model (`bench-push@1.0.0`), not measurements of your hand.

| Check | How | Result |
|---|---|---|
| 10 slow fingertip pushes (hands, no controllers) | Press the side of the body slowly with the index finger; count pushes that appear in the desktop list | ___ / 10 registered |
| 10 controller-tip pushes | Same with the tip of a controller | ___ / 10 registered |
| Firm push | Keep pressing: the readout rises to about 5 N, the red tether shows the gap between your hand and the proxy, and the robot falls | ok / not |
| Fast slap | Panel shows `rate limited`; no force spike in the list | ok / not |
| Emergency stop | Controller **B**, the STOP pad on the bench, and **Esc** on the desktop each stop everything at once | B ___ pad ___ Esc ___ |
| Capture | Take the headset off. On the desktop Live bench, press **Capture as test** on a push, then run it on 16 seeds | knock-downs ___ / 16 |
| Save & verify | Desktop **Save & verify** reports "identical, bit for bit" | yes / no |

## 4b. Objects (M-09)

Forces from objects hitting the robot are **estimates** (solver contact force), like pushes.

| Check | How | Result |
|---|---|---|
| Ball on the bench | Poke the orange **BALL** pad: a 50 g ball appears in front of the robot | ok / not |
| Hold with a controller | Put the controller tip on the ball and squeeze the grip: the ball follows the controller; "holding ball" on the panel | ok / not |
| Hold with a hand | Pinch thumb and index finger on the ball (hands only): it follows | ok / not |
| Ball in hand | Desktop **Objects** → "a ball in my right hand" → Accept, with the right hand in view: the ball appears on the palm. Hand hidden: "Right hand not tracked — hold it in view" | ok / not |
| Throw | Swing and open the hand (or release the grip) toward the robot: the panel shows "thrown at … m/s" and, if it hits, "Last hit … (estimated)". A fast swing near the robot says "throw limited" | speed ___ m/s |
| Too much energy | Ask for "a 300 g ball", throw hard: "Release refused: kinetic energy …" and the ball stays held until you slow down | ok / not |
| Clear | **CLEAR** pad removes every object | ok / not |
| Save & verify | After throwing, **Save & verify** says "identical, bit for bit" | yes / no |

## 4c. Mixed reality (M-14)

| Check | How | Result |
|---|---|---|
| Enter passthrough | Desktop page in the headset: **Enter MR (passthrough)**. The room appears; the panel chip reads **PASSTHROUGH · LIVE SIMULATION**; the safety reminder must be acknowledged (trigger, pinch or A) | ok / not |
| Place on a real table | Look at a table within arm's reach: a blue ring sits on it; trigger or pinch. The robot stands on the table, facing you; the panel says "Bench on: surface hit test, NN cm" | height ___ cm, looks right yes / no |
| Second reminder | After placing, the reminder appears again and must be acknowledged before pushes work | ok / not |
| Push in passthrough | Push the robot: same "≈ N est." readouts as in VR, readable against the room | readable yes / no |
| Room is not simulated | Throw a ball at a real wall: it passes through (stated on the panel) | ok / not |
| Leave | **EXIT MR** pad (or the page button): back to the page; the live session keeps running | ok / not |

## 6. More robots, language edits, anchors, control panels, observer (2026-12-01; all NOT RUN)

Nothing in this section has run on a Quest. Everything built here is `TESTED_ON_LINUX` only (unit and HTTP/WebSocket tests); the emulator is `MOCK`. Evidence: `.sdd/changes/CHG-20261201-*`. Forces stay **estimates**.

| Check | How | Pass criterion | Result |
|---|---|---|---|
| G1 floor staging | Top bar **Robot** → Unitree G1; Live bench → Enter VR | The humanoid stands on the real floor in front of you at about true size (pelvis about 0.77 m up), pads on a console at hand height, nothing hidden under the floor | ok / not |
| Go2 floor staging | Same with Unitree Go2 | The dog stands on the floor (base about 0.33 m), console pads reachable | ok / not |
| Console pads | Poke STOP, RESUME, RECENTER (and BALL / CLEAR) on the console, for each robot | Each pad acts once per poke; no pad needs reaching below the knee | G1 ___ Go2 ___ |
| Push the G1 by hand | Press its torso side slowly with a fingertip | Readout shows "≈ N est." and the proxy stays at or below the 5 N ceiling shown; the robot reacts; STOP works | ok / not |
| Push the Go2 by hand | Same on the dog's flank | Same as above | ok / not |
| TALK then ACCEPT | Live bench in VR, Microduck: poke **TALK**, say "moon gravity", poke **TALK** again; read the proposal on the panel; poke **ACCEPT** | The panel shows the transcript and a proposal naming gravity; after ACCEPT the robot visibly moves in low gravity; "normal world" resets it. Mic denied: a clear message, no change | ok / not |
| Reject by silence | Propose a change, do not accept | Nothing changes | ok / not |
| Two-hand confirm | Ask for something that needs it (for example "my real ball is in my right hand"); pinch with BOTH hands for 0.6 s | The proposal applies only after both pinches; one hand never applies it; dropping a hand early cancels | ok / not |
| SAVE SPOT and restore | In MR (passthrough): place the bench, poke **SAVE SPOT**; leave; start a new MR session | "Restoring ..." then the bench returns to the same place within a few cm of the real table; a failed restore says to place again; **Forget** (desktop list) removes it | offset ___ cm |
| Real-object twin | MR, hold a real ball in your right hand; say "my real ball is in my right hand"; two-hand confirm | A ball twin follows the hand, the panel says it is not tracked itself and not measured; a pinch does not drop it; hiding the hand removes it (no invented drop) | ok / not |
| Two open palms = STOP | Both hands open, palms forward, hold about 0.3 s | Everything stops (STOPPED chip); lowering the hands re-arms the gesture; resume needs X or RESUME. Check that hands resting palms-forward by accident do not trigger it | ok / not, false triggers ___ |
| VR control board | Desktop **Control panels**: propose "a slider for walking speed and a button to push it from the left"; Allow; in VR look to your right of the bench | A board with a slider and a button appears. A fingertip or controller tip moves the slider (robot walks slower/faster within the stated range); the button pushes; **DISARM** removes the board and the robot rests | ok / not |
| STOP removes the board | With the board armed, press STOP (pad or B) | The board disappears and the panel shows disarmed; the robot is at rest | ok / not |
| Two-hand allow | Propose a panel, then allow it from VR with both hands instead of the desktop button | The panel arms only after the two-hand gesture; the prompt text matches the desktop prompt | ok / not |
| Pinch binding | With a ball on the bench, Desktop **Control panels**: propose "pinch my right hand to set the mass" for the ball; Allow; in VR pinch slowly with the right hand away from the ball | The status panel shows a PINCH line; the ball's mass follows how closed the pinch is (desktop object list); hiding the hand changes nothing | ok / not |
| Instrument audible | Propose "a little keyboard instrument to play notes"; allow; poke a note | The note sounds in the headset (MOCK instrument played by the browser) within about 0.5 s; the panel says "sent and confirmed"; STOP silences it | ok / not |
| Observer on a phone | `uv run irsp serve --lan`; on a phone on the same Wi-Fi open the paired address with `?observe=1` while someone is in VR | The phone shows the live robot read-only at a few frames per second; touching it does nothing; the headset session does not stutter (compare Hz with section 3) | phone ok / not, headset Hz ___ |
| Comfort | Use G1 and Go2 for 10 minutes | Any nausea, scale discomfort, or panel unreadable at distance: note below | |

## 5. Notes

What felt wrong (latency, jitter, hand tracking misses, comfort, text too small, bench too high or low):

