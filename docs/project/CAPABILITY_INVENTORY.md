# Capability inventory — preserve the complete vision

**Purpose:** Scope ledger for Claude to convert into dependency-ordered milestones. Do not treat row order as implementation order. **Status key:** CORE = central to first demonstrable value; ROADMAP = desired but may be deferred; RESEARCH = capability requiring proof; ENABLER = cross-cutting foundations. **Inspiration** denotes an idea source, *not* reused code or product branding. The owner explicitly wants coverage of both Nemesis and ControlAnything plus independent ideas.

## I. Language-driven simulation and agency

| ID | Capability to preserve | Why / example | Status | Inspiration |
|---|---|---|---|---|
| SIM-01 | Typed text-to-scenario generation | "Wet floor and sideways push while duck walks" -> inspectable physics parameters | CORE | Nemesis |
| SIM-02 | Voice-to-scenario generation | Spoken test conditions and edits | ROADMAP | Nemesis, owner |
| SIM-03 | AI agent proposes a scene graph | Create a physics playground with supported objects and bounds | ROADMAP | Owner |
| SIM-04 | Natural-language live edits | "Lower gravity", "make the ball heavier", "change grip" | ROADMAP | Owner |
| SIM-05 | Physics parameter explanation | Agent shows numeric friction, mass, impulse and uncertainty | ENABLER | Original |
| SIM-06 | Safe scenario DSL and validation | Constrain JSON/commands; never directly execute untrusted LLM code | CORE | Nemesis pattern |
| SIM-07 | Reproducible random seeds | Run same scenario after parameter/policy changes | CORE | Nemesis pattern |
| SIM-08 | Composition of conditions | Combine slope, slippery terrain, payload, push, sensor noise | ROADMAP | Nemesis |
| SIM-09 | Scalable agent architecture | Swap language models; distinguish generation from execution | ENABLER | Original |

## II. Human presence and XR interaction

| ID | Capability | Experience | Status | Inspiration |
|---|---|---|---|---|
| XR-01 | Enter simulation on Quest 3 | See spatial robot/environment, scale correct | CORE | Owner |
| XR-02 | Hand-tracked push/strike | Virtual physical interaction creates bounded collision/impulse | CORE | Owner + ControlAnything inspiration |
| XR-03 | Controller tracked interaction | Push, poke, grab, throw, use controller as implement | CORE | Owner |
| XR-04 | Reliable mode/interaction switching | Avoid unexpected simultaneous commands; clear safety stop | ENABLER | ControlAnything |
| XR-05 | Voice-created object in the hand | "Make a ball in my right hand" -> graspable physics object | ROADMAP | Owner |
| XR-06 | Hand/controller object manipulation | Grab, release, throw, collide, stack, tune properties | ROADMAP | Owner |
| XR-07 | Gesture-driven commands | Pinch, confirm with other hand, swipe, two-hand interactions | ROADMAP | ControlAnything + owner |
| XR-08 | Optional passthrough MR | Place simulated robot/world relative to real room | ROADMAP | Owner + ControlAnything |
| XR-09 | Recognize/associate a real held object | Real ball -> user confirms -> virtual twin mapping | RESEARCH | Owner |
| XR-10 | Track real object motion | Move real ball and its virtual counterpart where feasible | RESEARCH | Owner + ControlAnything |
| XR-11 | Select real objects with hand gestures | Outline/pinch real-world object to tag it | ROADMAP | ControlAnything |
| XR-12 | Physical objects control virtual objects | Mug/ball becomes gestural control or sim input | ROADMAP | ControlAnything |
| XR-13 | Generated spatial controls | Contextual knobs, pads, keys, slider, 3D handles for robot/scene | ROADMAP | ControlAnything |
| XR-14 | Head tracking and orientation | Record headset position/orientation in common frame | ROADMAP | ControlAnything + owner |
| XR-15 | Hand joint pose tracking | Timestamped joint poses, handedness, tracking gaps | ROADMAP | ControlAnything + owner |
| XR-16 | Optional face-direction/gaze approximation | Clarify sensors and distinction from facial expression | RESEARCH | Owner |
| XR-17 | Comfort and accessibility | Frame rate, safety boundary, seated mode, reset recenter | ENABLER | Original |
| XR-18 | Explicit contact-model visual debugging | Show virtual collider and inferred force, no fake measurement | ENABLER | Original |

