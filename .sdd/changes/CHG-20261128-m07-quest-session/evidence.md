# Evidence: first Quest 3 session, contact mapping 1.1.0, and the M-07 protocol machinery

```
Commands:    uv run python scripts/quest_usb.py info | connect | watch | devtools   (USB, developer mode)
             uv run pytest -q                                   (76 passed)
             npm test / npm run build (client/)                 (5 passed; clean)
             uv run irsp protocol run                           (scripted blocks only; report 01a21fac-f8fa-71b3-be17-7df24118a624, 136.9 s)
             uv run python scripts/recompute_protocol.py runs/protocol/01a21fac-.../report.json   (69 numbers, 0 mismatches)
             headless Chrome + IWER emulator over CDP (guided trial E, replay in VR, Protocol and About views)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12; mujoco 3.10.0; Node 24.11; three 0.170.0
Headset:     Meta Quest 3 (eureka), OS build UP1A.231005.007.A1 (incremental 53145330026600520, Android 14),
             Quest Browser 156.0.0.38.16.1112015545 (Chrome 156.0.8078.47); route USB: adb reverse tcp:8765, page http://localhost:8765
Date:        2026-11-28
Labels:      TESTED_ON_QUEST (USB route) for the session numbers below; TESTED_ON_LINUX for host/desktop; emulator input MOCK.
             Contact forces ESTIMATED. Nothing here is TESTED_ON_WINDOWS. Wi-Fi route latency NOT RUN.
```

## 1. First session on a real Quest 3 (session `01a21f95`)

The owner connected the headset by USB with developer mode on (DEC-022 update). `quest_usb.py connect` set up `adb reverse`
and opened the bench in Quest Browser. The page reported a secure context (`http://localhost`), `immersive-vr: true` and
`immersive-ar: true`, and **Enter VR** was enabled. The owner entered VR and pushed the robot with a hand.

| Item (session sheet) | Measured | Label |
|---|---|---|
| B-1 immersive session | started (`immersive-vr`, `local-floor`, hand tracking) | TESTED_ON_QUEST |
| B-2 samples received | 77,208 XR samples, **0 rejected**, 0 out of order; 2,578 full schema checks, **0 failures**; `source_device = quest3` | TESTED_ON_QUEST |
| B-4 input→ack round trip (USB) | median **17.7–20.5 ms**, p95 **22.4–27.9 ms** over 60 s windows, about 3,000 samples per window; clock uncertainty ±0.8–1.25 ms | TESTED_ON_QUEST, USB only |
| B-5 rates | XR frames **72 Hz** (session reported 72), input 72 Hz, state 50 Hz; hand joint data 36–72 Hz per hand when tracked; 0 tracking-lost frames | TESTED_ON_QUEST |
| E-8 (partial) hand pushes | 9 fingertip pushes recorded, peaks 1.2–5.7 N estimated, 2 knocked the robot down; all touched the head (`jaw_soft`) | TESTED_ON_QUEST, ESTIMATED |
| E-5 on device | the session **re-executes bit for bit** from its journal: identical at 30,849 steps and again for the final save (91,433 steps, about 30 min, 58 s to re-execute) | TESTED_ON_QUEST + replay on Linux |
| Not observed by the owner yet | B-3 placement, D-2 scale, comfort, B-6/B-7, controller pushes, stop paths on the device | NOT RUN |

**Findings that changed the build:**

1. **Speed-limit events were mostly noise.** In 10 minutes the 1 m/s limit fired **91 times** under 1.0.0, almost always during ordinary hand movement far from the robot; the proxy sphere visibly trailed the fingertip. Mapping **1.1.0** applies the 1 m/s limit only within 0.15 m of the robot's touchable surfaces, allows 3 m/s elsewhere and flags only limiting near the robot. Coupling and proxies are unchanged; 1.0.0 is archived (`host/irsp/interaction/mappings/`) so sessions recorded under it still replay.
2. **Hand data arrives faster than assumed.** Hand joint updates ran at 36–72 Hz, not the ~30 Hz ADR-0002 assumed.
3. **Every push landed on the head.** Facing the user, the head box is the nearest surface. Protocol blocks D and E ask for the trunk side explicitly.
4. **Host load matters.** Late host steps were 32 in the first 30,849 steps (0.1 %), then 1,866 by 91,433 steps (2 %). The rise coincides with pilot sweeps and the protocol dry run using every core during the session. Operator guide: no batch jobs during a headset session.

## 2. Contact mapping `bench-push@1.1.0`

