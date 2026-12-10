# Connectors, spatial controls and bindings — requirements

**Status:** PROPOSED — not owner-approved. Approval is `PROPOSED` for every requirement. Implementation as of 2026-12-01 (evidence `.sdd/changes/CHG-20261201-m19-m20-connectors/evidence.md`): panels, arming, limits, stop, dry run, audit and the device path against ONE simulated (MOCK) device are IMPLEMENTED and TESTED_ON_LINUX; gesture bindings are not built; no real device driver is installed; every headset check is NOT RUN.
**Module code:** `CNX` · **Owner role:** safety and integrations engineer · **Milestones:** M-19 (simulation-only controls), M-20 (external devices, research) · **Capabilities covered:** XR-13, CON-01, CON-02, CON-03, CON-04, CON-07, VIS-07. CON-05 (global stop and device safety boundaries) is shared with `specs/xr-interactions` (REQ-XRI-009) and is specified here only for bindings. CON-06 (physical robot actuation) is parked and has no requirement beyond REQ-CNX-011's boundary.
**Related:** ADR-0006 (scenario language), ADR-0007 (authoring agents), ADR-0008 (journal), ADR-0012 (provenance) · `specs/api-contracts/generated-connector.schema.json` · `docs/architecture/THREAT_MODEL.md` §3.6 · `docs/product/DIFFERENTIATION.md` §3.2 · `docs/validation/EVIDENCE_RULES.md` · `docs/architecture/CONVENTIONS.md`

**Standing rule for this module.** A binding is data. It names an input, an action that an installed and human-reviewed driver already declares, and limits. The system never executes code produced by a language model or any other author. Only a human can move a binding to `armed`, and only an `armed` binding causes any action. In designs where an agent writes and runs connector code with the user's permissions, that code can do anything those permissions allow; here no generated code exists to run, so a mistaken or hostile proposal can at worst name a declared action within its declared limits. Names used by other products for similar features are not reused (DIFFERENTIATION §2); this module says "control panel" and "binding".

**Platform facts, unverified on device.** The sole platform assumptions are that Quest Browser exposes hand joints, controller buttons and WebXR spatial input, as in `specs/xr-interactions` (`UNVERIFIED` on device until M-02). Browser access to MIDI, Bluetooth or serial devices is `UNVERIFIED` and must be checked before M-20; a device driver runs on the host, not in the browser.

## Scope
- **In scope:** the declarative binding contract; the driver boundary; generated spatial control panels for a simulated robot or object; gesture-to-action bindings for virtual objects; the binding state machine and human arming; permission prompts; limits and watchdog; global stop for bindings; dry run; receipts and before/after verification; an append-only audit log; the policy for the first external device and for the parked physical robot.
- **Out of scope:** writing, installing or reviewing drivers (a separate human review process, to be defined with the first driver in M-20); embodied pushes and the emergency stop for proxies (`specs/xr-interactions`); creating or throwing objects (`specs/object-authoring`); language-model orchestration (`specs/agent-orchestrator`); physical robot actuation (parked, needs a separate safety case and an owner decision).

## Requirements

### REQ-CNX-001 — Bindings are declarative data; generated code is never executed
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX; code-bearing documents fail the schema check) · **Milestone:** M-19 · **Provenance:** architect recommendation (THREAT_MODEL §2, §3.6; DIFFERENTIATION §3.2 "Exclude"); owner requirement (hard rule: LLM text is not executable code)
- **Intent:** Whatever authors a binding, the system can only read it, not run it.
- **Actor / trigger:** An author (human, template or language model) submits a binding document.
- **Preconditions:** The document claims `generated-connector.schema.json` conformance.
- **Behaviour:** The system SHALL accept a binding only as a JSON document that validates against `generated-connector.schema.json` (no unknown fields, at most 32 bindings, `limits` present, `generated_by` stating the author kind), SHALL treat all free text in it (labels, scope, evidence) as display data that is never interpreted, and SHALL provide no code path that evaluates, imports, shells out to or loads anything named by such a document.
- **Errors and negative cases:** A document with a field for code, a script, a URL, a path or an unknown property is rejected whole, with the path named. A text such as "run this command" in a label is displayed inert. A binding whose `target.kind` or `driver_id` is not recognised is rejected.
- **Data contract:** `generated-connector.schema.json` (all of it); `common.schema.json` → `GeneratedBy`.
- **Acceptance:**
  - **AC-CNX-001A** Given a conforming binding, When validated, Then it is accepted into state `proposed` with its digest recorded.
  - **AC-CNX-001B** (negative) Given a binding with an extra property `"script"`, When validated, Then it is rejected and nothing is stored in an executable state.
  - **AC-CNX-001C** (negative) Given a label containing a shell command, When the binding is armed and used, Then the command string is never executed and appears only as text.
