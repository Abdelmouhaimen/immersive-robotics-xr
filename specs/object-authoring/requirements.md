# Object authoring — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `OBJ` · **Owner role:** interaction engineer (host physics + XR client) · **Milestones:** M-09 · **Capabilities covered:** SIM-03, XR-05, XR-06, XR-07, ROB-18
**Related:** ADR-0003 (step latching), ADR-0005 (contact model), ADR-0006 (scenario language), ADR-0008 (replay) · `specs/scenario-engine/scenario.schema.json` (`ObjectSpec`), `specs/api-contracts/interaction-event.schema.json`, `contact-mapping.schema.json`, `xr-input-sample.schema.json` · `specs/xr-interactions/requirements.md` · `docs/validation/EVIDENCE_RULES.md` · `docs/architecture/CONVENTIONS.md`

**Standing rule for this module.** An object is a body in the host's single MuJoCo model. A headset reports where a hand is, not how hard it holds or throws. Every grip force, launch velocity and impact force here is produced by a model inside the simulation; forces are labelled `ESTIMATED` and never "measured". Numeric limits quoted from ADR-0005 (5 N ceiling, 1.0 m/s target speed) are placeholders until calibration in M-05 and M-09. Objects exist only as typed `ObjectSpec` data; no object carries a mesh, a script or a file path.

**Platform facts, unverified on device** (documentation read 2026-11-11): hand joints update at about 30 Hz by default; WebXR gives no tracking-confidence value, only joint poses that may be null and an `emulatedPosition` flag; pinch is derived by the client from thumb-tip and index-tip joint distance (no platform pinch event is relied on). M-02 and M-05 record what is observed; hand-tracking behaviour for grasp and throw is first observed in M-09.

## Scope
- **In scope:** the object vocabulary and its bounds; creation, editing and removal through the scenario compiler; spawn in a tracked palm or at a stated place; grasp, release and throw through the proxy; object-to-robot impact events; hand and controller gestures for objects; a controller-held implement; object limits; exact re-execution of an object session.
- **Out of scope:** the compiler, schema and bounds machinery themselves (`specs/scenario-engine`); proxies, coupling and guard rails for pushes (`specs/xr-interactions`); language and voice authoring (`specs/agent-orchestrator`); real physical objects and passthrough (`specs/mr-and-real-object`); gesture-bound controls on objects (`specs/connectors`); meshes, soft bodies and articulated objects (not planned).

## Requirements

### REQ-OBJ-001 — Objects are primitives, created only through the compiler
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** owner requirement (XR-05, SIM-03); architect recommendation (ADR-0006 §1–4)
- **Intent:** Whatever creates an object — a form, a typed request, a model, a gesture — produces the same validated data, so no object can carry code or unbounded physics.
- **Actor / trigger:** A user, template, language model or gesture handler asks for a new object or a change to one.
- **Preconditions:** A scenario or bench session is open; a robot `bounds_profile` is loaded.
- **Behaviour:** The system SHALL create an object only by emitting a new `ScenarioSpec` revision whose `objects[]` entry is a valid `ObjectSpec` (shape one of sphere, box, capsule, cylinder), SHALL have the compiler validate it against schema, robot bounds and semantic checks, and SHALL apply the object at a recorded `sim_step` only after it passes. An edit ("make it heavier", "make it bouncy") SHALL be a new validated spec with a new `spec_digest`, shown to the user for acceptance, never an in-place mutation of a running body.
- **Errors and negative cases:** A value outside bounds rejects the whole spec with the path, value and limit; nothing is clamped and no object appears. A request for a mesh, an imported file, a script or an unknown shape is rejected by the schema. A rejected spec leaves the running scene unchanged.
- **Data contract:** `scenario.schema.json` → `objects[]` / `ObjectSpec`; `interaction-event.schema.json` → `phase: "spawn"`.
- **Acceptance:**
  - **AC-OBJ-001A** Given a request for a 0.05 kg sphere of radius 0.03 m within bounds, When it is accepted, Then a new spec revision with a new digest exists, the object appears at a journalled `sim_step`, and a `spawn` event is written.
  - **AC-OBJ-001B** (negative) Given a request containing a shape `"mesh"` or any extra field, When validated, Then the spec is rejected, the scene is unchanged and no `spawn` event is written.
  - **AC-OBJ-001C** (negative) Given an edit that sets mass above the robot-scaled limit, When validated, Then the edit is rejected with the limit named and the original object keeps its original mass.
