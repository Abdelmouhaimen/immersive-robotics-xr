# XR interactions — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `XRI` · **Owner role:** interaction engineer (host physics + XR client) · **Milestones:** M-05 · **Capabilities covered:** XR-02, XR-03, XR-04, XR-18, ROB-04, CON-05
**Related:** ADR-0005 (contact model), ADR-0003 (step latching), ADR-0008 (replay) · `specs/api-contracts/contact-mapping.schema.json`, `interaction-event.schema.json`, `xr-input-sample.schema.json`, `wire-message.schema.json`, `specs/scenario-engine/perturbation.schema.json` · `docs/architecture/CONVENTIONS.md`

**Standing rule for this module.** A headset reports where a hand is, not how hard it pushes. Every force in this module is produced by a model inside the simulation and is labelled `ESTIMATED`. Parameter values quoted from ADR-0005 (5 N ceiling, 0.05 kg proxy, 1.0 m/s speed limit) are placeholders until calibration in M-05.

**Platform facts, unverified on device** (documentation read 2026-11-11): hand joints update at about 30 Hz by default; a 60 Hz fast-motion mode exists natively with no known web control; WebXR exposes no tracking-confidence value, only joint poses that may be null and an `emulatedPosition` flag; simultaneous hands and controllers are reported as shipped in Quest Browser. M-02 records what is actually observed.

## Scope
- **In scope:** turning tracked hand and controller poses into bounded physical contact with the robot; proxies; the force-limited coupling; guard rails and their events; per-side input mode; emergency stop; the contact overlay; interaction events; capturing a push as a repeatable perturbation; desktop-pointer input for development; contact-mapping versioning and calibration.
- **Out of scope:** grasping, lifting and throwing objects (`specs/object-authoring`); transport, frame conversion and calibration records (`specs/xr-runtime`); fall and recovery detection and replay checking (`specs/evaluation`); the robot model manifest (`specs/robot-microduck`); gesture-bound controls (`specs/connectors`).

## Requirements

### REQ-XRI-001 — Input is validated, then latched at a step boundary
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0003 §4, ADR-0005)
- **Intent:** Tracked input affects physics only at a recorded simulation step, so an embodied run can be re-executed.
- **Actor / trigger:** Host receives an `xr_input` message from a participant.
- **Preconditions:** Session established; scenario has `embodied.enabled = true` and the sample's source is in `embodied.allowed_sources`.
- **Behaviour:** The system SHALL schema-validate each sample, stamp `t_host_ns`, and at the next step boundary apply only the newest valid sample, writing to the journal the `sim_step` at which it was latched and the proxy targets actually applied after guard rails.
- **Errors and negative cases:** Invalid sample → discarded, counted, `error` returned. Sample from an observer or from a source not allowed by the scenario → discarded. Samples superseded before a boundary are counted as dropped, not applied late.
- **Data contract:** `xr-input-sample.schema.json` (`seq`, `t_host_ns`, `latched_sim_step`); journal line per latch.
- **Acceptance:**
  - **AC-XRI-001A** Given a recorded input stream, When the run is re-executed from its journal on the same machine, Then the final-state digest is bitwise identical.
  - **AC-XRI-001B** (negative) Given a scenario with `embodied.enabled = false`, When input arrives, Then no proxy exists and nothing is latched.
- **Verification:** integration — headless, recorded and synthetic streams on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Journal growth at input rate is unmeasured (ADR-0008).

### REQ-XRI-002 — Proxies are ordinary bodies in the authoritative simulation
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 §1)
- **Intent:** Hand and controller contact is resolved by the same solver that simulates the robot.
- **Actor / trigger:** A side's input mode becomes `hand` or `controller` while embodied input is enabled.
- **Preconditions:** A contact mapping is bound to the run.
- **Behaviour:** The system SHALL create, for each proxy the contact mapping declares for the active source (initially palm and index fingertip for a hand, tip for a controller), one dynamic rigid body in the host's MuJoCo model with the declared shape, size, mass and friction, with gravity compensated, and SHALL publish its pose in `state_snapshot` like any other body.
- **Errors and negative cases:** Mapping declares a proxy whose `attach_to` point is absent from the input (joint null) → that proxy is disengaged per REQ-XRI-007. No client-side collision or force computation exists.
- **Data contract:** `contact-mapping.schema.json` → `proxies[]`; `interaction-event.schema.json` → `source.proxy_id`.
- **Acceptance:**
  - **AC-XRI-002A** Given mapping v1 and a tracked right hand, When the run starts, Then the scene contains the declared right-hand proxy bodies with the declared masses.
  - **AC-XRI-002B** (negative) Given no tracked source on the left side, When the run starts, Then no left proxy collides with anything.