- **Schema:** `contact-mapping.schema.json` gains three optional safety fields, all additive (old mappings still validate): `rate_limit_zone_m` and `free_space_target_speed_mps`, which must be given together, and `near_miss_distance_m`.
- **`near_miss` event (TEST_STRATEGY §7):** a proxy that comes within 1 cm of a touchable surface and leaves without contact produces the event. It is detected with exact `mj_geomDistance` behind a bounding-sphere pre-filter, read-only, so it cannot change physics.
- **Zone test:** a step whose start *or* end lies inside the zone is limited, so a fast hand cannot enter the zone at free-space speed.
- **Tests:**
  - `test_rate_limit_applies_near_the_robot_only`, `test_near_miss_event_without_force` and `test_earlier_mapping_versions_stay_loadable` are new.
  - The E-1 ceiling, E-2 impact, identity and replay tests are unchanged and pass.

## 3. M-07 protocol machinery (TEST_STRATEGY §5)

| Piece | Where | Status |
|---|---|---|
| Fixed conditions set before the first run (seeds 1000–1019; per-side magnitudes from a pilot on seeds 0–59; registration threshold 80 %; force criterion defined) | `PROTOCOL` in `host/irsp/evaluation/protocol.py`; TEST_STRATEGY §5 | done |
| Guided embodied trials D (hand) and E (controller): robot reset before each trial (journalled at the right step, replay-tested), first push of the block's source registered, 20 s timeout = not registered | `sandbox.py` `protocol_start/stop`; VR pads **10 HAND / 10 CTRL**; desktop buttons | IMPLEMENTED; unit-tested; emulator MOCK |
| Per-push measures: mean and sustained (0.1 s) force, input age, tracking-gap / saturated / rate-limited steps, recovery time | `sandbox.py` push records | IMPLEMENTED |
| Session quality H: whole-session frame-interval histogram (1 ms bins), stall episodes, link-stats history every 5 s | `xr.ts` stats, `sandbox.py` `link_stats_history` | IMPLEMENTED; not yet recorded on the Quest |
| Protocol runner A–H, success measures, proof level, Markdown + JSON report, evaluation report | `irsp protocol run|list|show`, `POST /api/protocol/run` | IMPLEMENTED |
| Independent re-computation (standard library only, no project code) | `scripts/recompute_protocol.py` | done |
| Desktop report view (scripted and embodied in separate sections) | **Protocol** workspace | IMPLEMENTED |
| Replay in the headset (REPLAY badge, verdict, view follows the robot, loop) | **VR** button on the replay bar; `HeadsetBench.enterReplay` | IMPLEMENTED; emulator only |
| About panel (licences, attributions, what is real) | **About** in the top bar | IMPLEMENTED |
| Operator guide | `docs/demo/OPERATOR_GUIDE.md` | written; **not rehearsed** |

**Pilot (sets the ranges; not part of the protocol).** Same timing, seeds 0–59, light mode. Pushes from the **left** knock the robot down at much lower force than pushes from the right:

| Push | Right | Left |
|---|---|---|
| 1 N | 0/40 | 0/40 |
| 1.5 N | 0/40 | 0/60 |
| 2 N | 1/60 | 12/20 |
| 3 N | 1/60 | 19/20 |
| 4 N | 3/20 | 14/20 |
| 5 N | 6/20 | — |
| 6 N | 15/20 | 60/60 |
| 8 N | 60/60 | — |

**Dry run of the scripted blocks** (report `01a21fac-f8fa-71b3-be17-7df24118a624`, TESTED_ON_LINUX):

| Measure | Result |
|---|---|
| A. Baseline | **PASS**, 0/20 falls |
| B. Graded effect | **PASS** on both sides. Right: 1 N 0/20 → 8 N 20/20; 50 %-fall force **4.71 N** (95 % CI 4.36–5.07). Left: 1 N 0/20 → 6 N 20/20; 50 %-fall force **3.31 N** (2.87–3.74); 3 N 11/20 and 4 N 10/20 is a dip within interval overlap |
| C. Low friction μ 0.4 vs μ 1.0 | 4 N 7/20 vs 5/20; 5 N 13/20 vs 13/20; 6 N 20/20 vs 17/20 |
| G. Scripted repeatability | **PASS**, 320/320 bitwise |
| Independent re-computation | 69 numbers, 0 mismatches |
| Embodied rows | NOT_RUN (no session given) |

**Emulator (MOCK):**
- **Guided trials:** block E registered the scripted controller press as trial E1 (≈ 5.0 N estimated, knocked down). Trials 2 and 3 timed out as not registered, and the panel prompt and pads rendered.
- **Replay in VR:** a protocol B run (5 N from the right, seed 1001) played on the bench with the REPLAY chip and "bit-identical". The bench stays fixed while the view follows the robot.

## Not done, not claimed

- **Device protocol:** blocks D, E, F and H have not been run on the Quest, so there is no P5 report yet. This needs the owner in the headset: the **10 HAND** and **10 CTRL** pads, then **Protocol → Run**.
- **Owner checks:** the remaining device checks (B-3, B-6, B-7, D-2, D-3, comfort, controller pushes, stop paths) wait on the owner's observations.
- **Wi-Fi route:** latency over Wi-Fi is NOT RUN. Every latency above is USB.
- **Replay in VR:** on the Quest it is NOT RUN; it has run in the emulator only.
- **Sign-off:** the operator guide has not been rehearsed. The honesty review (protocol row "Honesty check") and the owner's sign-off are open.

