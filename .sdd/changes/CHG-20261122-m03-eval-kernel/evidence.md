# Evidence — M-03 evaluation kernel, first vertical slice

```
Requirement(s): REQ-PHY-001..013 (partial), REQ-EVL-001..007, REQ-EVL-009 (partial), REQ-SCN (validation layers), REQ-RBT-001..010
Code:        host/irsp/{contracts,scenario,cli}.py, robots/microduck.py, sim/runtime.py, evaluation/{detector,runs,report}.py
Commands:    uv run pytest -q                                   -> 24 passed
             uv run irsp eval run scenarios/examples/<name>.json --seeds N --replay-check
             uv run irsp eval margin scenarios/examples/side-push.json --param /perturbations/0/magnitude_n --values 2,3,4,5,6,8,10,12,15 --seeds 16
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U (14 threads), no GPU; Python 3.12.3; mujoco 3.10.0; onnxruntime 1.24.4; BAM 1.0.1
Revision:    not a git repository
Date:        2026-11-22
Label(s):    TESTED_ON_LINUX
Proof level: P4 (repeatable evaluation) for scripted disturbances
```

## What exists

`irsp scenario check`, `irsp eval run` (parallel seeds on worker processes, run directories, optional replay check of every run, report), `irsp eval replay`, `irsp eval margin` (fall rate across values of one parameter), `irsp assets verify|manifest`. Operations implemented: force pulse (world or start-heading frame), friction (feet, as in training), payload (mass, centre of mass and inertia), gravity and slope (as gravity tilt, like Nemesis), command change, sensor noise and bias per observation channel, motor strength (torque scale after the actuator model), action latency. Detector: knocked down (criteria held 0.1 s), got up, time down, upright at end, recovery time after a disturbance.

## Acceptance (MILESTONES.md M-03)

| Check | Observed | Result |
|---|---|---|
| C-1 nominal: 0 falls in 20 seeds × 20 s | 0/20 knocked down, 20/20 upright at end, median max tilt 3.5° | **PASS** |
| C-2 scripted pulse applied exactly; impulse = magnitude × duration | journal: force norm 3.0 N, 40 physics steps, impulse 0.600 N·s (integration test) | **PASS** |
| C-3 detector agrees with ≥ 10 hand-labelled runs | synthetic-trace unit tests only | **NOT RUN** |
| C-4 same-machine replay is bitwise | every run of five scenarios re-executed: 20/20 + 16/16 ×5 bitwise | **PASS** |
| C-5 same spec + seed → same result; seeds vary only declared randomisation | unit test | **PASS** |
| C-6 out-of-bounds rejected with path, value, limit; nothing simulated | 500 N → rejected (limit 15 N; impulse limit 3 N·s); unknown field / code-like content → schema rejection | **PASS** |
| C-7 aborted run still leaves a valid manifest | code path exists (status error / abort_reason); not exercised by a test | **NOT RUN** |
| C-8 report recomputable by an independent script | report built only from manifests; independent recomputation not written | **NOT RUN** |

## Measured results (16 seeds unless stated; random initial heading; push start jitter ±0.5 s)

| Scenario | Knocked down | Upright at end | Wall time |
|---|---|---|---|
| Nominal walk 0.2 m/s, 20 s (20 seeds) | 0/20 | 20/20 | 4.9 s |
| Side push 3 N × 0.2 s (start-heading frame) | 0/16 | 16/16 | 2.9 s |
| Slippery floor μ 0.3 + 2 N push | 0/16 | 16/16 | 2.9 s |
| 0.2 kg backpack | 0/16 | 16/16 | 3.7 s |
| Motors 60 %, gyro noise σ 0.1, 40 ms latency | 16/16 | 12/16 | 4.0 s |

Margin scan, side push 0.2 s: 2 N 0/16 · 3 N 0/16 · 4 N 4/16 · **5 N 10/16 (first ≥ 50 %)** · 6 N 15/16 · ≥ 8 N 16/16; upright at end 15–16/16 at every force. 144 rollouts in 26 s.

## Findings

1. **Push direction definition matters a lot near the threshold.** A sideways push makes Microduck yaw ≈ 50° during a 0.2 s push (≈ 170° overall). A force that follows the heading during the push (as the M-01 spike did) knocks it down at 3 N; a force frozen at the start heading (our schema and Nemesis's definition) does not until 4–5 N. The M-01 sweep therefore reported heading-following pushes; the kernel's figures above supersede it for envelope purposes.
2. The foot contact-priority change (to apply friction the way training does) is verified bitwise-identical when friction is unchanged.
3. The robot is robust to the slippery floor, backpack and light pushes; the degraded-robot scenario knocks it down every time but it gets up in 75 % of trials.

## Not done in this slice (planned)

Nemesis-equivalent robustness score; ice patch (spatial friction), joint friction (needs the actuator model's friction budget), IMU orientation bias, per-joint encoder offsets; journal-line schemas (SCHEMA_BACKLOG #4); locked suites; C-3, C-7, C-8 above; margin results written as replayable runs.
