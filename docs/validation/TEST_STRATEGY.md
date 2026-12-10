# Test strategy

**Status:** PROPOSED (2026-11-11). Not owner-approved. **No test described here exists or has been run.**
Evidence wording and proof levels: `EVIDENCE_RULES.md`. Per-requirement verification: each `specs/<module>/requirements.md`.

## 1. Principles

1. **Most of the system is testable without a headset.** Physics, scenarios, contact mapping, journals, replay and reports are deterministic and run headless on CPU. The headset is needed only to observe what the device itself does.
2. **Recorded and synthetic input streams stand in for people.** A stream of `xr_input` messages — captured on a device or generated — drives the same code path as a live session. This makes embodied behaviour regression-testable.
3. **Device tests are protocols with record sheets**, performed by a person, with headset OS and browser versions written down. They are never inferred from emulator runs.
4. **Thresholds come from measurement.** Where a number is not yet known, the spec says `TBD - needs measurement` and names the milestone that supplies it.

## 2. Test layers

| Layer | What it checks | Where it runs | Needs headset | Introduced |
|---|---|---|---|---|
| Repository validators | Required files, IDs, traceability; schemas and examples | Any OS, seconds | No | M-00 (exist) |
| Unit | Frame conversion, quaternion order, detectors, bounds, digest, interval maths, template parsing | CPU, seconds | No | M-01 → M-06 |
| Contract | Code models and wire messages against JSON Schemas; must-reject documents rejected | CPU, seconds | No | M-03 |
| Physics integration | Model facts vs manifest; adapter vs upstream reference; force application exactness; determinism; replay | CPU, under a few minutes | No | M-01, M-03 |
| Interaction integration | Proxy ceiling, impact bound, guard rails, stop, identity test, embodied replay — with synthetic and recorded streams | CPU | No | M-05 |
| Server integration | Headless socket client: handshake, validation, time sync, liveness, reconnect, observer | CPU | No | M-04 |
| Client (desktop) | Rendering of known poses, badge correctness, UI wording, emulator-driven XR session | Desktop browser | No (emulator, labelled) | M-04 |
| Device protocol | Session start, frame alignment, scale, rates, latency, tracking loss, push hit-rate, comfort | Quest 3 | **Yes** | M-02, M-04, M-05, M-07 |
| Performance | Real-time factor, publish rate, serialisation cost, headset frame rate | CPU + Quest 3 | Partly | M-01, M-04 |
| Security | Malformed and oversized messages, unknown fields, hostile scenario text, origin and pairing checks | CPU | No | M-04, M-06 |
| Cross-platform | Full deterministic suite on Windows; replay tolerance | Windows | No | M-10 |

## 3. Determinism and replay

| Check | Expectation | Notes |
|---|---|---|
| Same spec, seed, model, policy, libraries, machine | Bitwise-identical final-state digest | A mismatch is a defect |
| Embodied run re-executed from its journal, same machine | Bitwise-identical | Requires step-latched inputs (ADR-0003) |
| Same run on a different OS or CPU | Outcome equal; trajectories within tolerance | Tolerance `TBD - needs measurement (M-10)` |
| Policy inference | Deterministic for fixed input | Single-threaded or fixed-order execution; verified in M-01 |
| Modified robot model (push-target shapes) with no proxy present | Identical to unmodified model | Proves the modification does not alter locomotion |

## 4. Contact-mapping calibration tests (M-05)

These define what the estimated force means. They run in simulation only and are repeated for every mapping version.

| Test | Setup | Pass condition |
|---|---|---|
| Force ceiling | Proxy target driven 0.2 m into a fixed wall and held | Sustained contact force ≤ `max_force_n` × (1 + tolerance); tolerance fixed after first calibration |
| Impact bound | Proxy at `max_target_speed_mps` strikes a free 0.74 kg test body | Delivered impulse ≤ predicted bound from proxy mass, speed and ceiling |
| Step response | Target jumps 0.05 m in free space | No sustained oscillation; settling time recorded |
| Rate limit | Target moved at 3× the speed limit | Proxy speed ≤ limit; `rate_limited` flagged |
| Teleport | Target jumps beyond `teleport_distance_m` across the robot | Proxy disengages; zero force spike; re-engages only outside bodies |
| Tracking loss | Samples stop mid-contact | Hold for `tracking_loss_hold_s`, then disengage, event recorded |
| Stale input | Samples delayed beyond `stale_input_s` | Not applied; event recorded |
| Stop | `estop` received mid-push | All proxies disengaged within one control step; run paused |
| Linearity | Slow press at several depths | Force vs depth matches stiffness until the ceiling |