## 4. First protocol run with the owner in the headset (report `01a22015-fd77-7e39-a082-5c2a4f0a8752`)

```
Command:  uv run irsp protocol run --session 01a22008-3833-70fc-bbdd-4d0b43299fa0 --device runs/protocol/device.json   (197 s)
          uv run python scripts/recompute_protocol.py runs/protocol/01a22015-.../report.json   (106 numbers, 0 mismatches)
Session:  01a22008 (Quest 3, USB, mapping bench-push@1.2.0, objects bench-objects@1.0.0), 40,963 steps; also used for
          object and passthrough trials. Device record: runs/protocol/device.json (OS build UP1A.231005.007.A1, Quest Browser 156.0.0.38.16).
Labels:   blocks D, E, H TESTED_ON_QUEST (USB); forces ESTIMATED; proof level P4 (one measure FAILED, so not P5).
```

| Measure | Status | Value |
|---|---|---|
| Baseline (A) | PASS | 0/20 falls |
| Graded effect (B) | PASS | both sides 0 → 1, non-decreasing within overlap |
| Scripted repeatability (G) | PASS | 320/320 bitwise |
| Embodied re-executability (G) | PASS | headset session identical (40,963 steps); captured-push runs 20/20 bitwise |
| **Embodied input usable** | **FAIL** | D 10/10 registered; **E 6/10** (< 80 %). E trials 1–3 timed out with 3, 15 and 15 *hand* pushes (wrong input for the controller block), and trial 4 had no push. Max sustained 4.72 N, max peak 5.29 N, both within bounds |
| Forces plausible | DESCRIPTIVE | 14/16 embodied peaks inside 1–8 N (two fingertip touches at 0.45 and 0.55 N) |
| Transparency | PASS | frame rate median 74 fps, 1st percentile 57 fps over 40,263 frames in 3 immersive entries; input→ack median of window medians 20.6 ms, worst p95 26.4 ms (58 windows, USB); 20,533 samples, 0 rejected, 0 schema failures |
| Honesty check | NEEDS_REVIEWER | |

- **Block D:** 4 of 10 fingertip pushes knocked the robot down (peaks 4.7–5.1 N estimated; sustained about 4.6 N).
- **Block E:** 1 of the 6 registered controller pushes knocked it down.
- **Block F:** the strongest non-saturated push was a 2.64 N fingertip push. Replayed as a test, it knocked the robot down in 0/20 runs (95 % CI 0–16 %).
- **To reach P5:** repeat block E with the controller tip (10 pushes), then re-run the protocol.

**Defects found by this run, all fixed:**

1. **Dropped headset samples.** The page restarted its sample counter on every immersive entry, so the host dropped samples as "out of order" (10,063 of 20,533) until the counter passed the old maximum. This also blanked the latency figure after the first entry. Fix: the counter stays monotonic for a live session.
2. **Held-object blow-up.** A held ball blew up at control step 8905, during trial E4, which had no controller push, and MuJoCo reset the simulation. Cause: spin damping used the body-frame angular velocity as a world torque. Fixed in limits `bench-objects@1.1.0`, with a regression test; 1.0.0 sessions replay with 1.0.0 behaviour (this one is still identical).
3. **Recovery time.** It measured the first stable instant after a push (0.08 s everywhere, even for knock-downs). Now it is 0.5 s of continuous stability, after getting up if the robot fell. An erratum sits next to the report (`ERRATA.md`); no status changes.
4. **BALL pad refusals.** Pressing BALL with a ball already in place was refused as an overlap (9 times). The pad now tries front, left, right, then behind.
5. **Scoring rule.** Trials of block attempts that were stopped are now listed but not scored. The rule was written after this run and is stated in the report; it changed no status.

## 5. Protocol 1.1.0 (owner decision DEC-023): report `01a22022-bad2-77e4-aae9-fb074f819b5d`, proof level **P5**

Same session and device record. Block E is optional under 1.1.0 (reported 6/10, not scored); the amendment is printed in
the report's caveats. Results:
- **Pass:** A, B, G (scripted 320/320, session identical, captured 20/20), D 10/10 with every push within the force bounds, and Transparency.
- **Descriptive:** force plausibility.
- **Open:** the honesty review needs a reviewer.

The independent recompute matched all 106 numbers. `ERRATA.md` next to the report covers recovery times and the E4 held-ball reset.

**Still open for M-07:** the honesty review (a person reads the report and the screens for any claim above P5), a rehearsal
of `docs/demo/OPERATOR_GUIDE.md`, and the owner's sign-off.