- **Verification:** unit and contract — headless on the development host — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** Re-creating an object on every edit loses its motion state; whether an edit preserves pose and velocity is a design choice (Open questions).

### REQ-OBJ-002 — Size, mass, friction and count are bounded
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** architect recommendation (ADR-0006 §3; `ObjectSpec` bounds)
- **Intent:** An object cannot be made so large, heavy or numerous that it breaks the simulation or overwhelms a 0.74 kg robot by construction.
- **Actor / trigger:** The compiler validates a spec that adds or changes objects.
- **Preconditions:** Robot `bounds_profile` loaded (`max_payload_kg`, `ground_friction_mu_range`, `max_external_force_n`, `max_impulse_n_s`).
- **Behaviour:** The system SHALL enforce the schema's absolute bounds (each `size_m` entry ≤ 5 m, `mass_kg` ≤ 100 kg, `friction_mu` between 0.01 and 3, at most 32 objects) and the tighter robot-scaled bounds from the bounds profile, and SHALL additionally enforce a maximum object kinetic energy and a maximum object speed at spawn and at launch (values `TBD - needs measurement (M-09)`). Each rejection names the path, value and limit.
- **Errors and negative cases:** The 33rd object is rejected even if every earlier one is valid. A spec that stays within every per-object bound but would exceed the energy or speed limit at launch is rejected at the moment of launch with the limit named (REQ-OBJ-006). No setting or profile raises the schema's absolute bounds.
- **Data contract:** `scenario.schema.json` → `ObjectSpec.size_m`, `mass_kg`, `friction_mu`, `objects.maxItems`; `robot-model.schema.json` → `bounds_profile`.
- **Acceptance:**
  - **AC-OBJ-002A** Given a scene with 32 valid objects, When a 33rd is requested, Then it is rejected with "object count 33 exceeds 32" and the scene keeps 32.
  - **AC-OBJ-002B** (negative) Given an object with `friction_mu` 3.5, When validated, Then the spec is rejected, not clamped to 3.
  - **AC-OBJ-002C** Given an object within every bound, When its limit report is requested, Then the report lists the applied limits and their sources.
- **Verification:** unit and contract — headless on the development host — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** `bounds_profile` has no per-object mass, size, energy or speed field yet, so those limits have no home (Open questions). Placeholder values are not claimed to be safe for the robot until measured.

### REQ-OBJ-003 — "Ball in my right hand": spawn at the tracked palm, or a clear retry
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** owner requirement (XR-05; DIFFERENTIATION §3.3)
- **Intent:** A person who asks for an object in a named hand gets it in that hand, or is told plainly that it could not be placed, and is never given an object somewhere else.
- **Actor / trigger:** A request resolves to an `ObjectSpec` with `placement: { kind: "in_hand", side }`.
- **Preconditions:** Embodied input enabled for the scenario; contact mapping bound; a hand source selected for that side.
- **Behaviour:** The system SHALL spawn the object at the tracked palm of that side, using the newest valid latched sample whose tracking state is `tracked`, with zero initial velocity relative to the palm, and SHALL journal the palm pose used. When the named side is not in `hand` mode, its palm joint is null, its state is `emulated` or `lost`, or its input is older than `stale_input_s`, the system SHALL show "Right hand not tracked — hold it in view and try again", create no object, and keep the pending request so a retry spawns at the palm.
- **Errors and negative cases:** The system never falls back to the other hand, the head position, a default point or world origin. A pending request expires after a timeout `TBD - needs measurement (M-09)` and is then discarded with a visible message. If the palm pose lies inside the robot or a body, spawn is refused with the reason (REQ-OBJ-004 rule).
- **Data contract:** `ObjectSpec.placement.kind = "in_hand"`; `xr-input-sample.schema.json` → joint poses, `TrackingState`; `interaction-event.schema.json` → `spawn`, `tracking.state`.
- **Acceptance:**
  - **AC-OBJ-003A** Given a tracked right hand with palm at a known synthetic pose, When "ball in my right hand" is accepted, Then the object's initial position equals that palm pose within tolerance `TBD - needs measurement (M-09)` and the `spawn` event holds the palm pose.
  - **AC-OBJ-003B** (negative) Given the right hand reports `lost`, When the request is accepted, Then no object exists, the retry message is shown, and no object appears at the left palm or elsewhere.
  - **AC-OBJ-003C** (negative) Given a pending retry and the hand then becoming tracked, When the next latch occurs before the timeout, Then the object spawns at the palm; after the timeout it does not.