- **Verification:** unit and contract — development host, plus an automated check that no module in the binding path imports an evaluator, process-spawn or dynamic-load facility — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** The "no execution path" claim rests on review and a static check, not on a proof; the check list is maintained in the threat model.

### REQ-CNX-002 — Authors choose among declared driver actions and cannot create drivers
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX; undeclared actions and unknown drivers refused) · **Milestone:** M-19 · **Provenance:** architect recommendation (`generated-connector.schema.json` → `driver_id` description; THREAT_MODEL §3.6)
- **Intent:** The set of things a binding can cause is fixed by reviewed code, not by whoever proposes the binding.
- **Actor / trigger:** A binding references a `driver_id`, `driver_version` and one or more `action_id`s.
- **Preconditions:** Drivers are installed from the repository's driver directory only; each has a declared, human-reviewed action list with parameter ranges and a review record naming reviewer and revision.
- **Behaviour:** The system SHALL accept a binding only if every `action_id` is declared by the named driver at that version, and every `mapping.output_range` lies inside the range the driver declares for that action; SHALL expose to authors only the driver's declared action list and ranges (not its source); and SHALL provide no operation, tool or message by which an author can add, modify or install a driver.
- **Errors and negative cases:** An unknown driver, version or action rejects the binding. A request to "make a new driver" yields a message that drivers are added only by human review and no binding. In M-19 the drivers are the simulation drivers (command velocity, friction, gravity, object properties); there are no device drivers before M-20.
- **Data contract:** `generated-connector.schema.json` → `target`, `bindings[].action`; driver manifest (no schema exists yet; Open questions).
- **Acceptance:**
  - **AC-CNX-002A** Given a binding whose actions are all declared by `sim-robot@1.0.0`, When validated, Then it is accepted for review.
  - **AC-CNX-002B** (negative) Given an action `"set_gravity_to_zero_and_delete_floor"` not declared by the driver, When validated, Then the binding is rejected naming the action.
  - **AC-CNX-002C** (negative) Given an author request to register a driver, When processed, Then no driver is installed and no state changes.
- **Verification:** unit and contract — development host — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** The driver review process itself is not specified here and must exist before M-20.

### REQ-CNX-003 — Generated spatial control panels for a selected simulated robot or object
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX for host and desktop; VR board NOT RUN on the Quest) · **Milestone:** M-19 · **Provenance:** owner requirement (XR-13, CON-01); DIFFERENTIATION §3.2 (panels retained)
- **Intent:** A user who selects the robot or an object gets knobs, sliders, buttons and pads for the actions that selection supports, and nothing else.
- **Actor / trigger:** The user selects the robot or an object and asks for controls; an author proposes a panel.
- **Preconditions:** A simulation driver exposing actions for that target (command velocity within `bounds_profile.max_command`, ground friction, gravity, object mass, size and friction within `ObjectSpec` and robot bounds).
- **Behaviour:** The system SHALL render a panel from the binding's `input.kind` values (`spatial_knob`, `spatial_slider`, `spatial_button`, `spatial_pad`) placed near the selected target, label each control with its action, unit and range, send control changes to the host as validated simulation actions applied at a recorded `sim_step`, and show the current value from the host, not the control's position.
- **Errors and negative cases:** A control's travel is limited to the declared output range, so the UI never produces an out-of-range value; if one arrives anyway the host rejects it (it does not clamp it). A panel for an object that despawns disappears. A panel is inert while its binding is not `armed`.
- **Data contract:** `generated-connector.schema.json` → `bindings[].input.kind`, `action`, `mapping`; `wire-message.schema.json` run-control and scene-edit messages (to be extended).
- **Acceptance:**
  - **AC-CNX-003A** Given an armed panel with a velocity-command slider for the robot, When the slider moves to a value inside range, Then the host applies the command at a journalled step and the displayed value is the host's.
  - **AC-CNX-003B** (negative) Given a message carrying a command beyond the range, When it reaches the host, Then it is rejected with the limit named and the robot is unchanged.
  - **AC-CNX-003C** (negative) Given a panel in `proposed` state, When the user touches a control, Then nothing is sent.