## III. Robot simulation, failure evaluation and training

| ID | Capability | Experience / technical rationale | Status | Inspiration |
|---|---|---|---|---|
| ROB-01 | Microduck model integration | Official simulation model and supported policy where available | CORE | Owner |
| ROB-02 | Physically realistic behavior | MuJoCo dynamics, contacts, supported control loop | CORE | Owner + Nemesis |
| ROB-03 | Baseline policy inference | Loaded policy actually drives robot; provenance logged | CORE | Microduck upstream |
| ROB-04 | Human-induced disturbances | Tracked push turns into bounded sim contact/impulse | CORE | Owner |
| ROB-05 | Natural-language disturbances | Side shove, timed push, slip, stumble | CORE | Nemesis |
| ROB-06 | Failure and recovery metrics | Fall detection, recovery time, velocity tracking, upright score | CORE | Nemesis |
| ROB-07 | Repeated evaluation suite | Multiple seeds/trials with replay and aggregate metrics | CORE | Nemesis |
| ROB-08 | Baseline vs candidate policy comparison | Same conditions, charts and meaningful statistical caution | ROADMAP | Nemesis |
| ROB-09 | Failure corpus | Save successful and unsuccessful tests with provenance | ROADMAP | Nemesis |
| ROB-10 | Genuine RL/PPO training | Actual training, checkpointing, logs, reward configs | ROADMAP | Nemesis, Microduck upstream |
| ROB-11 | Targeted policy fine-tuning on failures | Train against perturbations and variants | ROADMAP | Nemesis |
| ROB-12 | Regression/acceptance gate | Improve target while preserving normal behavior/held-out robustness | ROADMAP | Nemesis |
| ROB-13 | Policy versioning/lineage | Checkpoint hashes, parent version, datasets, reproducibility | ENABLER | Original + Nemesis |
| ROB-14 | "You vs AI" challenge | Human and agent independently search for valid failures | ROADMAP | Nemesis |
| ROB-15 | Autonomous adversarial search | Agent generates, executes and analyzes stress tests | ROADMAP | Nemesis |
| ROB-16 | Deployment scenario auditing | Describe target workplace/environment; generate hazards | ROADMAP | Nemesis |
| ROB-17 | Readiness reports | Deployment limits, risk warnings, strongest failure families | ROADMAP | Nemesis |
| ROB-18 | Sandbox playground | Interactive experiment space for robot, objects and forces | CORE | Both + owner |
| ROB-19 | Multiple robot adapters | Microduck first, humanoids/quadrupeds later | ROADMAP | Nemesis + owner |
| ROB-20 | Robot policy swapping | Compare known policies and modes in simulator | ROADMAP | Nemesis, Microduck |
| ROB-21 | Head/hand-informed demonstration learning | Eventually convert human data to robot learning tasks | RESEARCH | Owner |
| ROB-22 | Transparent real vs simulated operation | No claims of hardware deployment while simulation only | ENABLER | Original |

## IV. Real-to-sim and environment understanding

| ID | Capability | Experience | Status | Inspiration |
|---|---|---|---|---|
| VIS-01 | Photo-to-scenario | Photo of steps/ground -> segmented shapes and estimated conditions | ROADMAP | Nemesis |
| VIS-02 | Segmented object outlines in passthrough | Human chooses tagged physical object | ROADMAP | ControlAnything |
| VIS-03 | Estimated geometry/friction uncertainty | Label inferred geometry and uncertain surface parameters | ENABLER | Original |
| VIS-04 | Real-world room -> anchored MR test | Place robot and obstacles aligned with surroundings | ROADMAP | Owner |
| VIS-05 | Multi-scenario routes | Combine terrain segments to test a robot route | ROADMAP | Nemesis |
| VIS-06 | Real-prop mapping | Associate ball/mug with virtual object and motion | RESEARCH | Owner + ControlAnything |
| VIS-07 | Before/after verification of connected object | Verify generated action changed targeted device/scene | ROADMAP | ControlAnything |

