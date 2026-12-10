# Product vision — Immersive AI Robotics Simulation Platform

**Status:** Discovery synthesis / owner intent. Not a finalized PRD or approved architecture. **Owner:** project creator. **Audience:** robotics researchers, robotics developers, engineers; exploratory creators/educators are possible later audiences. **Product horizon:** hackathon showcase -> research/developer tooling -> possible startup. **Hardware:** Meta Quest 3 + Windows RTX 4070. **First robot:** simulated Pollen Robotics Microduck.

## One sentence

A spatial, natural-language-driven physics laboratory in which a human can generate robot test scenarios, enter them in VR or MR, physically interact with simulated robots and objects, quantify failures, and eventually use their interaction data and real reinforcement learning to improve robot behavior.

## Problem to solve

Robot evaluation and sim-to-real experimentation often require expert authoring of scenes, physics parameters, control scripts, and test harnesses. A typical evaluation viewer makes the human an observer or a mouse operator. A natural-language agent can describe a test, but it cannot always convey the specifics of a physical demonstration. Human physical intuition—where to push, how to destabilize, how to grasp or manipulate an object—is difficult to express as precise force vectors and contact timings.

This project proposes combining:
- **Language as the authoring interface**: say/type what should exist, change, fail, or be tested.
- **XR as the interaction surface**: physically step into the generated simulation, manipulate the robot and environment with tracked hands/controllers/props.
- **Physics as the source of truth**: MuJoCo or compatible dynamics calculate outcomes; visuals are not scripted substitutes.
- **Evaluation as a research artifact**: reproducible seeds, saved scenarios, policy versions, trajectories and metrics.
- **Embodied data as a future output**: recorded head and hand pose, object/contact trajectories and synchronized video can later inform demonstrations for learning/teleoperation, subject to retargeting limitations.
- **Learning as a later loop**: train/fine-tune a policy on failures and compare it against held-out and regression evaluations.

## What the user explicitly wants

1. A physics playground and AI-generated simulation by an agent, created using natural language.
2. Enter and interact with that simulation in Meta Quest; enable MR only when requested.
3. Hand and controller interaction; real objects may become virtual counterparts, including a real held ball confirmed using another hand.
4. Voice-driven object creation: e.g., "make a ball in my hand", with manipulable properties and contact behavior.
5. Core demo: physically push/hit a simulated robot with the hand/controller and observe the robot's real physics response.
6. Nemesis-style robot stress testing from natural language, including scenarios and external perturbations, robust evaluation and eventually training.
7. Incorporate the main concepts demonstrated by Nemesis: adversarial modes, scenario generation from photos, regression gates, readiness reports, autonomy, interactive playgrounds, and RL training.
8. Incorporate ControlAnything-style concepts: XR object selection, generated interactive controls for objects/devices, physical-world-to-virtual-world mappings, gestures, video/head/hand-pose capture.
9. Capture human hand pose and head/face orientation over time to help train other robots later (explicitly distinguish head orientation from facial-expression capture).
10. Build a compelling hackathon experience with a credible path toward a serious tool researchers and robotics developers would use.

## Two high-priority user journeys

### A. Describe -> enter -> challenge -> evaluate (initial target)

1. Researcher connects Quest 3 to their Windows host and loads a known Microduck policy, model, and default physics environment.
2. Researcher says or types, "Make the floor slippery, let Microduck walk, and test side pushes."
3. The agent proposes a typed, **validated** physics scenario. It shows user-friendly semantics and explicit numeric parameters (friction, duration, push direction/magnitude or bounded defaults). The user may inspect/confirm before execution.
4. Researcher enters VR, sees Microduck's physically simulated state, and pushes it with tracked hand or controller. The VR input becomes a **bounded, documented perturbation** rather than an animation.
5. Robot responds and may fall, recover, or continue walking; the simulation logs scene seed, robot/policy versions, tracking quality, contact and state changes.
6. Researcher replays, repeats controlled tests and sees failure/recovery metrics. It is clear where force/magnitude was estimated instead of measured.
7. The same trial can later feed a training scenario or failure corpus; this later step is optional and must not be called "completed training" early.

### B. Generate -> manipulate -> capture -> repurpose (platform expansion)

1. User requests a scene/object in language: "Put a light ball in my right palm and place Microduck in a low-gravity test room."
2. Agent creates a validated object/scene specification (geometry, mass, friction, collision settings); VR shows it. User can grab, move and throw it.
3. User can choose to show an actual physical ball in passthrough, select or confirm it with the opposite hand, and map it to a virtual object; this requires real-object identification/tracking research, and is not assumed to work with Quest hands alone.
4. The system records tracked human motion, derived virtual contacts and outcomes with timestamped coordinate systems and privacy controls. A research user can export an annotated dataset.
5. Future tools may retarget demonstrations to a robot embodiment, but a raw human hand track is **not** itself a robot action policy.

## Distinctiveness — independent product narrative

**A robot evaluation laboratory you can physically enter.** The researcher participates as a testing agent and can combine reproducible scripted attacks with physically demonstrated ones, all in one authoritative simulation and one evidence trail. Language makes test configuration accessible; XR gives an embodied interface; physics and measurement make it useful to engineers. A future differentiator is promoting physical human demonstration to structured test cases and, with appropriate retargeting, learning data.

Not sufficient as a value proposition: "Nemesis but in VR" or "ControlAnything plus MuJoCo." That framing is useful internal inspiration but not outward-facing product identity.

## Product boundaries

- This is **simulated robotics first**, with physical robot connections a future, high-safety-risk extension.
- Not a general "any imaginable world instantly" promise. Use safe constraints on supported primitives and verified robot/scenario adapters.
- Not a promise of calibrated force sensing from hand tracking: Quest motion tracking alone provides pose estimates, not direct Newton force measurement.
- Not a promise of instant RL retraining: early evaluation is real; future training must be real, logged, tested, and gated.
- Not an autonomous actuator execution system without permission gates.
- Do not make a passive video/avatar demo seem like reproducible scientific simulation.

## Primary product success dimensions

- **Credible physics:** same inputs -> repeatable outcomes within documented tolerances; model and policy provenance known.
- **Embodied fidelity:** input latency, tracking dropout, contact mapping and object alignment measured and visible where relevant.
- **Scientific usefulness:** run/replay/export scenarios with explicit parameters, repeat across seeds/policies, robust outcome metrics.
- **Agent reliability:** no unvalidated free-form agent code executed; scenario generation constrained by type schemas and safety bounds.
- **Accessibility and delight:** researchers can quickly explore meaningful perturbations through language and tactile-feeling interaction without a desktop scene editor.
- **Development pragmatism:** native Windows-first, incremental, no made-up integrations or fake RL.

## User roles

- **Researcher:** explores failure mechanisms and compares policies with data.
- **Robot developer:** imports supported robot/policy adapters and tests changes before deployment.
- **Demo operator:** runs carefully evidenced, preconfigured scenarios with optional live modifications.
- **Platform maintainer:** approves connectors, model imports, privacy permissions and experimental features.

## Open—not a reason to stop planning

Final product name, exact XR rendering framework, agent/model provider, speech approach, scene-authoring DSL, native Windows Microduck training compatibility, quantitative hand-contact calibration, robot-adapter API, data retention defaults, business model and additional robot types. Choose reversible engineering defaults as recommendations, then verify systematically.