- **Verification:** integration — synthetic streams on the development host; device — Quest 3 — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** Palm joint availability and rate on device are unverified; the same request typed on a desktop pointer is a `MOCK` input and is labelled so.

### REQ-OBJ-004 — Spawn at a stated place, and despawn
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** owner requirement (SIM-03); architect recommendation (ADR-0006)
- **Intent:** An object can be put at an explicit location and removed again, with each change recorded.
- **Actor / trigger:** A request with `placement: { kind: "world", pose }`, or a despawn request for an object id.
- **Preconditions:** Spec validated (REQ-OBJ-001).
- **Behaviour:** The system SHALL place the object at the stated pose in `W` (a named place such as "on the bench, 0.3 m in front of the robot" being resolved by the author to a numeric pose that the user sees before accepting), SHALL refuse a pose whose shape would overlap the robot, the floor or another object, and SHALL remove an object on request at a recorded `sim_step`, writing a `despawn` event and releasing any grasp on it first.
- **Errors and negative cases:** Overlap or a pose outside the workspace is rejected with the reason, not nudged. Despawning an unknown id is an error and changes nothing. A despawn never alters the robot or other objects except through the removal of contacts.
- **Data contract:** `ObjectSpec.placement.kind = "world"`; `interaction-event.schema.json` → `phase: "spawn"`, `"despawn"`, `source.object_id`.
- **Acceptance:**
  - **AC-OBJ-004A** Given a valid world pose 0.3 m from the robot, When accepted, Then the object rests there at its first step and a `spawn` event holds the pose.
  - **AC-OBJ-004B** (negative) Given a pose overlapping the robot's trunk, When validated, Then the spec is rejected and no body is added.
  - **AC-OBJ-004C** Given a held object, When despawned, Then a `release` event precedes the `despawn` event and no constraint remains.
- **Verification:** unit and integration — headless on the development host — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** Resolution of language place names to numbers is the author's task and is shown for review; this requirement checks only the resulting data.

### REQ-OBJ-005 — Grasp is a force-limited constraint between proxy and object
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** architect recommendation (ADR-0005 §1–3); owner requirement (XR-06)
- **Intent:** Holding an object is a bounded physical link inside the simulation, not the object being glued to the tracked hand.
- **Actor / trigger:** A grab gesture (REQ-OBJ-008) with the proxy of that side close to a graspable object.
- **Preconditions:** Proxy engaged; object dynamic; no other grasp on that object by the same side.
- **Behaviour:** The system SHALL create a constraint between the proxy body and the object, drive it by the proxy's spring-damper with force clamped to a grasp ceiling that never exceeds the push ceiling `max_force_n` of the bound contact mapping, SHALL emit a `grab` event, and SHALL set `proxy.saturated = true` while the clamp is active. When the object cannot follow within the ceiling (for example it is wedged against the robot) the object SHALL lag the hand and the client SHALL show the gap, as for pushes.
- **Errors and negative cases:** No setting removes or raises the grasp ceiling above the push ceiling. A grasp does not form when the proxy is disengaged, when tracking is lost or stale, or when the object is farther than the grab distance `TBD - needs measurement (M-09)`; the system then shows "nothing in reach" and changes nothing. Tracking loss while holding follows REQ-XRI-007: hold for `tracking_loss_hold_s`, then release (REQ-OBJ-006 without launch velocity).
- **Data contract:** `contact-mapping.schema.json` → `coupling.max_force_n`; `interaction-event.schema.json` → `phase: "grab"`, `proxy.saturated`, `source.object_id`.
- **Acceptance:**
  - **AC-OBJ-005A** Given a held 0.2 kg object driven by a synthetic target against a fixed wall, When 2 s are simulated, Then the constraint force never exceeds the push ceiling beyond the calibrated tolerance (`TBD - needs measurement (M-09)`).
  - **AC-OBJ-005B** (negative) Given a hand pose beyond grab distance, When a pinch occurs, Then no constraint is created and no `grab` event is written.
  - **AC-OBJ-005C** (negative) Given a held object and a `disengaged_estop`, When it occurs, Then the constraint is removed within one control step and the object falls under gravity.