- **Verification:** unit and integration — headless on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Small light proxies against a 0.74 kg robot may oscillate or tunnel; fallbacks in ADR-0005 (larger shapes, lower stiffness, weld-constraint variant, sub-stepping).

### REQ-XRI-003 — Force-limited coupling
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 §2–3)
- **Intent:** The force a person can transmit to the robot has a stated, tested ceiling.
- **Actor / trigger:** Every physics step while a proxy is engaged.
- **Preconditions:** Proxy engaged; target pose latched.
- **Behaviour:** The system SHALL drive each engaged proxy toward its target with a spring-damper force using the mapping's `stiffness_n_per_m` and `damping_n_s_per_m`, clamped in magnitude to `max_force_n`, and SHALL emit a `saturated` interaction event on the first step the clamp is active in an interaction and set `proxy.saturated = true` on events while it remains active.
- **Errors and negative cases:** No setting, profile or debug flag removes the ceiling. A mapping without `max_force_n` fails schema validation and cannot be loaded.
- **Data contract:** `contact-mapping.schema.json` → `coupling`; `interaction-event.schema.json` → `phase: "saturated"`, `proxy.coupling_force_n`, `proxy.saturated`.
- **Acceptance:**
  - **AC-XRI-003A** Given a proxy whose target is driven 0.2 m into a fixed wall, When 2 s are simulated, Then the sustained contact force on the wall never exceeds `max_force_n` beyond the calibrated tolerance (`TBD - needs measurement (M-05)`).
  - **AC-XRI-003B** (negative) Given a proxy at `max_target_speed_mps` striking a free test mass, When the impact completes, Then the delivered impulse is within the bound predicted from proxy mass, speed and ceiling.
- **Verification:** unit and integration — synthetic tests on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Tolerance on the ceiling depends on solver behaviour and is measured, not assumed.

### REQ-XRI-004 — The robot has push-target shapes that change nothing else
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 "The robot must have something to touch"); platform fact (upstream walking model has collision geometry on the feet only — read from upstream, not yet loaded)
- **Intent:** A proxy can touch the trunk and head without altering how the policy walks.
- **Actor / trigger:** Model compilation for a run with embodied input or objects.
- **Preconditions:** Robot manifest lists the modification under `local_modifications` and the bodies under `collision.pushable_bodies` (owned by `specs/robot-microduck`).
- **Behaviour:** The system SHALL add collision shapes to the trunk and head on a dedicated collision bit such that they collide only with proxies and spawned objects, never with the floor or the robot itself, and with no proxy and no object present a run on the modified model SHALL be step-for-step identical to the same run on the unmodified model.
- **Errors and negative cases:** Identity test fails → embodied input is disabled for that model and the defect is reported; the modified model is not used for evaluation.
- **Data contract:** `robot-model.schema.json` → `local_modifications`, `collision.pushable_bodies`.
- **Acceptance:**
  - **AC-XRI-004A** Given the same scenario and seed, When run on modified and unmodified models with no proxy present, Then every step's state digest matches.
  - **AC-XRI-004B** (negative) Given a proxy pressed against the head, When contacts are listed, Then no contact pairs a push-target shape with the floor or with another robot geom.
- **Verification:** integration — headless on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Which upstream model variant each policy was trained on is settled in M-01.

