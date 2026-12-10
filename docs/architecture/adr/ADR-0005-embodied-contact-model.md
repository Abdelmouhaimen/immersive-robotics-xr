# ADR-0005 — Embodied push: a force-limited, virtual-coupled proxy inside the authoritative simulation

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval. Parameter values are placeholders until M-05 calibration.
- **Date:** 2026-11-11
- **Resolves:** ARCH-004 — how a tracked hand or controller becomes a physical disturbance.

## The problem in one paragraph

A headset reports where the hand is. It does not report how hard the hand pushes: there is nothing to push against. Any force that reaches the simulated robot is therefore produced by a **model**, and the choice of model decides whether the result is physically coherent, bounded, reproducible and honestly describable. The robot here is small — the upstream Microduck model totals about 0.74 kg and stands about 25 cm tall (read from the upstream MJCF and README, not yet loaded in MuJoCo) — so its weight is about 7 N. A hand moving at ordinary speed, treated as an immovable object, would hit it with forces hundreds of times larger than anything it was trained for.

## Decision

Use **virtual coupling**, a standard technique from haptic rendering:

1. For each active input source (a palm, a fingertip, a controller tip) the simulation contains a **proxy**: an ordinary dynamic rigid body with a small mass and a simple collision shape, with gravity compensated.
2. Each step, a spring-damper pulls the proxy toward the tracked target pose. The pulling force is **clamped to `max_force_n`**.
3. The proxy collides with the robot and objects through MuJoCo's normal contact solver. Whatever force reaches the robot is computed by the solver from that contact.
4. The host reads the solver's contact force each step and logs it as the applied disturbance, labelled **`ESTIMATED`**, together with the contact mapping id and version (`contact-mapping.schema.json`).

Because the proxy is driven by a clamped force and has small mass, the sustained force it can transmit is bounded by `max_force_n`, and the momentum it can deliver in a collision is bounded by its mass times its speed, which is itself bounded by `max_target_speed_mps`. Both bounds are stated in the mapping and tested.

### Guard rails (all logged as interaction events)

| Condition | Behaviour |
|---|---|
| Target moves faster than `max_target_speed_mps` | Target is rate-limited; event `rate_limited`. The UI shows that the push was limited. |
| Target jumps more than `teleport_distance_m` between samples (tracking glitch, re-acquisition) | Proxy disengages (stops colliding), then re-engages only when it is outside all bodies. Event `disengaged_teleport`. |
| Tracking lost | Proxy holds for `tracking_loss_hold_s`, then disengages. Event `disengaged_tracking_lost`. |
| Input older than `stale_input_s` | Not applied. Event `disengaged_stale_input`. |
| Coupling force at its ceiling | Event `saturated`; the UI shows the gap between the real hand and the proxy. |
| Emergency stop | All proxies disengage immediately and the run pauses. |

### What the user sees

The real tracked hand or controller is drawn where it is. The proxy is drawn where the simulation has it. When the robot resists, the two separate, and a line between them plus a small force readout ("≈ 2.1 N, estimated") shows what the model is doing. This is the explicit contact-model debugging view required by capability XR-18.

### The robot must have something to touch

The upstream walking model (`robot_walk.xml`) has collision geometry **only on the feet**; trunk and head contacts are stripped (read from upstream). A proxy would pass straight through the body. Therefore:

- Add **push-target collision shapes** to the trunk and head as a documented local modification (`RobotModel.local_modifications`), using a **dedicated collision bit** so they collide only with proxies and spawned objects — not with the floor and not with the robot itself.
- Required regression (M-05 gate): with no proxy and no object present, a run on the modified model is **step-for-step identical** to the same run on the unmodified model. This demonstrates that the modification cannot have changed how the policy walks.
- What happens after a fall (body touching the floor) is determined by whichever upstream variant is used (`robot_groundcontact.xml` adds body-floor contacts). Which variant each policy was trained on is recorded in the manifest and settled in M-01.

### Turning a demonstrated push into a test case

The logged force time series of an embodied push can be exported as a `force_profile` perturbation (`perturbation.schema.json`). Replayed open-loop, it applies the same forces at the same body point to any policy and any seed. This is the product's distinctive step: **a push you performed by hand becomes a named, repeatable test**. Limits, stated in the spec: an open-loop replay applies the recorded force regardless of how the robot now moves, so it is "the same force history", not "the same person pushing again".

## Initial parameter envelope (placeholders, to be calibrated)

| Parameter | Starting value | Reasoning |
|---|---|---|
| `max_force_n` | 5 N | About 0.7× robot weight; enough to topple, far below damaging magnitudes. |
| Proxy mass | 0.05 kg | Small relative to 0.74 kg so that impact momentum is modest. |
| `max_target_speed_mps` | 1.0 m/s | Impact momentum ≤ 0.05 N·s per proxy; compare upstream training pushes, which set base velocity up to 0.3 m/s (≈ 0.22 N·s on 0.74 kg). |
| Stiffness / damping | chosen for near-critical damping of the free proxy | Avoids oscillation; verified in calibration. |

These are engineering starting points, not approved values. Each change produces a new mapping version.

## Alternatives considered

| Option | Why not |
|---|---|
| **Kinematic (mocap) collider** moved directly to the hand pose | Unbounded: an immovable object at hand speed. MuJoCo's documentation also notes that direct mocap contact lacks the relative-velocity term and recommends coupling a regular body to the mocap body instead. |
| **Mocap body + weld constraint + regular body** (the pattern MuJoCo documents) | Same idea as this decision, with force shaped by solver softness parameters instead of an explicit ceiling. Kept as an implementation variant if explicit force application proves less stable; the ceiling must remain testable either way. |
| **Velocity-to-impulse formula** (impulse = effective mass × hand speed on overlap) | No contact geometry, an arbitrary "effective mass", and discontinuous on/off behaviour. Useful only as a labelled fallback for a client without usable proxies. |
| **Triggering a scripted push on touch** | Simple and repeatable, but the push no longer depends on how the user moved. Acceptable as a separate, clearly named mode ("tap to fire the scripted push"), not as the embodied push. |
| **Client-side physics for the hand** | Violates single authority (ADR-0003). |

## What may and may not be claimed

- May: "The simulator applied a contact force peaking at about X N (estimated, mapping `<id>@<version>`), and the robot recovered in Y s."
- May not: "The user pushed with X N", "measured force", or any comparison to a real-world shove of a given strength.

## Verification (M-05)

1. **Ceiling test:** proxy target driven deep into a fixed wall; sustained contact force never exceeds `max_force_n` beyond a stated tolerance.
2. **Momentum test:** proxy at `max_target_speed_mps` hits a free test mass; delivered impulse within the predicted bound.
3. **Guard-rail tests:** synthetic teleport, tracking-loss and stale-input sequences produce the specified events and no force spike.
4. **Identity test:** modified vs unmodified robot model identical with no proxy present.
5. **Repeatability:** a recorded input stream re-executed gives the same result (ADR-0008).
6. **On device:** hand and controller pushes on a real Quest 3 with tracking gaps and input age reported.
