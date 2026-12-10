# Evidence — M-15 terrain, routes and places (photo → scenario)

```
Commands:    uv run pytest -q                                   (terrain limits, layout, refusal tests)
             scratchpad terrain sweep via irsp.evaluation.runs.run_batch (8 seeds x 16 s, velstand, 0.2 m/s)
             POST /api/places  (image body)                     (OpenAI vision, strict schema)
             POST /api/author  (route described in text)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12.3; mujoco 3.10.0; OpenAI gpt-5.4-mini
Date:        2026-11-22
Label(s):    TESTED_ON_LINUX. Place readings are ESTIMATED (model output). Not tested on Windows or Quest.
```

## What exists

- **Terrain and routes** (`host/irsp/sim/terrain.py`, schema `environment.terrain`). A route is a chain of segments: `flat`, `curb`, `stairs_up`, `stairs_down`, `ramp_up`, `ramp_down`, `ice`, `wet`.
  - Segments are laid out ahead of the robot along its start heading, as static boxes (ramps are tilted boxes) added to the MuJoCo world, plus friction patches.
  - Limits are scaled to a 25 cm robot: riser ≤ 3 cm, ramp ≤ 15°, route ≤ 4 m, and no descending below the floor. Values over a limit are **refused** with the limit stated. A Nemesis-size stair (17 cm) is refused with "limit 0.03".
  - New metrics: `progress_m` (forward progress along the start heading) and `route_completed` (reached the end of the last segment).
- **Places** (`host/irsp/authors/places.py`, `POST /api/places`, "Place photo" mode). OpenAI vision with a strict schema returns **ranges**, not point values: friction range, slope range, step count and riser range, slippery patches, a confidence and a scale note.
  - The friction range becomes per-seed randomisation (`ground_friction_mu_range`).
  - Geometry larger than the robot's limits is listed as **not testable at this scale**, not shrunk to fit.
  - The proposed scenario opens in the review screen with every photo-derived value highlighted as estimated. The user reviews it before anything runs.
- **Text author** knows terrain: the draft schema includes route segments, and the compiler checks them like any other value.

## Observed: what velstand can cross (measured)

| Route | Route completed | Knocked down | Median progress |
|---|---|---|---|
| flat 0.6 m (reference) | 8/8 | 0/8 | 1.26 m |
| curb 1 mm | 8/8 | 0/8 | 1.10 m |
| curb 2 mm | **0/8** | 0/8 | 0.39 m |
| curb 5 mm | 0/8 | 0/8 | 0.38 m |
| curb 10 mm | 0/8 | 0/8 | 0.37 m |
| ramp up 3° | 5/8 | 0/8 | 0.91 m |
| ramp up 5° | 0/8 | 0/8 | 0.78 m |
| ramp up 8° | 0/8 | 0/8 | 0.46 m |

The robot **stalls at edges of 2 mm or more without falling**. Terrain attacks on this policy therefore mostly measure getting stuck, which is why `route_completed` exists.

What the follow-up measurements narrowed down (10 s walk, seed 0):
- **Foot clearance on flat ground.** The sole mesh centre is at 3.4–3.7 mm in stance, a median of 5.9 mm, and a peak of 14–16 mm. So the swing foot does lift about 11 mm at its peak, but spends most of the stride within a few millimetres of the floor.
- **Contacts at the 2 mm curb are only feet against the curb box** (156 and 143 contact-steps out of 500); no shin, hip or trunk geom touches it.
- **The robot climbs a 3° ramp to 26 mm (5/8 complete) but cannot step onto a 2 mm edge.** So it is the vertical edge (toe stub), not the height.
- **The checkpoint's own training config** (`bundles/velstand/0045i2si_2749/wandb_config.yaml`) used a terrain generator with no curriculum, difficulty 0–1. It had pyramid stairs with steps of 0–1.5 cm, a random grid with cells of 0–1 cm, slopes of 1.7°–5.7°, and flat ground. The policy therefore saw ascending edges far larger than 2 mm in training.

Remaining candidates (UNVERIFIED):
- **Simulator differences.** Training used MuJoCo Warp and its mesh–box collision; we use MuJoCo C 3.10.0.
- **Robot variant.** We evaluate with `robot_groundcontact_backlash.xml` from the upstream checkout `0daab160`. Training at `3750776` uses the all-collisions backlash robot, with condim 1 on every non-foot geom.
- **Gait speed.** Our sim under-tracks the speed command (M-01), so the robot shuffles at about 0.08 m/s.

Until this is resolved, terrain results are reported as measurements of this simulation setup, not as claims about the policy.

## Observed: places

A synthetic MuJoCo render was used: a tiled floor, a wet-looking disc and two blocks 18 cm and 36 cm high. **No real photograph has been tested.**
- The reading came back `valid`: "indoor empty simulated platform or stage area", confidence medium, friction 0.7–0.95, slope 0–1°, **0 steps**, one "slippery patch" with friction 0.7–0.95, and a scale note saying the size could not be judged.
- The scenario built from it had ground μ 0.825 with a per-seed friction range of 0.7–0.95, plus a mild ice patch.
- **The model missed both blocks**, so they did not appear as not testable. This is why the review screen is mandatory and photo values are labelled estimated. Reading quality on real photos is UNVERIFIED.

## Limits

- No segmentation model. Step and ramp counts come from the vision model alone, as above.
- Terrain is static boxes. There is no heightfield, deformable or loose ground.