- **Verification:** unit and integration — synthetic tests on the development host; device — Quest 3 — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** A 0.05 kg proxy holding heavier objects may oscillate; ceiling for object weight versus proxy mass is a calibration question. The grasp has no field in `contact-mapping.schema.json` yet (Open questions).

### REQ-OBJ-006 — Release and throw: launch velocity is the rate-limited proxy velocity
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** owner requirement (XR-06); architect recommendation (ADR-0005 guard rails); MILESTONES M-09 honesty points
- **Intent:** A throw is as fast as the simulated proxy was moving, and a user who moved faster is told the throw was capped.
- **Actor / trigger:** The grab gesture ends (pinch opens, grip released) or tracking-loss release fires.
- **Preconditions:** An object is held through a grasp constraint.
- **Behaviour:** The system SHALL remove the constraint at a recorded `sim_step` and let the object leave with the velocity the simulated proxy has at that step, which is bounded by `max_target_speed_mps`; SHALL emit a `release` event holding the launch velocity and `proxy.target_speed_mps`; and SHALL set `proxy.rate_limited = true` and show "throw limited" on the client when the tracked hand speed exceeded the limit in the window before release `TBD - needs measurement (M-09)`.
- **Errors and negative cases:** The system never computes a launch velocity from tracked poses outside the simulation and never raises it above the proxy's velocity. A launch exceeding the object speed or kinetic-energy limit of REQ-OBJ-002 is not clamped silently: the object is released with the proxy's velocity only if within limits, otherwise the release is refused with the limit shown and the grasp stays held. A release with the proxy below a rest-speed threshold drops the object.
- **Data contract:** `interaction-event.schema.json` → `phase: "release"`, `proxy.target_speed_mps`, `proxy.rate_limited`.
- **Acceptance:**
  - **AC-OBJ-006A** Given a synthetic hand motion at 0.5 m/s below the limit, When released, Then the object's velocity one step after release equals the proxy's within tolerance `TBD - needs measurement (M-09)`.
  - **AC-OBJ-006B** (negative) Given a synthetic motion at 3× `max_target_speed_mps`, When released, Then the object's speed does not exceed the proxy's rate-limited speed, the event carries `rate_limited: true`, and the client shows "throw limited".
  - **AC-OBJ-006C** (negative) Given a release that would exceed the energy limit, When requested, Then it is refused with the limit named.
- **Verification:** integration — synthetic streams on the development host; device — Quest 3 — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** With hands near 30 Hz, most natural throws will be capped; controllers may give better samples. Whether a throw limit is useful at the placeholder 1.0 m/s is a M-09 finding.

