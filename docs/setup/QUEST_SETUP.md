# Meta Quest 3 setup

The headset runs nothing of ours: it opens a web page in **Quest Browser** and enters WebXR. The robot, the physics and
every decision run on the PC (the host). There are two ways to link the headset to the host. Pick one.

| | Wi-Fi (`--lan`) | USB cable (`adb`) |
|---|---|---|
| Developer mode | not needed | needed |
| Certificate warning | once, accept it | none (`http://localhost` counts as secure) |
| Extra software on the PC | none | Android platform-tools (`adb`) |
| What we measured on it | not measured yet | 2026-11-28 and 2026-12-05 sessions (below) |
| Good for | quick demos, no cable | development, measuring latency, reliability |

Before either route, set up the host once: `uv run python scripts/setup.py` (see the [README](../../README.md)).

## Route A: Wi-Fi, no developer mode

1. The PC and the Quest join **the same Wi-Fi**.
2. On the PC: `uv run irsp serve --lan`. It prints a **Quest address** like `https://<PC address>:8765/pair/<code>`.
   A new pairing code is made each time the host starts; a device without it is refused. Don't share it.
3. On the Quest, open **Browser** and type the whole address, including `https://`.
4. A certificate warning appears: the host made its own certificate (kept in `.local/lan/`, never committed).
   Choose **Advanced → Proceed**. You do this once per certificate.
5. The page opens. Go to **Live bench**, press **Enter VR** (or **Enter MR** for passthrough) and allow the prompt.

If the page never loads, the network probably keeps devices apart (common on company and hotel Wi-Fi). Put both on a
phone hotspot and restart `serve --lan`, which then prints the new address.

## Route B: USB cable, developer mode

This is the route we used on the real headset.

1. **Turn on developer mode once.** In the Meta Horizon phone app: **Devices → your Quest 3 → Headset settings →
   Developer mode → on**. The app asks you to join or create a developer organization at
   <https://developer.meta.com> first (free; it may ask to verify the account). Restart the headset.
2. **Install `adb`** (Android SDK platform-tools) and put it on PATH: Linux `sudo apt install adb`, macOS
   `brew install android-platform-tools`, Windows: the platform-tools zip from developer.android.com.
3. **Linux only, once per PC:** allow your user to open the headset's USB device, then unplug and replug the cable:
   ```
   echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="2833", MODE="0660", GROUP="plugdev"' | sudo tee /etc/udev/rules.d/51-quest.rules
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```
4. Plug in the cable, put the headset on and accept **Allow USB debugging** (tick *Always allow from this computer*).
5. On the PC, in two terminals:
   ```
   uv run irsp serve
   uv run python scripts/quest_usb.py connect     # adb reverse tcp:8765, opens the bench in Quest Browser
   ```
6. In the headset: **Enter VR** or **Enter MR**.

The other helpers in `scripts/quest_usb.py`:

| Command | Does |
|---|---|
| `info` | headset model, OS and browser versions, battery (paste it into the session sheet) |
| `watch` | prints latency, frame rate and pushes every 5 s; re-adds the USB link after a replug or reboot |
| `devtools` | forwards Quest Browser's DevTools to `127.0.0.1:9223` (open it from desktop Chrome) |

## No headset: the emulator

Open `http://127.0.0.1:8765/?ws=live&xr=emulate`: Meta's IWER emulator stands in for the headset in a desktop browser.
Input from it is labelled MOCK; it checks the page and the protocol, not tracking, comfort or latency.

## In the headset