### REQ-XRI-005 — Guard rail: target speed limit
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 guard rails)
- **Intent:** A fast hand movement is limited and reported, never converted into a large invented force.
- **Actor / trigger:** A latched target that implies speed above `max_target_speed_mps`.
- **Preconditions:** Proxy engaged.
- **Behaviour:** The system SHALL limit the proxy target's speed to `max_target_speed_mps`, set `proxy.rate_limited = true` on interaction events for the affected steps, and cause the client to show "push limited" while limiting is active.
- **Errors and negative cases:** Limiting never raises the force ceiling. Sustained limiting longer than a threshold `TBD - needs measurement (M-05)` is counted per run in the manifest.
- **Data contract:** `contact-mapping.schema.json` → `safety.max_target_speed_mps`; `interaction-event.schema.json` → `proxy.rate_limited`, `proxy.target_speed_mps`.
- **Acceptance:**
  - **AC-XRI-005A** Given a synthetic target moving at 3× the limit, When it passes through the robot, Then the proxy target speed never exceeds the limit and events carry `rate_limited: true`.
  - **AC-XRI-005B** (negative) Given the same sequence, When contact forces are read, Then none exceeds the ceiling.
- **Verification:** integration — synthetic streams on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** With hands sampled near 30 Hz, quick slaps will usually be limited; controllers are the precise instrument for sharp prods (ADR-0002).

### REQ-XRI-006 — Guard rail: target jump (teleport)
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 guard rails)
- **Intent:** A tracking glitch or re-acquisition cannot yank a proxy through the robot.
- **Actor / trigger:** The target moves more than `teleport_distance_m` between consecutive latched samples.
- **Preconditions:** Proxy engaged.
- **Behaviour:** The system SHALL disengage the proxy (it stops colliding and is moved with the target), emit `disengaged_teleport`, and re-engage it only when its shape overlaps no body.
- **Errors and negative cases:** Target re-appears inside the robot → proxy stays disengaged until it is outside; the overlay shows it as inactive.
- **Data contract:** `contact-mapping.schema.json` → `safety.teleport_distance_m`; `interaction-event.schema.json` → `phase: "disengaged_teleport"`.
- **Acceptance:**
  - **AC-XRI-006A** Given a synthetic jump of 2× the threshold across the robot, When it is latched, Then a `disengaged_teleport` event is written and the robot's velocity is unchanged by that step.
  - **AC-XRI-006B** (negative) Given the target then rests inside the trunk, When 1 s passes, Then no contact force is produced.
- **Verification:** integration — synthetic streams on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Threshold value is a placeholder until device data exists.

### REQ-XRI-007 — Guard rail: tracking loss and stale input
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 guard rails, ADR-0004 §7)
- **Intent:** When the system does not know where the hand is, it stops pushing.
- **Actor / trigger:** A source reports `lost` or null poses; or the newest input is older than `stale_input_s`.
- **Preconditions:** Proxy engaged.
- **Behaviour:** The system SHALL hold the proxy at its last target for at most `tracking_loss_hold_s` after tracking is lost and then disengage it with `disengaged_tracking_lost`, and SHALL disengage immediately with `disengaged_stale_input` when the newest input's estimated age exceeds `stale_input_s`; samples whose tracking state is `emulated` SHALL be treated as lost for engagement purposes.
- **Errors and negative cases:** Poses are never extrapolated across a gap. The gap duration is recorded in `tracking.gap_ms`.
- **Data contract:** `contact-mapping.schema.json` → `safety.tracking_loss_hold_s`, `safety.stale_input_s`; `interaction-event.schema.json` → `tracking`; `common.schema.json` → `TrackingState`.
- **Acceptance:**
  - **AC-XRI-007A** Given input that turns `lost` mid-push, When the hold time elapses, Then the proxy disengages, the event is written, and contact force falls to zero.
  - **AC-XRI-007B** (negative) Given input that stops arriving, When `stale_input_s` passes, Then `disengaged_stale_input` is written without waiting for the hold time.
- **Verification:** integration — synthetic streams on the development host; device observation of real occlusion — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** WebXR gives no confidence value, so a partly occluded hand may look tracked (doc-read, unverified on device); treating `emulated` as lost is conservative and reviewed after M-02.