- **Verification:** integration — headless harness and desktop build (`MOCK`); device — Quest 3 — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** Panel layout and hand-reachability on device are untested.

### REQ-CNX-004 — Gesture-to-action bindings for virtual objects
- **Status:** PROPOSED (implementation: `pinch` only, TESTED_ON_LINUX 2026-12-01) · **Milestone:** M-19 · **Provenance:** owner requirement (CON-07, XR-07); DIFFERENTIATION §3.2 ("gesture bindings as data, not scripts")
- **Intent:** A hand motion or gesture can drive a virtual object through a declared mapping, without a program.
- **Actor / trigger:** An armed binding whose `input.kind` is `pinch`, `swipe`, `palm_pose` or `head_pose` receives a matching gesture.
- **Preconditions:** Binding `armed` (REQ-CNX-005); target is `sim_object` or `sim_robot`; the side's tracking state is `tracked`.
- **Behaviour:** The system SHALL map the gesture value through the binding's `input_range`, `output_range` and `curve` (`linear` or `step`) to the declared action at no more than `max_rate_hz`, SHALL apply the result at a recorded `sim_step`, and SHALL journal each application with the binding id.
- **Errors and negative cases:** Hand `emulated` or `lost` produces no action and the last value is not held beyond the watchdog (REQ-CNX-006). A gesture mapping never exceeds the action's declared range, and a head pose never drives a robot command. A hand gesture is not a measured force; any force an action produces follows the object and contact rules of their modules.
- **Data contract:** `generated-connector.schema.json` → `bindings[].input`, `action.mapping`, `limits.max_rate_hz`.
- **Acceptance:**
  - **AC-CNX-004A** Given an armed pinch-to-set-mass binding, When a synthetic pinch of value 0.5 occurs, Then the object mass changes per the mapping and the application is journalled.
  - **AC-CNX-004B** (negative) Given the hand becomes `lost`, When the next latch occurs, Then no further action is applied.
- **Verification:** integration — synthetic streams (`MOCK`); device — Quest 3 — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** Gesture recognition quality is `UNVERIFIED`; no `two_hand_confirm` input kind exists in the schema (Open questions).

### REQ-CNX-005 — Binding state machine, human arming and permission prompt
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX with `confirm: button`; two-hand allow is client code, NOT RUN) · **Milestone:** M-19 · **Provenance:** architect recommendation (`generated-connector.schema.json` → `state`, `permission`; THREAT_MODEL §3.6)
- **Intent:** A binding can move to the state in which it acts only through a visible human decision that states exactly what is being allowed.
- **Actor / trigger:** A binding is proposed, passes dry run, and a user chooses to arm it.
- **Preconditions:** Binding validated (REQ-CNX-001, REQ-CNX-002).
- **Behaviour:** The system SHALL allow only the transitions `proposed → dry_run_passed → armed → disarmed` and `revoked` from any state, SHALL execute actions only in `armed`, SHALL require a permission prompt that is shown to a present human and states in plain words the target, driver and version, each action, each range, the rate limit, the watchdog time and the expiry, and SHALL record `permission.granted_by: "human"`, `granted_at` and `scope` only when the user confirms with a two-hand or button confirm, never from a model or script.
- **Errors and negative cases:** No path moves a binding to `armed` without `dry_run_passed` and a human confirmation; an authoring component cannot confirm. Changing any binding field returns it to `proposed`. A binding that was `armed` and is then edited, expired, disarmed by global stop (REQ-CNX-007) or revoked, does not return to `armed` on its own. The prompt text is generated by trusted code from the validated fields, not written by the author.
- **Data contract:** `generated-connector.schema.json` → `state`, `permission`; audit events (REQ-CNX-010).
- **Acceptance:**
  - **AC-CNX-005A** Given a binding in `dry_run_passed`, When a human confirms the prompt, Then it becomes `armed`, with `permission.granted_by: "human"` and a scope matching the prompt text.
  - **AC-CNX-005B** (negative) Given a binding in `proposed`, When an arm command arrives from a script or model, Then it is refused and state is unchanged.
  - **AC-CNX-005C** (negative) Given an armed binding, When any of its fields is edited, Then it returns to `proposed` and executes no action.
