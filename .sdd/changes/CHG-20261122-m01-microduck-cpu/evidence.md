# Evidence — M-01 spike: Microduck walks under its real policy in CPU MuJoCo

```
Requirement(s): M-01 acceptance A-1..A-7 (docs/planning/MILESTONES.md §4); REQ-RBT-001..010 (first evidence)
Commands:   uv sync --python 3.12
            uv run python scripts/fetch_assets.py --training
            uv run python spikes/m01_microduck_cpu/run_m01.py      (wall 21.9 s)
            + two inline probes (velocity tracking sweep; get-up after push), reproduced in the notes below
Environment: Ubuntu 24.04 (kernel 7.0.0-43), Intel Core Ultra 5 225U, 14 threads, no discrete GPU;
             Python 3.12.3; mujoco 3.10.0; onnxruntime 1.24.4; numpy 2.4.1; better-actuator-models 1.0.1 @ 62bd8ce
Revision:   not a git repository (no commit to cite)
Date:       2026-11-22
Raw output: spikes/m01_microduck_cpu/results/m01_results.json
Label(s):   TESTED_ON_LINUX
Proof level: P2 (policy-driven dynamics) — no clients, no embodied input, no evaluation kernel yet
```

## Assets (fetched at pinned revisions, SHA-256 verified; not committed)

| Asset | Source @ revision | sha256 | Licence (read directly) |
|---|---|---|---|
| Robot MJCF + 54 STL meshes | `pollen-robotics/microduck_rl` @ `0daab16` | (git) | MJCF/code Apache-2.0; **STL CC BY-NC-SA 4.0** (`LICENSE-MODELS.md`) |
| `velstand.onnx` (current) | `pollen-robotics/microduck-policies` @ `236d1835` | `ce894d30…` | apache-2.0 (model card front matter) |
| `alpha_walking.onnx` | same | `e36332d3…` | apache-2.0 |
| `velstand.onnx` (older export, matches training checkpoint) | same repo @ `665ae4eb` | `2fc7f8ee…` | apache-2.0 |
| Training checkpoint `velstand/0045i2si_2749` (actor, critic, normalisers, optimiser) | `pollen-robotics/microduck-training` @ `64d28ce0` | `2c185f1e…` | Apache-2.0 code repo; bundle public |
| BAM actuator model | `Rhoban/bam` @ `62bd8ce` (via uv) | (git) | Apache-2.0 (`LICENSE`, `pyproject.toml`) |

## Acceptance results

| Check | Criterion | Observed | Result |
|---|---|---|---|
| A-1 | Loads unmodified; 14 actuated joints + floating base; mass within 5 % of 0.737 kg | 14 actuated joints (+14 passive backlash joints in the backlash variant), 0.7372 kg, dt 0.005 s, keyframes INIT/STAND/SIT/FOLD | **PASS** |
| A-2 | Walks forward 20 s under the policy with forward command, no fall (tilt > 40° or z < 0.08 m) | All three policies walk 20 s at command vx 0.2 m/s on `scene_backlash.xml`, max tilt ≤ 4°, no fall; steady forward speed 0.081–0.085 m/s | **PASS** (speed under-tracks; see finding 2) |
| A-3 | Independent adapter matches upstream script within 1e-5 for 500 steps from the same state | max |action diff| 3.9e-7; max |obs diff| 3.9e-7; our scene builder and upstream's give bitwise-identical 250-step rollouts | **PASS** |
| A-4 | Identical runs → identical final-state digest | identical across two separate processes (20 s walk with a 3 N pulse) | **PASS** |
| A-5 | Real-time factor ≥ 1 | ≈ 40× single core with BAM actuators (≈ 95× native actuators); 320 six-second rollouts in 14.5 s on 12 workers (22/s) | **PASS** |
| A-6 | Licences of every fetched file class recorded from the licence text | table above | **PASS** |
| A-7 | Effect of the actuator model recorded | Native position actuators walk ≈ 30 % faster (0.100–0.110 vs 0.081–0.085 m/s): behaviour depends on the actuator model; BAM is the training configuration | **PASS** |

**Go decision for M-03: GO.** The robot simulation the whole parity plan depends on works on this CPU, fast enough for Nemesis-scale batch evaluation (a 52-scenario × 16-seed suite ≈ 40 s at the measured rate).

## Findings that change the plan

1. **The evaluation model must be the backlash variant (`scene_backlash.xml`).** The walking policies were trained on `…-Rough-Backlash-…`. On the plain `scene.xml` that upstream's inference script loads by default, velstand does not walk at a 0.2 m/s command (it stands); at 0.4 m/s it walks. On the backlash variant it walks at 0.2.
2. **Velocity tracking (backlash variant, BAM, steady state over the last 6 s of 12 s):** forward 0.1 → 0, 0.2 → 0.08, 0.3 → 0.12–0.13, 0.4 → 0.15–0.19 m/s; lateral 0.15 → 0, 0.3 → ≈ 0.06; yaw-in-place 1.0 rad/s → +0.48 (current velstand), +0.995 (older 665ae4eb export), +0.65 (alpha_walking). Small commands are a stand-still deadband. **The yaw figures match upstream's own published sim benchmark** (`docs/velstand_policy.md`: v7 = current velstand +0.48; Hub v8 = 665ae4eb +0.96), which is independent confirmation that this setup reproduces their environment. Forward speed under-tracking is not covered by their table → open item.
3. **Push sweep — SUPERSEDED for envelope purposes by M-03 (see CHG-20261122-m03-eval-kernel, finding 1): this sweep used a force that follows the robot's heading during the push, which hits harder than the start-heading definition. Original text:** (velstand, walking at 0.2 m/s, horizontal force at trunk CoM perpendicular to heading, 0.2 s, 16 seeds varying initial yaw and gait phase):** falls begin at 2 N (0.4 N·s); ≈ 50–75 % at 3 N; ≈ 90–100 % at ≥ 4 N. The Microduck push envelope is a few newtons (Nemesis Go1: ±150 N).
4. **The policy gets back up.** After pushes of 3–10 N, 28 of 29 knocked-down trials stood up again, median 0.46–1.13 s after the fall; 31/32 were upright 14 s later. For Nemesis's robots a fall is terminal; for Microduck the report must distinguish **knocked down** (and for how long) from **upright at end** — upstream's own bench reports "up at end". Our detector's confirm time (REQ-EVL-001) and recovery definitions must be set with this in mind (M-03).
5. **Body collisions exist in the evaluation variant.** `scene.xml` and `scene_backlash.xml` have collision geoms on trunk, hips, legs and head (`jaw_soft`), not only feet; `scene_walk.xml` is the feet-only variant. Whether those geoms collide with an added proxy body depends on their contact bits (to check in M-05/M-23), so ADR-0005's "push-target shapes" may not be needed.

## Not run / open

- Upstream's own bench script (`scripts/velstand_bench.py`) was not run (needs mjlab); the forward-tracking comparison remains open.
- Training-time details not mirrored at inference: observation noise, per-env voltage randomisation (6.5–8.2 V; we use 7.4 V), rough terrain. Inference matches upstream's inference script, not the training environment exactly.
- Windows: not run (M-10).