### REQ-OBJ-007 — Object-to-robot impacts are interaction events labelled as estimates
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** owner requirement (ROB-18); architect recommendation (EVIDENCE_RULES §3, ADR-0005)
- **Intent:** Every time a thrown, dropped or placed object touches the robot it is recorded and described honestly.
- **Actor / trigger:** Solver contact between an object body and a robot body begins, continues or ends.
- **Preconditions:** Run in progress; the robot has push-target shapes (REQ-XRI-004) on the dedicated collision bit that includes objects.
- **Behaviour:** The system SHALL write `contact_begin`, `contact_sustain` and `contact_end` events with `source.kind = "object"` and `source.object_id`, sharing one `interaction_id`, each with target body, contact point and normal in `W`, the solver contact force on the robot, cumulative impulse and peak force, and `estimate.label = "ESTIMATED"` with `method = "solver_contact_force"`, and every user-visible string showing such a force SHALL read "estimated". The event SHALL also name which proxy launched the object when one did.
- **Errors and negative cases:** The words "measured" and "the user threw with" never appear next to an object impact force. An impact from an object spawned or launched by a scenario operator is labelled per that operator (`SCRIPTED_EXACT` only for a force the scenario specified), never `ESTIMATED` by default. Object-to-floor and object-to-object contacts are not interaction events.
- **Data contract:** `interaction-event.schema.json` → `source.kind: "object"`, `source.object_id`, `estimate`, `phase`.
- **Acceptance:**
  - **AC-OBJ-007A** Given a thrown ball striking the trunk, When the journal is read, Then one `contact_begin`, at least one `contact_sustain` and one `contact_end` share an `interaction_id`, all schema-valid, with `source.kind: "object"`.
  - **AC-OBJ-007B** (negative) Given all UI strings and report templates, When scanned automatically, Then none shows an object-impact force without "estimated".
  - **AC-OBJ-007C** (negative) Given an object touching only the floor, When the journal is read, Then no interaction event exists for it.
- **Verification:** integration and contract — headless on the development host; automated string scan — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** `estimate.contact_mapping_id` is optional in the schema; whether a throw impact should cite the mapping that launched it needs a decision (Open questions).

### REQ-OBJ-008 — Gestures: pinch, grip, two-hand confirm
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** owner requirement (XR-07); DIFFERENTIATION §3.1 ("Pinch to select" retained)
- **Intent:** Grabbing and confirming use the natural gesture for each input device, and an accidental gesture cannot create or remove objects by itself.
- **Actor / trigger:** Thumb–index distance of a tracked hand crosses a threshold; a controller grip button is pressed; both hands perform the confirm pose.
- **Preconditions:** The side's mode is `hand` (pinch) or `controller` (grip); embodied input enabled.
- **Behaviour:** The system SHALL treat a pinch (hands, with hysteresis between a close and open distance `TBD - needs measurement (M-09)`) or the grip button (controllers) as grab and release of the nearest object in reach; SHALL require a two-hand confirm gesture (one hand holds a pinch while the other makes the confirm pose for a dwell time `TBD - needs measurement (M-09)`) before accepting a proposed object or deleting one by gesture; and SHALL derive every gesture in the client from tracked poses and send only the resulting command or latched input to the host.
- **Errors and negative cases:** A gesture while a side is `emulated` or `lost` does nothing. A single-hand gesture never confirms. Confirm applies only to the pending proposal shown at that moment; there is no standing confirm. Gesture detection never sets a force or speed; those come from the simulation.
- **Data contract:** `xr-input-sample.schema.json` (joint poses, button state); `interaction-event.schema.json` → `grab`, `release`, `spawn`, `despawn`.
- **Acceptance:**
  - **AC-OBJ-008A** Given a synthetic pinch with hysteresis, When distance oscillates around the threshold, Then at most one grab and one release are produced.
  - **AC-OBJ-008B** (negative) Given a proposed object and a one-hand pinch only, When 5 s pass, Then no object is created.
  - **AC-OBJ-008C** (negative) Given tracking `lost` on the confirming hand, When the dwell time elapses, Then the proposal stays pending and unconfirmed.
- **Verification:** unit and integration — synthetic streams; device — Quest 3 gesture reliability observation — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** Pinch reliability with occlusion and no confidence value is unverified on device. Controller input is a `TESTED_ON_QUEST` candidate only after a headset trial.