- **Verification:** unit and integration — development host; device — Quest 3 prompt readability — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** The schema does not forbid illegal transitions or require `permission` in `armed`; the host must enforce it (Open questions).

### REQ-CNX-006 — Rate limits, range limits and a watchdog timeout
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX) · **Milestone:** M-19 · **Provenance:** architect recommendation (`limits`; DIFFERENTIATION §3.2 "output clamps, rate limits, watchdog retained")
- **Intent:** An armed binding cannot flood, overshoot or keep acting after its input has gone.
- **Actor / trigger:** An armed binding receives input.
- **Preconditions:** `limits.max_rate_hz` and `limits.watchdog_timeout_s` are present; each action has a declared range.
- **Behaviour:** The system SHALL drop inputs above `max_rate_hz` (counting them), SHALL reject (not clamp) any action value outside the action's declared range and any `output_clamps` entry, and SHALL, when no valid input arrives for `watchdog_timeout_s`, move the target to the driver's declared safe value, move the binding to `disarmed`, and show why. Numeric limits for each driver are declared by the driver and checked at review; values are `TBD - needs measurement (M-19)`.
- **Errors and negative cases:** A binding without `limits` fails validation. Client disconnect counts as input loss. A watchdog expiry is recorded and is never retried automatically. No setting lifts a driver's declared range.
- **Data contract:** `generated-connector.schema.json` → `limits.max_rate_hz`, `watchdog_timeout_s`, `output_clamps`.
- **Acceptance:**
  - **AC-CNX-006A** Given `max_rate_hz` 10 and an input burst at 100 Hz, When processed over 1 s, Then at most 10 actions are applied and the rest counted as dropped.
  - **AC-CNX-006B** (negative) Given input that stops for longer than the watchdog time, When the timeout passes, Then the target returns to the safe value and the binding is `disarmed`.
  - **AC-CNX-006C** (negative) Given an out-of-range output value, When it reaches the host, Then it is rejected and logged.
- **Verification:** unit and integration — synthetic streams on the development host — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** Safe values for device drivers (M-20) are device-specific and decided at driver review.

### REQ-CNX-007 — Global stop disarms every binding immediately
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX; stop from the headset NOT RUN) · **Milestone:** M-19 · **Provenance:** owner requirement (CON-05); architect recommendation (shares REQ-XRI-009)
- **Intent:** Anyone present can end all binding activity at once.
- **Actor / trigger:** The shared stop event of REQ-XRI-009 (controller button, two-open-palms gesture, desktop key, host operator, disconnect, watchdog); or a stop command in the connector UI.
- **Preconditions:** none — honoured in every state and from every connected client.
- **Behaviour:** The system SHALL, within one control step of a stop, move every `armed` binding to `disarmed`, return targets to their declared safe values, cancel pending dry runs, and require a fresh human arming (REQ-CNX-005) before any binding acts again; the stop SHALL be the same event as the proxy emergency stop and not a separate mechanism.
- **Errors and negative cases:** A binding cannot ignore, delay or re-arm itself after a stop. Stop works when the model service, network or any driver is unavailable. For M-20 devices the stop also sends the driver's declared stop command; failure to confirm it is reported as `inconclusive`, not success.
- **Data contract:** `wire-message.schema.json` → `Estop`; `generated-connector.schema.json` → `state`.
- **Acceptance:**
  - **AC-CNX-007A** Given three armed bindings, When a stop arrives, Then by the next control step all are `disarmed` and no action is applied.
  - **AC-CNX-007B** (negative) Given a stopped session, When binding input keeps arriving, Then no action is applied until a human re-arms.