### REQ-XRI-008 — Per-side input mode and switching
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** owner requirement (DEC-010, XR-02, XR-03, XR-04)
- **Intent:** Bare hands and controllers are both supported, and changing between them never produces a stray push.
- **Actor / trigger:** A side's reported `mode` changes between `none`, `hand` and `controller`.
- **Preconditions:** Embodied input enabled.
- **Behaviour:** The system SHALL keep, for each side independently, at most one active source, and on a mode change SHALL disengage that side's proxies, replace them with the new source's proxies, and re-engage only under the rule of REQ-XRI-006.
- **Errors and negative cases:** Both hand and controller reported for one side in one sample → the sample's declared `mode` decides; the other is ignored. The left and right sides may use different modes at once.
- **Data contract:** `xr-input-sample.schema.json` → `SideInput.mode`; `interaction-event.schema.json` → `source.kind`, `source.side`.
- **Acceptance:**
  - **AC-XRI-008A** Given a hand pressing the robot, When the user picks up a controller on that side, Then the hand proxies disengage and a controller proxy appears without any force above the ceiling.
  - **AC-XRI-008B** (negative) Given a mode change while the new source's pose is inside the robot, When it is latched, Then the new proxy stays disengaged until outside.
- **Verification:** integration — synthetic streams; device — Quest 3 — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** How Quest Browser reports hands and controllers together is unverified on device (M-02). A mode-switch disengage has no dedicated event phase yet (Open questions).

### REQ-XRI-009 — Emergency stop
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** owner requirement (XR-04, CON-05)
- **Intent:** Anyone present can halt all embodied input instantly.
- **Actor / trigger:** Controller stop button; both open palms held facing forward; desktop key; host operator; client disconnect; watchdog.
- **Preconditions:** none — honoured in every state and from every connected client.
- **Behaviour:** The system SHALL, within one control step of receiving or generating an `estop`, disengage every proxy, emit `disengaged_estop` for each, pause the run, and require an explicit resume before any proxy can engage again.
- **Errors and negative cases:** A participant's socket closing generates an internal `estop` with reason `client_disconnect`. The two-palms gesture needs both hands tracked for a dwell time `TBD - needs measurement (M-05)`; when hands are not tracked the button and key remain available.
- **Data contract:** `wire-message.schema.json` → `Estop.reason`; `interaction-event.schema.json` → `phase: "disengaged_estop"`.
- **Acceptance:**
  - **AC-XRI-009A** Given a proxy pushing the robot, When `estop` arrives, Then by the next control step no proxy contact force exists and `run_status` reports paused.
  - **AC-XRI-009B** (negative) Given a paused-by-stop run, When input keeps arriving, Then no proxy engages until resume.
- **Verification:** integration — headless test harness; device — Quest 3 gesture and button — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** False positives and misses of the palm gesture are unknown until tried on device.

### REQ-XRI-010 — Contact overlay
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** owner requirement (XR-18); architect recommendation (ADR-0005 "What the user sees", ADR-0003 §6)
- **Intent:** The user can see what the contact model is doing and how good the tracking is.
- **Actor / trigger:** Any time embodied input is enabled.
- **Preconditions:** Immersive or desktop view active.
- **Behaviour:** The system SHALL draw the user's tracked hand or controller at its tracked pose every frame, the proxy at its host-reported pose, a line between them when they are more than a threshold apart (`TBD - needs measurement (M-05)`), a numeric readout of the host-reported contact force on the robot prefixed "≈" and suffixed "N, estimated", and a per-side tracking indicator (tracked / emulated / lost / disengaged with reason).
- **Errors and negative cases:** The readout shows only host values; the client computes no force. Controller vibration or sound on contact, if enabled, is triggered only by host contact events, carries no physical meaning and is never logged as a result. No host value this frame → readout blank, not the last number.
- **Data contract:** `StateSnapshot` body poses; `wire-message.schema.json` → type `interaction_feedback` (payload: see Open questions).
- **Acceptance:**
  - **AC-XRI-010A** Given a saturated push, When the overlay is drawn, Then the tether is visible and the readout equals the host-logged force for that step within display rounding.
  - **AC-XRI-010B** (negative) Given tracking is lost, When the overlay is drawn, Then the indicator reads lost and no force readout is shown.
