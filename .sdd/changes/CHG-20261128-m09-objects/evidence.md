# Evidence: M-09 object workspace on the live bench

```
Commands:    uv run pytest -q                        (81 passed; 5 in tests/unit/test_objects.py)
             npm run build (client/)                 (clean)
             headless Chrome + IWER emulator over CDP (BALL pad, objects drawn in VR, desktop propose/reject/accept)
             replay_session on the 2026-11-28 Quest session (mapping 1.0.0): still identical (91,433 steps)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12; mujoco 3.10.0
Date:        2026-11-28
Labels:      TESTED_ON_LINUX (host logic, synthetic XR samples); emulator MOCK; NOT RUN on the Quest.
             Object-to-robot forces ESTIMATED (method solver_contact_force).
```

## What exists

| Piece | Where |
|---|---|
| Object slots in the live-bench model, added only for contact mappings with a `grasp` block (≥ 1.2.0); older sessions rebuild their exact model | `host/irsp/interaction/objects.py`, `robots/microduck.py` |
| Spawn, despawn and canonical parking (every changed model field restored), overlap check on a scratch copy, force-limited grasp, release, impact accounting | `ObjectBank` |
| Proposals → explicit accept → journalled operations; in-hand spawn with retry and expiry; pinch/grip latch per control step; release limits; impact records | `host/irsp/interaction/object_control.py` |
| Offline object author (templates; no model, no network) | `host/irsp/authors/objects.py` |
| Contact mapping `bench-push@1.2.0` (grasp: k 200 N/m, c 6 N·s/m, ceiling 5 N) and limits `bench-objects@1.0.0` | `bench_push.contact-mapping.json`, `OBJECT_LIMITS` |
| Client: objects drawn from host snapshots; desktop **Objects** step (propose → numeric review → Accept); VR pads **BALL** / **CLEAR**; pinch detection with hysteresis; panel lines | `viewer.ts`, `sandbox.ts`, `xr.ts`, `index.html` |

## Observed

`tests/unit/test_objects.py`, using the live-bench session with synthetic XR samples:

- **Offline author:** "a ball in my right hand", "a red 200 g box 20 cm in front of the robot", "make the ball heavier", "remove everything" and "delete the ball" become the expected operations. Code-like text becomes `none`. Names are not reused (ball-2).
- **Bounds:** a 0.5 m sphere, 1 kg, a box with one size, an unknown field and friction 0.01 are each **rejected with the limit named**; nothing is clamped. A 2 kg box proposed on the desktop page showed "mass_kg = 2.0 is outside 0.005-0.3 kg" and offered no Accept.
- **Spawn, grab, lift, throw, impact:**
  - a 100 g ball settles on the bench (z = 3.0 cm);
  - a controller grip on it forms a grasp;
  - lifting 10 cm keeps the grasp force at or below 5 N on every step, and the ball follows;
  - a swing toward the robot releases it at the proxy's velocity (≤ 3 m/s; "throw limited" set, because the swing entered the 1 m/s zone near the robot);
  - the ball hits the right upper leg: impact record peak ≈ 5.5 N, impulse 0.12 N·s, `ESTIMATED`, `solver_contact_force`;
  - **the session re-executes bit for bit.**
- **In hand:** with no hand tracked the request waits ("Right hand not tracked — hold it in view and try again"). Once a tracked hand arrives, the ball spawns at the palm, held by the hand-tip proxy, and stays held until a pinch cycle releases it.
- **Limits:**
  - a box placed inside the robot is refused ("overlaps …");
  - a fourth box is refused (3 box slots);
  - a 300 g ball swung fast is **release-refused** (kinetic energy above 0.5 J) and stays held.
- **Emulator (MOCK):** the BALL pad spawns a ball, which is drawn in VR, and the panel shows the object line. The desktop proposal → accept flow places a red 200 g box in front of the robot.
- **Not shown in the emulator:** a hand-held throw. At the headless browser's 1–8 frames per second, the emulated controller lags the host proxy by several centimetres, and the scripted grab reported "nothing in reach". The host logic above is unit-tested. The throw on the device is on the session sheet (§4b).

## Defects found and fixed on the way

1. **Centre-of-mass offset (MjSpec quirk).** A body with `explicitinertial` and no `ipos` gets `ipos = pos`, so every object slot had its centre of mass 5 m from its shape and spun about that point. Impacts looked like zero force while the ball bounced. Object slots now set `ipos = 0`.
   - The proxies have the same quirk (3.9 m), but they slide and never rotate, so their dynamics don't depend on it. They are left unchanged so every recorded session keeps its model. This is noted in `proxies.py`.
2. **Collision filter.** MuJoCo keeps a per-body broadphase filter (`body_contype` / `body_conaffinity`), and a geom whose bits were enabled at runtime was still filtered out (the ball fell through the bench). Spawn and park now set both levels.
3. **Replay divergence.** The first overlap check ran kinematics on the live data before the policy read its observations, which replay never does. The check now runs on a scratch copy and leaves the live state untouched.

## Not done, not claimed

- **On the device:** nothing here has run on the Quest yet (sheet §4b).
- **REQ-OBJ-008:** the two-hand confirm gesture is DEFERRED. The bench pads and the desktop Accept button are the confirmations.
- **REQ-OBJ-009:** implements (a stick held by a controller) are DEFERRED.
- **Voice and model author:** spawning objects by voice in VR, and a model-based object author, are not built; templates only.
- **Scripted scenarios:** objects in evaluation runs (`environment.objects`) are not executed by the runtime yet.
- **REQ-OBJ-007:** `contact_sustain` per step is not journalled. Impact records and the `contact_begin` / `contact_end` events are.