## V. Generated control and physical-device bridges

| ID | Capability | Experience | Status | Inspiration |
|---|---|---|---|---|
| CON-01 | Contextual spatial control panel | Pin/select object or robot -> controls for supported actions | ROADMAP | ControlAnything |
| CON-02 | Agent-generated safe action bindings | User requests an interaction, agent maps gesture/voice to validated action | ROADMAP | ControlAnything |
| CON-03 | External device connector ecosystem | USB, serial, MIDI, Bluetooth and network integrations behind permissions | RESEARCH | ControlAnything |
| CON-04 | Agent proposal -> test -> deploy for connector | Generated connector dry-run, verified receipt, authorization to activate | ROADMAP | ControlAnything |
| CON-05 | Device safety boundaries and kill switch | Clamp outputs, stop all, explicit permissions, logs | ENABLER | ControlAnything + Original |
| CON-06 | Hardware/robot interface extension | Future real robot actuation only with strict safety gates | RESEARCH | Owner |
| CON-07 | Virtual object control by physical gestures | Hand motion mapped to a virtual object / avatar | ROADMAP | ControlAnything |

## VI. Data, experimentation, collaboration, and platform

| ID | Capability | Experience | Status | Inspiration |
|---|---|---|---|---|
| DATA-01 | Experiment event journal | Record sensor time, simulation time, policy, scene, inputs, outputs | CORE | Original |
| DATA-02 | Replay and export | Export scenario, metrics, trajectory, video/video pointers | CORE | Nemesis + owner |
| DATA-03 | Synchronized head/hand/video datasets | Record for research and future physical-AI tasks | ROADMAP | ControlAnything + owner |
| DATA-04 | Dataset metadata and consent | Session ownership, retention, tracking confidence, privacy | ENABLER | Original |
| DATA-05 | Embodiment retargeting | Map human pose/object state to different robot kinematics | RESEARCH | Owner |
| DATA-06 | Lab collaboration and shareable runs | Load a scenario and evidence on another machine | ROADMAP | Startup trajectory |
| DATA-07 | Plugin-based robot/scene ecosystem | Add new robot, policy or scenario operator with tested contracts | ROADMAP | Startup trajectory |
| DATA-08 | Physics benchmark suites | Locked evaluation datasets and published methodology | ROADMAP | Researchers |
| DATA-09 | Windows-native developer workflow | PowerShell, Python, GPU compatibility and Quest device tests | ENABLER | Confirmed requirement |
| DATA-10 | Spec-driven workflow | 13 existing SDD skills + dedicated robotics/XR skills, review gates | ENABLER | Prior user request |
| DATA-11 | Optional camera/phone observation client | Non-Quest demo path where technically useful | ROADMAP | ControlAnything |
| DATA-12 | Experimental provenance label | Real / replay / simulated / mocked / estimated / trained distinctions | ENABLER | Original |

## Dependency hints only (not milestones)

- `ROB-01/02/03` underpin valid evaluation; `XR-01/02/03` underpin embodied testing. `DATA-01/02` underpin reproducibility.
- `SIM-06` is an essential boundary between language and physics execution; `SIM-01` can start with constrained templates, then grow.
- `ROB-10/11/12` require baseline policy, logged scenarios, evaluation methodology and compatible training stack; defer execution until validated.
- `XR-09/10` require reliable object association and tracking, not merely WebXR hand pose.
- `CON-03/04` have greater security/actuation risks than simulated sandbox controls and should use permission and sandboxing.
- `VIS-01/04` require calibrated real-to-sim uncertainty and explicit physical truth distinctions.
- `DATA-05` is an open research problem with embodiment-specific action spaces, calibration and outcome labels.

## Coverage assignment for Claude

For each line item: assign one milestone or "research / parked" bucket; dependencies; minimal testable behavior; acceptance evidence; feasibility/prototype distinction; unique product value. The owner delegated schedule and sequence. If excluding a capability, give a visible reason and do not silently drop it.