### REQ-OBJ-009 — A controller may hold a simple implement
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** owner requirement (ping-pong style, DIFFERENTIATION §3.3); architect recommendation
- **Intent:** A controller can carry a paddle-like body for deliberate prods and strikes, bounded exactly as any other proxy.
- **Actor / trigger:** The user selects an implement (for example a thin box) for a controller side.
- **Preconditions:** Controller source allowed by the scenario; implement defined as an `ObjectSpec` box or capsule with `dynamic: true`.
- **Behaviour:** The system SHALL attach the implement to the controller proxy through the same grasp constraint and ceiling as REQ-OBJ-005, with fixed relative orientation, SHALL subject its speed to the proxy's rate limit, and SHALL record its contacts with the robot as events of `source.kind: "object"` (REQ-OBJ-007).
- **Errors and negative cases:** The implement's mass and size are bounded as any object (REQ-OBJ-002), and its total mass does not raise the ceiling. Dropping the controller's `controller` mode releases the implement. A hand cannot hold an implement; the hand grasp is for free objects only.
- **Data contract:** `ObjectSpec`; `contact-mapping.schema.json` → controller proxy; `interaction-event.schema.json`.
- **Acceptance:**
  - **AC-OBJ-009A** Given a 0.1 kg box implement on a controller moving at the speed limit, When it strikes a free test mass, Then the delivered impulse is within the bound predicted from implement mass, speed and ceiling.
  - **AC-OBJ-009B** (negative) Given an implement requested at 5 kg, When validated, Then it is rejected by the mass bound.
- **Verification:** integration — synthetic streams on the development host; device — Quest 3 — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** A flat implement striking a small robot may tunnel; sub-stepping decisions follow ADR-0005 fallbacks.

### REQ-OBJ-010 — An object session re-executes exactly from its journal
- **Status:** PROPOSED · **Milestone:** M-09 · **Provenance:** architect recommendation (ADR-0003 §4, ADR-0008); owner requirement (ROB-18)
- **Intent:** A session in which objects were created, held, thrown and removed can be checked afterwards by re-running it, not by playing back a recording.
- **Actor / trigger:** A completed object session is replayed.
- **Preconditions:** Run complete; journal, manifest and every accepted spec revision present.
- **Behaviour:** The system SHALL journal, by `sim_step`, every spec revision applied, spawn, grab, release, throw velocity source, despawn and latched proxy target, and SHALL re-execute from the same model, spec revisions, seed and journalled inputs to a final-state digest identical bitwise on the same machine; the client SHALL show `REPLAY` during viewing.
- **Errors and negative cases:** A journal missing a spec revision or a latch fails replay with the missing item named. A mismatch marks the run `mismatch` and excludes it from reports. Replay never reads recorded object poses as state.
- **Data contract:** `journal.jsonl`; `interaction-event.schema.json`; `evaluation-run.schema.json` → evidence labels, `parent_run_id`.
- **Acceptance:**
  - **AC-OBJ-010A** Given a recorded session with two spawns, one throw and one despawn, When re-executed on the same machine, Then the final-state digest is bitwise identical.
  - **AC-OBJ-010B** (negative) Given the same journal with one spec revision removed, When replay starts, Then it fails with the missing revision named.