- **Verification:** integration (automated UI test) — desktop build; device observation — Quest 3 — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Readability of small text near the hand in the headset is untested.

### REQ-XRI-011 — Interaction events, and every force labelled as an estimate
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** owner requirement (CLAUDE.md hard rule on pose versus force; ROB-04); architect recommendation (ADR-0005 "What may and may not be claimed")
- **Intent:** Each touch is recorded from first contact to release, and no reader can mistake its forces for measurements.
- **Actor / trigger:** Solver contact between a proxy and a robot body begins, continues or ends.
- **Preconditions:** Run in progress.
- **Behaviour:** The system SHALL write `contact_begin`, periodic `contact_sustain` and `contact_end` events sharing one `interaction_id`, each with target body, contact point and normal in `W`, the solver contact force on the robot, cumulative impulse, peak force, `estimate.label = "ESTIMATED"`, `estimate.method = "solver_contact_force"` and the contact mapping id and version; and every user-visible string or report field showing such a force SHALL carry the word "estimated" and the mapping id and version.
- **Errors and negative cases:** The words "measured" and "user pushed with" never appear next to an embodied force. Scripted forces are labelled `SCRIPTED_EXACT` and reported in separate rows from embodied ones.
- **Data contract:** `interaction-event.schema.json` (all of `estimate`, `contact`, `tracking`); `evaluation-run.schema.json` → `disturbance_sources`.
- **Acceptance:**
  - **AC-XRI-011A** Given one push and release, When the journal is read, Then it holds one `contact_begin`, at least one `contact_sustain` and one `contact_end` with the same `interaction_id`, all schema-valid.
  - **AC-XRI-011B** (negative) Given all UI strings and report templates, When scanned automatically, Then none shows an embodied force without the estimated label and mapping reference.
- **Verification:** integration and contract — headless on the development host; automated string scan — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** `contact_sustain` cadence is a design value (`TBD - needs measurement (M-05)`, balancing journal size and resolution).

### REQ-XRI-012 — Push capture: an interaction becomes a repeatable perturbation
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005 "Turning a demonstrated push into a test case")
- **Intent:** A push performed by hand can be re-applied to any policy and seed.
- **Actor / trigger:** User or operator selects a completed interaction and chooses "capture as test case".
- **Preconditions:** The interaction's run is complete and its replay check did not report `mismatch`.
- **Behaviour:** The system SHALL export the interaction's logged force history as a `force_profile` perturbation (force vector and application point in the body frame at a fixed `sample_period_s`, start time, `direction_frame`, and `origin` naming source run, source event, mapping id and version), which passes the scenario compiler's validation like any other perturbation.
- **Errors and negative cases:** Interaction longer than the schema's sample limit, or with forces beyond the robot's bounds → export refused with the reason. The exported case is described as "the same force history", never as "the same person pushing again": it is applied open-loop regardless of how the robot then moves.
- **Data contract:** `perturbation.schema.json` → `ForceProfile`.
- **Acceptance:**
  - **AC-XRI-012A** Given a captured push replayed on the same seed and policy, When the journals are compared, Then the applied force history equals the recorded one sample for sample.
  - **AC-XRI-012B** (negative) Given an interaction from a run marked `mismatch`, When capture is requested, Then it is refused.
- **Verification:** integration — headless on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Resampling from physics step to `sample_period_s` must preserve impulse; tolerance `TBD - needs measurement (M-05)`.