- **Verification:** integration — headless harness; device — Quest 3 — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** Shares the false-trigger risk of the palm gesture noted in `specs/xr-interactions`.

### REQ-CNX-008 — Dry run before arming
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX) · **Milestone:** M-19 · **Provenance:** architect recommendation (CON-04; `verification.kind: "dry_run"`)
- **Intent:** The user and the system see what a binding would do before it can do it.
- **Actor / trigger:** The user requests a dry run of a `proposed` binding.
- **Preconditions:** Binding validated.
- **Behaviour:** The system SHALL run each binding's actions against a mock driver or a throwaway simulation copy that has no effect on the live scene or any device, using sample inputs across the declared input range, SHALL show the resulting action values, rates and any rejections, SHALL record a `verification` entry `kind: "dry_run"` with `result` and evidence, and SHALL set `dry_run_passed` only when no value breached a limit and every action responded.
- **Errors and negative cases:** A dry run never touches the live run or a device, even for a device binding (M-20). A failed or `inconclusive` dry run leaves the binding `proposed`. A dry run is repeated after any edit.
- **Data contract:** `generated-connector.schema.json` → `verification[]`, `state`.
- **Acceptance:**
  - **AC-CNX-008A** Given a valid binding, When dry-run, Then a `dry_run` verification with `pass` is recorded and state is `dry_run_passed`, with the live scene unchanged.
  - **AC-CNX-008B** (negative) Given a binding that would drive an action beyond range for some input, When dry-run, Then the result is `fail` and state stays `proposed`.
- **Verification:** integration — development host — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** A dry run against a mock driver shows the binding, not the device's real behaviour (see REQ-CNX-009).