- **Verification:** integration — headless on the development host — evidence in `.sdd/changes/<M-09 change>/evidence.md`
- **Risk / assumption:** Journal volume with many objects is unmeasured. Cross-machine equality is not claimed (ADR-0008).

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-OBJ-01 | Constraint force of any grasp | ≤ push ceiling + tolerance `TBD - needs measurement (M-09)` | Wall test with held mass |
| NFR-OBJ-02 | Launch velocity equals simulated proxy velocity | Within `TBD - needs measurement (M-09)` | Synthetic release test |
| NFR-OBJ-03 | Object count | ≤ 32, enforced | Compiler test |
| NFR-OBJ-04 | Object kinetic energy and speed | Below limits `TBD - needs measurement (M-09)` | Launch and spawn tests |
| NFR-OBJ-05 | Spawn-in-hand placement error | Within `TBD - needs measurement (M-09)` of tracked palm | Synthetic and device pose comparison |
| NFR-OBJ-06 | Object session replay | Bitwise-identical final state on the same machine | Replay check (ADR-0008) |
| NFR-OBJ-07 | Honest wording | 100 % of object-impact forces shown as "estimated" | Automated scan of UI strings and reports |
| NFR-OBJ-08 | Physics stays host-side | No object physics code in the client | Code and message audit |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-OBJ-001 | SIM-03, XR-05 | M-09 | unit, contract | IMPLEMENTED (live bench: proposals validated against ObjectSpec + limits, accepted explicitly; edits = new spec, respawned at rest); TESTED_ON_LINUX (2026-11-28) |
| REQ-OBJ-002 | SIM-03, ROB-18 | M-09 | unit, contract | IMPLEMENTED (limits `bench-objects@1.0.0`: size, mass, friction, 8 objects, 3 m/s launch, 0.5 J); rejected never clamped; TESTED_ON_LINUX (2026-11-28) |
| REQ-OBJ-003 | XR-05 | M-09 | integration, device | IMPLEMENTED (palm = wrist + metacarpals, 1 cm out of the palm; retry message; 10 s expiry); host-tested with synthetic hand samples; device NOT RUN (2026-11-28) |
| REQ-OBJ-004 | SIM-03, ROB-18 | M-09 | unit, integration | IMPLEMENTED (numeric pose shown before accept; overlap refused; despawn journalled); TESTED_ON_LINUX (2026-11-28) |
| REQ-OBJ-005 | XR-06 | M-09 | unit, integration, device | IMPLEMENTED (spring-damper, ceiling min(grasp, push) = 5 N, reaction on the proxy; reach 3 cm surface to surface); TESTED_ON_LINUX; device NOT RUN (2026-11-28) |
| REQ-OBJ-006 | XR-06 | M-09 | integration, device | IMPLEMENTED (launch = proxy velocity; refused above limits; 'throw limited' flag). Amendment: the bound is the proxy's applicable speed limit (free-space 3 m/s away from the robot, 1 m/s near it, mapping 1.1.0+), not max_target_speed_mps alone; TESTED_ON_LINUX (2026-11-28) |
| REQ-OBJ-007 | XR-06, ROB-18 | M-09 | integration, contract | IMPLEMENTED as impact records (peak, impulse, bodies, outcome; ESTIMATED, solver_contact_force) + contact_begin/contact_end events; per-step contact_sustain not journalled; TESTED_ON_LINUX (2026-11-28) |
| REQ-OBJ-008 | XR-07 | M-09 | unit, integration, device | IMPLEMENTED: pinch (hysteresis 1.5/3 cm) and grip; two-hand confirm (0.6 s, both hands) added 2026-12-01, required for real-object twins (host enforcement TESTED_ON_LINUX); device NOT RUN (2026-12-01) |
| REQ-OBJ-009 | XR-06, XR-07 | M-09 | integration, device | DEFERRED (implements) (2026-11-28) |
| REQ-OBJ-010 | ROB-18 | M-09 | integration | IMPLEMENTED (spawn/grab/release/despawn journalled with explicit numbers); replay bit-identical in tests; TESTED_ON_LINUX (2026-11-28) |

## Open questions

1. `robot-model.schema.json` → `bounds_profile` has no per-object mass, size, kinetic-energy or speed bound; REQ-OBJ-002 needs a home for them (an `object_limits` block is the likely addition).
2. `contact-mapping.schema.json` has no grasp parameters (grasp ceiling, grab distance, release rest speed); REQ-OBJ-005 and REQ-OBJ-006 currently reuse the push ceiling. A `grasp` block would make them versioned and calibrated.
3. `interaction-event.schema.json` has no field recording a launch velocity or that a throw was capped; this spec uses `proxy.target_speed_mps` and `proxy.rate_limited` on `release`. A `launch` object (velocity in `W`, capped flag) would make it explicit.
4. `ObjectSpec` has no initial velocity, so a scripted throw cannot be expressed; this spec only allows launches from the proxy.
5. Whether an edit to a living object preserves its pose and velocity or respawns it (REQ-OBJ-001) is a design choice.
6. Object impacts launched through a proxy: should `estimate.contact_mapping_id` be required, and should the label stay `ESTIMATED` when the object's launch came from a tracked hand?
7. How graspable objects are chosen when several are in reach (nearest, or pointing) is decided from a device trial.