### REQ-XRI-013 — Contact mapping is versioned and calibrated
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (ADR-0005; `contact-mapping.schema.json`)
- **Intent:** An estimated force always refers to one exact, tested set of model parameters.
- **Actor / trigger:** A run with embodied input starts; a mapping file is edited.
- **Preconditions:** Mapping file validates against its schema.
- **Behaviour:** The system SHALL bind exactly one contact mapping (id and version) to each embodied run and record it in the manifest, SHALL refuse to load a mapping whose content differs from a previously recorded mapping with the same id and version, and SHALL mark a mapping `CALIBRATED_IN_SIM` only after the ceiling, impact, guard-rail and identity tests of this module pass for that version.
- **Errors and negative cases:** Embodied run with an `UNCALIBRATED` mapping is allowed for development and its manifest says so; such runs are excluded from reports by default with that reason shown. Different force "feels" (for example gentle, firm) are separate mapping versions, never an unbounded mode.
- **Data contract:** `contact-mapping.schema.json` (`version`, `calibration.status`); `evaluation-run.schema.json` → `contact_mapping`.
- **Acceptance:**
  - **AC-XRI-013A** Given mapping `v1@1.0.0`, When an embodied run completes, Then its manifest names that id and version.
  - **AC-XRI-013B** (negative) Given an edited mapping file with an unchanged version, When it is loaded, Then loading fails with a "content changed without version change" error.
- **Verification:** unit and integration — development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** Detecting content change needs a digest of each mapping version stored with the first run that used it (design detail).

### REQ-XRI-014 — Desktop pointer input is supported and labelled
- **Status:** PROPOSED · **Milestone:** M-05 · **Provenance:** architect recommendation (MILESTONES §2 stand-ins; ADR-0002 desktop viewer)
- **Intent:** The push pipeline can be developed and tested without a headset, without the result passing for a headset result.
- **Actor / trigger:** A desktop participant drags a pointer-driven proxy target in the viewer.
- **Preconditions:** Scenario allows `desktop_pointer`; mapping declares a proxy with `source: "desktop_pointer"`.
- **Behaviour:** The system SHALL drive a proxy from desktop pointer input through the same validation, latching, coupling and guard rails as headset input, with `source_device: "desktop_pointer"` on every sample and evidence label `MOCK` for the input in the run manifest.
- **Errors and negative cases:** Such runs never carry `TESTED_ON_QUEST` and never count toward the on-device protocol. Reports list them under their own source device.
- **Data contract:** `xr-input-sample.schema.json` → `source_device`; `evaluation-run.schema.json` → `xr_quality.source_device`, `evidence_labels`.
- **Acceptance:**
  - **AC-XRI-014A** Given a pointer push in the desktop viewer, When the run ends, Then interaction events exist with `source.kind: "desktop_pointer"` and the manifest carries `MOCK`.
  - **AC-XRI-014B** (negative) Given that run, When a report groups results, Then it does not appear in any row labelled as headset input.