### REQ-CNX-009 — Receipts and before/after verification for device actions
- **Status:** PROPOSED (IMPLEMENTED against the MOCK instrument, TESTED_ON_LINUX; no real device) · **Milestone:** M-20 · **Provenance:** owner requirement (CON-04, VIS-07); architect recommendation
- **Intent:** An action on an external device is claimed to have worked only if something shows it did.
- **Actor / trigger:** An armed device binding applies an action.
- **Preconditions:** Driver declares how to obtain a receipt (the device or host application's acknowledgement) and an observable state to compare.
- **Behaviour:** The system SHALL record, for each device action, a receipt from the driver and, where the driver declares an observable, a before and after observation, as `verification` entries `receipt` and `before_after_observation` with `pass`, `fail` or `inconclusive`, and SHALL show the user "sent" and "confirmed" as different states.
- **Errors and negative cases:** A missing receipt or an unobservable state is `inconclusive`, never `pass`. A `fail` disarms the binding. The system never says a device "did" something it only sent a command to.
- **Data contract:** `generated-connector.schema.json` → `verification[]` (`receipt`, `before_after_observation`).
- **Acceptance:**
  - **AC-CNX-009A** Given an armed MIDI binding that sends a note, When the driver reports a receipt and a host-side observer sees the note, Then both records are `pass`.
  - **AC-CNX-009B** (negative) Given no receipt within the driver's declared time, When assessed, Then the record is `inconclusive` and the UI says "sent, not confirmed".
- **Verification:** integration with a loopback or virtual device; device trial with the first real low-risk device — evidence in `.sdd/changes/<M-20 change>/evidence.md`
- **Risk / assumption:** Many devices give no receipt; those drivers are not eligible for the first device.

### REQ-CNX-010 — Append-only audit log
- **Status:** PROPOSED (IMPLEMENTED, TESTED_ON_LINUX; local, unsigned log) · **Milestone:** M-19 · **Provenance:** architect recommendation (THREAT_MODEL §3.6 "audit log"; ADR-0008)
- **Intent:** Afterwards, anyone can see who proposed, reviewed, armed and stopped what, and what each action did.
- **Actor / trigger:** Any binding event.
- **Preconditions:** A session directory exists.
- **Behaviour:** The system SHALL append one line per event — proposal (with author kind and digest), validation result, dry run, permission prompt and its answer, state change with reason, every action applied (value, binding id, `sim_step` or host time), dropped or rejected input, watchdog expiry, stop, receipt and verification — to a file that the system only appends to, and SHALL include in every line a schema version and the binding digest.
- **Errors and negative cases:** The log has no update or delete operation in the application; a write failure disarms all bindings and shows the reason. Free text from authors is stored escaped. Secrets are never logged. The log records what was commanded, not that a real-world effect occurred (see REQ-CNX-009).
- **Data contract:** audit line schema (none yet; Open questions); journal conventions per ADR-0008.
- **Acceptance:**
  - **AC-CNX-010A** Given a full arm-act-stop cycle, When the log is read, Then each event appears once in order with the binding digest.
  - **AC-CNX-010B** (negative) Given a log-write failure, When a binding tries to act, Then it is disarmed and no action is applied.
- **Verification:** unit and integration — development host — evidence in `.sdd/changes/<M-19 change>/evidence.md`
- **Risk / assumption:** Append-only is enforced by the application; a local user can still edit the file (accepted residual risk, THREAT_MODEL §5).

### REQ-CNX-011 — First device is low-risk; physical robot actuation stays parked
- **Status:** PROPOSED (IMPLEMENTED: low-risk MOCK device and refusals, TESTED_ON_LINUX; real device NOT RUN and needs owner approval; driver review pending) · **Milestone:** M-20 · **Provenance:** owner requirement (CON-03, CON-06 parked); architect recommendation (MILESTONES M-20)
- **Intent:** External actuation starts where a mistake costs nothing physical, and anything that can move a body waits for its own safety decision.
- **Actor / trigger:** M-20 begins; or a request to bind a robot or an actuator.
- **Preconditions:** M-19 evidence exists; driver review process defined.
- **Behaviour:** The system SHALL admit as its first external device only one whose worst-case action cannot cause physical harm or damage and that is reversible and observable (for example a MIDI instrument producing sound at a bounded volume), SHALL record the device's risk classification and reviewer in the driver manifest, and SHALL refuse any binding whose `target.kind` is `physical_robot`, or whose driver is not classified low-risk, until a separate safety case and an owner decision are recorded under `.sdd/context/DECISIONS.md`.
- **Errors and negative cases:** `target.kind: "physical_robot"` is rejected at validation in this milestone. Bluetooth, serial or network devices that move things (a gimbal, a motor) are not admitted as the first device. A device whose stop cannot be confirmed (REQ-CNX-007) is not admitted.
- **Data contract:** `generated-connector.schema.json` → `target.kind`, `driver_id`; driver manifest (Open questions).
- **Acceptance:**
  - **AC-CNX-011A** Given a MIDI driver classified low-risk and reviewed, When a binding targets it, Then it is accepted for dry run.
  - **AC-CNX-011B** (negative) Given a binding with `target.kind: "physical_robot"`, When validated, Then it is rejected with "requires a separate safety case and owner decision".
  - **AC-CNX-011C** (negative) Given a gimbal driver without a recorded safety case, When a binding targets it, Then it is rejected.
- **Verification:** unit and contract — development host; device trial with one low-risk device — evidence in `.sdd/changes/<M-20 change>/evidence.md`
- **Risk / assumption:** Whether Quest Browser or the host can reach the chosen device is `UNVERIFIED`; host-side drivers are the planned route.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-CNX-01 | Generated code executed by the system | 0 paths; static check plus review | Static scan of binding path, review record |
| NFR-CNX-02 | Actions applied by a binding not in state `armed` | 0 | Journal scan |
| NFR-CNX-03 | Global stop reaction | ≤ 1 control step after receipt | Step-stamped integration test |
| NFR-CNX-04 | Actions beyond declared range applied | 0; each rejected and logged | Fuzz test with out-of-range inputs |
| NFR-CNX-05 | Watchdog disarm time | ≤ `watchdog_timeout_s` + tolerance `TBD - needs measurement (M-19)` | Input-silence test |
| NFR-CNX-06 | Audit completeness | Every state change and applied action has one line | Log-to-journal comparison |
| NFR-CNX-07 | Honest wording | "sent" and "confirmed" never conflated; no "controlled the device" without a receipt | Automated string scan and review |
| NFR-CNX-08 | Physical robot bindings accepted | 0 until a safety case and owner decision exist | Validation test |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-CNX-001 | CON-02, CON-04 | M-19 | unit, contract | IMPLEMENTED; TESTED_ON_LINUX (test_refusals: schema rejects a `code` field) (2026-12-01) |
| REQ-CNX-002 | CON-02, CON-03 | M-19 | unit, contract | IMPLEMENTED; TESTED_ON_LINUX (test_refusals: undeclared action, unknown driver) (2026-12-01) |
| REQ-CNX-003 | XR-13, CON-01 | M-19 | integration, device | IMPLEMENTED; TESTED_ON_LINUX (host, desktop); VR board device NOT RUN (2026-12-01) |
| REQ-CNX-004 | CON-07, CON-02 | M-19 | integration, device | TESTED_ON_LINUX for `pinch` only (synthetic hand stream, MOCK; other gesture kinds refused as not built); device NOT RUN (2026-12-01) |
| REQ-CNX-005 | CON-02, CON-04 | M-19 | unit, integration, device | IMPLEMENTED; TESTED_ON_LINUX (button confirm, digest, 30 min expiry); two-hand allow device NOT RUN (2026-12-01) |
| REQ-CNX-006 | CON-02, CON-05 | M-19 | unit, integration | IMPLEMENTED; TESTED_ON_LINUX (range rejected not clamped, rate limit, watchdog) (2026-12-01) |
| REQ-CNX-007 | CON-05 | M-19 | integration, device | IMPLEMENTED; TESTED_ON_LINUX (estop disarms all, all-notes-off); headset stop NOT RUN (2026-12-01) |
| REQ-CNX-008 | CON-04 | M-19 | integration | IMPLEMENTED; TESTED_ON_LINUX (2026-12-01) |
| REQ-CNX-009 | CON-04, VIS-07 | M-20 | integration, device | IMPLEMENTED against the MOCK instrument; TESTED_ON_LINUX; no real device (2026-12-01) |
| REQ-CNX-010 | CON-04, CON-05 | M-19 | unit, integration | IMPLEMENTED; TESTED_ON_LINUX (connector-audit@1.1.0, binding digest) (2026-12-01) |
| REQ-CNX-011 | CON-03 | M-20 | unit, contract, device | IMPLEMENTED (MOCK low-risk device, refusals); TESTED_ON_LINUX; real device NOT RUN, owner approval and driver review pending; physical robot refused (2026-12-01) |

## Open questions

1. There is no schema for a driver manifest (declared actions, parameter ranges, safe values, risk class, review record); REQ-CNX-002, 006 and 011 depend on one.
2. `generated-connector.schema.json` allows any `state` value and does not require `permission` when `state` is `armed`, nor forbid illegal transitions; the host must enforce REQ-CNX-005, and the schema could add a conditional rule.
3. The schema has no input kind for a two-hand confirm and no field for an expiry on a permission; REQ-CNX-005's prompt states one, so a `permission.expires_at` field is recommended.
4. There is no schema for audit-log lines; a small `binding-audit-event` contract would let REQ-CNX-010 be checked by a contract test.
5. `verification[].kind` has `receipt` and `before_after_observation`, but a receipt's source (driver acknowledgement versus host observer) is not distinguished.
6. Whether a binding may target both a simulated object and a device at once is not allowed here (one `target`); this is likely the right limit and is recorded for the owner.
7. Device access route (browser or host-side driver) for the first device is decided at the start of M-20.