## 5. First-demonstration protocol (gate for M-07)

Purpose: turn the demonstration into a measurement. The protocol is run in one sitting on a real Quest 3 and archived as a run bundle with its report. Numbers marked **[set after M-01/M-02/M-03]** are fixed in the spec before the protocol is run.

**Values fixed on 2026-11-28 (protocol `first-demo@1.0.0`, before its first run; implemented in `host/irsp/evaluation/protocol.py`, run with `uv run irsp protocol run --session <id> --device <file>`):** command 0.2 m/s; seeds 1000–1019; detector `microduck-default-v1` (confirm 0.1 s, recovery stable 0.5 s); block B pulse 0.2 s at 2.0 s ± 0.25 s uniform per seed (so seeds differ in gait phase), trials 8 s; magnitudes from the right 1, 3, 4, 5, 6, 8 N and from the left 1, 1.5, 2, 3, 4, 6 N, chosen from a pilot on seeds 0–59 (right: 1 N 0/40, 8 N 60/60; left: 1 N 0/40, 1.5 N 0/60, 6 N 60/60; pushes from the left knock the robot down at much lower force at this timing); block C at 4, 5, 6 N from the right; embodied contact-registration threshold 80 % per block (set after the first Quest session, M-02); "no force above the ceiling" means the 0.1 s rolling-mean contact force stays within the coupling ceiling + 5 % and every per-step peak within the ceiling + proxy-momentum bound (§4, E-1/E-2). Embodied blocks push a robot standing on the bench (command 0); scripted blocks walk. The report states this difference.

### 5.1 Fixed conditions