- **Verification:** integration — desktop build and headless harness on the development host — evidence in `.sdd/changes/<M-05 change>/evidence.md`
- **Risk / assumption:** none.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-XRI-01 | Sustained contact force on the robot from any proxy | ≤ mapping `max_force_n` + tolerance `TBD - needs measurement (M-05)` | Synthetic wall test; scan of all recorded device sessions |
| NFR-XRI-02 | Impulse delivered by one proxy impact | Within the bound predicted from the mapping; tolerance `TBD - needs measurement (M-05)` | Synthetic free-mass test |
| NFR-XRI-03 | Emergency stop reaction | ≤ 1 control step after receipt | Integration test with step-stamped events |
| NFR-XRI-04 | On-device registration of slow hand pushes | Hit rate recorded for 10 scripted pushes; "usable" threshold `TBD - needs measurement (M-02)`, fixed before the M-05 gate | Device protocol sheet in `tests/device/` on Quest 3 |
| NFR-XRI-05 | On-device registration of controller pushes | Same, 10 scripted pushes | Same |
| NFR-XRI-06 | Input age at latch, reported per push | No threshold before measurement; p50 and p95 with clock uncertainty reported | `tracking.input_age_ms`, `xr_quality` |
| NFR-XRI-07 | Proxy stability | No sustained oscillation of a free proxy following a step target; criterion `TBD - needs measurement (M-05)` | Step-response test |
| NFR-XRI-08 | Embodied replay | Bitwise-identical final state on the same machine | Replay check (ADR-0008) |
| NFR-XRI-09 | Honest wording | 100 % of embodied forces shown with "estimated" and mapping reference | Automated scan of UI strings and report output |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-XRI-001 | ROB-04 | M-05 | integration | IMPLEMENTED; TESTED_ON_LINUX; TESTED_ON_QUEST (USB): 77,208 samples, 0 rejected; session replays (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRI-002 | XR-02, XR-03 | M-05 | unit, integration | IMPLEMENTED; TESTED_ON_LINUX; hand pushes TESTED_ON_QUEST (USB); fingertip and controller proxies, no palm (drift) (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRI-003 | XR-02, ROB-04, CON-05 | M-05 | unit, integration | IMPLEMENTED; TESTED_ON_LINUX (ceiling and impact bounds hold (E-1, E-2); mapping CALIBRATED_IN_SIM) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRI-004 | ROB-04 | M-05 | integration | IMPLEMENTED; TESTED_ON_LINUX (push targets bit-identical to unmodified model (sparse Jacobian)) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRI-005 | XR-02, CON-05 | M-05 | integration | IMPLEMENTED; TESTED_ON_LINUX; speed-zone variant 1.1.0 from Quest finding (spec lacks zone); push-limited display not itemised (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRI-006 | XR-04, CON-05 | M-05 | integration | IMPLEMENTED; TESTED_ON_LINUX (disengaged_teleport on synthetic trigger and in emulator) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRI-007 | XR-04, CON-05 | M-05 | integration, device | PARTIAL: tested synthetic and emulator; no tracking loss occurred on Quest (0 frames), device not exercised (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRI-008 | XR-02, XR-03, XR-04 | M-05 | integration, device | PARTIAL: hand and controller sources work; per-side switching rule not itemised (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRI-009 | XR-04, CON-05 | M-05 | integration, device | IMPLEMENTED: pad, controller B, Esc estop tested Linux and emulator; two open palms facing forward 0.3 s (client code, no automated test); device stop paths NOT RUN (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session, CHG-20261201-m08-m09-m14-m16-xr) (2026-12-01) |
| REQ-XRI-010 | XR-18 | M-05 | integration, device | PARTIAL: overlay, tether and "≈ N est." tags drawn in emulator only; not observed on device (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRI-011 | ROB-04, XR-18 | M-05 | integration, contract | PARTIAL: ESTIMATED label and mapping version on events and snapshots; periodic contact_sustain not journalled (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m09-objects) (reconciled 2026-12-01) |
| REQ-XRI-012 | ROB-04 | M-05 | integration | IMPLEMENTED; TESTED_ON_LINUX (push captured as force_profile scenario, run on 16 seeds) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRI-013 | XR-18, ROB-04 | M-05 | unit, integration | PARTIAL: versioned mappings, calibration tests, 1.0.0 archived; content-change refusal not evidenced (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRI-014 | XR-03 | M-05 | integration | PARTIAL: pointer drag applies capped force directly, not via proxy guard rails (drift); emulator input MOCK (evidence: CHG-20261122-m23-live-sandbox, CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |

## Open questions

1. `interaction-event.schema.json` has no phase for rate limiting or for a mode-switch disengage. This spec records rate limiting through `proxy.rate_limited`; a dedicated `rate_limited` phase (ADR-0005 names such an event) and a `disengaged_mode_switch` phase would make both visible when no contact is in progress.
2. `near_miss` exists as a phase, but the detection margin is not a field of the contact mapping. Either add a margin to `safety` or drop the phase until it is needed.
3. `wire-message.schema.json` lists `interaction_feedback` without a payload definition; REQ-XRI-010 needs per-proxy state (engaged, saturated, rate-limited, disengage reason) and the estimated force on the robot.
4. Whether hand pushes are usable at the measured joint rate, and so whether the fingertip proxy stays in mapping v1, is decided from M-02 and M-05 device data.
5. Orientation coupling (`rotational_stiffness_nm_per_rad`, `max_torque_nm`) is optional in the mapping; whether v1 constrains proxy orientation at all is a calibration decision.
6. The dwell time and exact pose of the two-open-palms stop gesture need a device trial to balance false triggers against missed stops.