| Do | How |
|---|---|
| Pick a robot | **Robot** menu on the page before entering (Microduck; G1 and Go2 after `setup.py --robots` and the G1 conversion) |
| Put the robot on your real table | **Enter MR**, acknowledge the safety reminder, look at the table (a blue ring appears), trigger or pinch |
| Push | Fingertip or controller tip on the robot. The force shown is an **estimate** from the contact model (`bench-push@1.2.0`), not a measurement: the headset tracks where your hand is, not how hard you press |
| Talk | Poke **TALK** and say what you want ("walk a circle on a slippery ground", "a ball in my right hand"), then **ACCEPT**. Speech needs a Deepgram key in `.env`; some requests also use OpenAI |
| Objects | **BALL**, **STICK** pads; hold with a pinch or the grip, throw by letting go; **CLEAR** removes them |
| Record | **REC** pad: head, hands (25 joints each), controllers and simulation events; no video, no audio. Saved under `runs/captures/` on the PC |
| Stop everything | Controller **B**, the **STOP** pad, two open palms forward, or **Esc** on the desktop |
| Recenter | Controller **A**, the **RECENTER** pad, or hold the Meta button |
| More information on the panel | **INFO** pad (debug mode: latency, rates, events) |

Keep the PC free while someone is in the headset: test suites, the protocol and training use every CPU core and the
live simulation falls behind. "Test this" from the bench is the one exception (low-priority workers, its effect is
reported).

## What we ran on a real Quest 3

| Date | Route | What happened | Evidence |
|---|---|---|---|
| 2026-11-28 | USB | First session, about 30 min. 77,208 headset samples, 0 rejected; input→ack round trip median 17.7–20.5 ms, p95 22.4–27.9 ms; 72 Hz; hand joints 36–72 Hz. Hand pushes 1.2–5.7 N (estimated); the whole session re-executed bit for bit on the PC (91,433 steps). It led to contact mapping 1.1.0 (speed limit only near the robot) | [`.sdd/changes/CHG-20261128-m07-quest-session/evidence.md`](../../.sdd/changes/CHG-20261128-m07-quest-session/evidence.md) |
| 2026-11-28 | USB | First device protocol run: blocks A, B, G pass; hand pushes 10/10 registered; report at proof level P5 after the controller block became optional (DEC-023) | same file, and `CLAUDE.md` history |
| 2026-12-05 | USB | Screen-recorded session: the robot on a real table in passthrough; "walk a circle on a slippery ground" by voice (friction 0.3, 0.6 m circle); pushes, a stick and a ball; the G1 and Go2; a 108 s motion recording (7,279 samples at 70.9 Hz, 5 pushes, 7 objects) | the session plan [`tests/device/SESSION_2026-12-05_PLAN.md`](../../tests/device/SESSION_2026-12-05_PLAN.md); numbers from the recording's manifest. The screen recording and the motion recording are personal and not published |

Headset used: Quest 3, OS build UP1A.231005.007.A1 (Android 14), Quest Browser 156 (Chrome 156). Host: Ubuntu 24.04,
Intel Core Ultra 5 225U, **no GPU**.

Not measured yet: the Wi-Fi route's latency, comfort over long sessions, the full session sheet sections 4c and 6 item
by item, and anything on Windows. The checklist to fill in on the device is
[`tests/device/QUEST_SESSION_SHEET.md`](../../tests/device/QUEST_SESSION_SHEET.md); the demonstration script is
[`docs/demo/OPERATOR_GUIDE.md`](../demo/OPERATOR_GUIDE.md).

## Troubleshooting

| Symptom | Fix |
|---|---|
| **Enter VR** is greyed out | The page isn't a secure context. Wi-Fi: use the `https://` address. USB: use `http://localhost:8765`, not the PC's address |
| `adb devices` is empty or says "no permissions" | Replug, accept the prompt in the headset; on Linux check the udev rule above |
| Page shows **DISCONNECTED** | The host or the link dropped. Leave VR, reload, Enter VR again. The session up to the drop is saved |
| Robot is off the bench or behind you | Press **A** or poke **RECENTER** |
| The sphere on your finger trails behind | Intended: near the robot, hand speed is limited to 1 m/s. Move slower |
| TALK does nothing | No Deepgram key in `.env`, or the browser was refused the microphone: allow it in Quest Browser's site settings |