- Robot model and policy: the digests recorded in M-01. Policy origin: `upstream_pretrained`.
- Task: walk forward at a fixed command speed (0.2 m/s) on flat ground, friction 1.0 unless the block says otherwise.
- Fall and recovery: detector `microduck-default` — fallen when tilt > 40° or base height < 0.08 m, held for the confirm time; recovered when tilt < 25° and height > 0.09 m continuously for the stable time. Tilt and height thresholds are the upstream project's own stand-and-walk values (read from upstream; to be confirmed in M-01). Confirm and stable times 0.1 s and 0.5 s (M-03).
- Contact mapping: one version, calibrated per §4, recorded in every embodied run.
- Seeds: 1000–1019 (published above; disjoint from the pilot's seeds).

### 5.2 Blocks

| Block | What is run | Trials | What is reported |
|---|---|---|---|
| A. Nominal sanity | No disturbance, 20 s | 20 seeds | Falls (must be 0), velocity tracking error |
| B. Scripted force sweep | Lateral `force_pulse` at 2 s, 0.2 s duration, at 6 magnitudes per side spanning recover-always to fall-always (fixed above from a pilot), from right and from left | 20 seeds per magnitude and side | Fall rate with 95 % Wilson interval per magnitude; recovery-time median and quartiles; the fitted 50 %-fall force with interval |
| C. Scripted on low friction | Block B's middle three magnitudes at friction 0.4 | 20 seeds each | Same; shown beside block B |
| D. Embodied — hand | Operator performs 10 slow fingertip or palm pushes to the trunk side, robot reset between | 10 | Per push: contact registered (yes/no), peak and mean contact force (estimated), impulse (estimated), duration, outcome, recovery time, input age, tracking gaps, saturation and rate-limit flags |
| E. Embodied — controller | Same with a controller as a prod | 10 | Same |
| F. Captured push as test case | The strongest non-saturated push from D or E exported as a `force_profile` and replayed | 20 seeds | Fall rate with interval; row labelled replayed-embodied |
| G. Replay integrity | Every run from A–F re-executed | all | Count of bitwise matches (must be all) |
| H. Session quality | Whole headset session | — | Headset frame-rate distribution, snapshot and input rates, round-trip latency median and 95th percentile with clock uncertainty, disconnections |

### 5.3 Success measures

| Measure | Pass condition |
|---|---|
| Baseline is meaningful | Block A: 0 falls in 20 |
| Disturbance has a graded effect | Block B: fall rate is 0 at the lowest magnitude, 1 at the highest, and non-decreasing within interval overlap in between |
| Scripted repeatability | Block G: 100 % bitwise matches for scripted runs |
| Embodied re-executability | Block G: 100 % bitwise matches for embodied runs |
| Embodied input usable | Blocks D and E: contact-registration rate ≥ threshold **[set after M-02]**; no force above the ceiling in any run |
| Estimated forces are plausible | Embodied peak forces fall inside the range spanned by Block B, and outcomes are consistent with Block B's curve at comparable impulse (reported descriptively, with the caveat that open-loop pulses and contact pushes differ) |
| Transparency | Report contains tracking-gap and latency statistics, the estimated label on every embodied force, policy origin, and the list of caveats |
| Honesty check | A reviewer finds no statement on screen or in the report that exceeds proof level P5 |

### 5.4 What the protocol deliberately does not claim

- That the estimated contact force equals what a real duck-sized robot would feel from that hand motion.
- That fall rates transfer to the physical robot.
- That any policy was trained or improved.
- That 20 seeds per condition supports fine distinctions; the intervals show how coarse the estimate is.

## 6. Device record sheet (template; used in M-02, M-04, M-05, M-07)

```
Date (UTC):                     Operator:
Headset: Quest 3   OS version:           Browser version:
Host: OS / CPU / app revision (dirty?):
Connection: USB adb reverse | Wi-Fi TLS       Refresh rate set:
Checks (PASS / FAIL / NOT RUN + note):
  [ ] Immersive session starts
  [ ] Asymmetric calibration object appears at expected place and orientation
  [ ] 0.10 m reference cube measures 0.10 m
  [ ] Hands: joints received; update rate observed = __ Hz
  [ ] Controllers: poses received; rate = __ Hz
  [ ] Hands and controllers at once: behaviour =
  [ ] Tracking loss behaviour (hand out of view / occluded) =
  [ ] Round-trip latency median __ ms, p95 __ ms, clock uncertainty ± __ ms
  [ ] Headset frame rate: median __ fps, 1st percentile __ fps, session length __ min
  [ ] Disconnect / reconnect behaviour =
  [ ] Comfort notes (any discomfort, when) =
Run ids produced:
```

## 7. Negative tests that must exist before M-07

| Case | Expected |
|---|---|
| "Apply ten billion newtons" | Rejected with the robot's limit; nothing runs |
| Scenario with an unknown field or code-like content | Rejected at schema layer |
| Hand passes through the robot faster than the speed limit | Rate-limited, flagged, no force spike |
| Hand tracking lost mid-push | Proxy disengages after hold time; event logged; no invented force |
| Near miss | `near_miss` event; no force |
| Network drop mid-session | Proxies disengage; run journal remains valid; client shows disconnected |
| Host falls behind real time | Overrun counted and shown; no skipped steps |
| "Improve the policy" before M-18 | "Training is not available in this build" |
| Policy file digest differs from manifest | Run refused |
| Replay mismatch | Run marked `mismatch` and excluded from reports with reason |

## 8. Continuous integration

- **Local, always:** the two validators and the deterministic suite run with one command before any change is proposed for review.
- **Hosted CI (proposal, needs owner approval because it uses a third-party service):** the same commands on Linux and Windows runners on every change. CI results are early warning; they are not `TESTED_ON_WINDOWS` evidence for the owner's machine and can never cover device tests.
- **Artifacts kept per run:** test log, validator output, and for physics tests the run directories of any failing case.

## 9. What cannot be tested yet, and why

| Item | Blocker |
|---|---|
| Anything on Windows | No Windows machine in use (DEC-017) |
| Anything on the headset | Quest 3 not attached at planning time |
| Training | No GPU; M-17 |
| Local language model, local segmentation | No GPU; disk nearly full |
| Camera-based perception | Later milestones; browser camera access unverified on device |
