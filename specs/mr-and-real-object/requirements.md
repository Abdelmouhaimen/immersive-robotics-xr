# Mixed reality and real object — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented. Requirements for M-16 are additionally `DEFERRED — research`: they state what must be learned before anything is promised.
**Module code:** `MRO` · **Owner role:** XR engineer (XR client + host session) · **Milestones:** M-14 (passthrough and anchoring), M-16 (real objects, research) · **Capabilities covered:** XR-08, XR-09, XR-10, XR-11, XR-12, VIS-02, VIS-04, VIS-06
**Related:** ADR-0002 (WebXR client), ADR-0003 (host-authoritative physics), ADR-0005 (contact model), ADR-0008 (replay) · `docs/architecture/THREAT_MODEL.md` §3.5, §3.6 · `docs/architecture/CONVENTIONS.md` (frames `X`, `W`, `O:<id>`, `T_W_X`) · `specs/xr-runtime/requirements.md`, `specs/xr-interactions/requirements.md`, `specs/perception-realto-sim/requirements.md` · `docs/validation/EVIDENCE_RULES.md`

**Standing rule for this module.** The camera and the room are inputs to the view and, later, to proposals that a person confirms; they are not physics. Physics stays on the host and the real room is not collision geometry in M-14. A tracked or approximated real object is described with its uncertainty and the label `ESTIMATED`; no precision is claimed beyond a measured accuracy figure that does not yet exist. Passthrough is a visual aid and is not a safety system.

**Platform facts, unverified on device** (documentation and secondary reports read 2026-11-11): Quest Browser offers `immersive-ar` passthrough, plane detection and anchors; persistent anchors are reportedly limited to up to 8 per site; hands and controllers may be reported together; the headset-camera feed through `getUserMedia` is reportedly about 1280×960 and WebXR raw camera access is reportedly rejected; hand-tracking gives no confidence value. All of this is `UNVERIFIED` until observed on a Quest 3 with the browser and OS versions recorded.

## Scope
- **In scope:** requesting and leaving passthrough; anchoring the virtual bench to a real surface or floor point; persisting an anchor; stating what the real room is not; reminders about the physical environment; keeping data-mode and estimate labels visible; for research, a hand-relative approximation of a real held object, selecting and associating a real object with a virtual one, camera permission and privacy, uncertainty display, and research exit criteria.
- **Out of scope:** virtual object creation and throwing (`specs/object-authoring`); photo-to-terrain and segmentation models (`specs/perception-realto-sim`); recording of head, hand and video data (`specs/dataset-recording`); transport and calibration records (`specs/xr-runtime`); the real room as collision geometry (not planned for M-14; not specified here); gesture-bound controls (`specs/connectors`).

## Requirements

### REQ-MRO-001 — Passthrough starts only on explicit request
- **Status:** PROPOSED · **Milestone:** M-14 · **Provenance:** owner requirement (XR-08); architect recommendation (THREAT_MODEL §3.5)
- **Intent:** The user sees their room only when they ask to, and can leave it in one action.
- **Actor / trigger:** The user chooses "show my room" in the client menu.
- **Preconditions:** An immersive session is available; the browser reports support for `immersive-ar` (`UNVERIFIED` on device).
- **Behaviour:** The system SHALL start the default bench session as a fully virtual scene and SHALL enter passthrough only after an explicit user action, SHALL show a persistent indicator while passthrough is on, and SHALL return to the virtual scene on one action from the user without ending the run.
- **Errors and negative cases:** If `immersive-ar` is unsupported or the request is refused, the client says so and stays in the virtual scene; it does not retry silently. No scenario, author, model or remote message can turn passthrough on.
- **Data contract:** `wire-message.schema.json` `hello` `capabilities` (client-reported); journal manifest field naming the view mode (design detail).
- **Acceptance:**
  - **AC-MRO-001A** Given a new session, When it starts, Then passthrough is off and no `immersive-ar` request has been made.
  - **AC-MRO-001B** (negative) Given a scenario or model request containing "enable passthrough", When processed, Then passthrough stays off.
  - **AC-MRO-001C** Given passthrough on, When the user chooses "back to virtual", Then the run continues and the indicator disappears.
- **Verification:** integration — desktop build with emulator (`MOCK`); device — Quest 3 — evidence in `.sdd/changes/<M-14 change>/evidence.md`
- **Risk / assumption:** Passthrough support and exit behaviour in the web client are documentation-level facts, `UNVERIFIED` on device.

### REQ-MRO-002 — The virtual bench is anchored to a real surface or a floor point
- **Status:** PROPOSED · **Milestone:** M-14 · **Provenance:** owner requirement (XR-08, VIS-04)
- **Intent:** The robot's bench sits where the user put it in the room, at a stated height.
- **Actor / trigger:** In passthrough, the user places the bench on a detected surface or at a floor point.
- **Preconditions:** Passthrough on (REQ-MRO-001); plane detection available, or the floor point from the `local-floor` reference space.
- **Behaviour:** The system SHALL set the session calibration transform `T_W_X` so that the bench's flat virtual support lies at the chosen plane height or floor point, SHALL record the transform in the manifest and again in a `calibration_changed` event on every change, and SHALL display the chosen anchor kind (detected plane, floor point or manual) and its height.
- **Errors and negative cases:** If plane detection is unavailable or finds no surface, the client offers floor-point placement and says plane detection is unavailable; it does not guess a surface. The bench is never placed inside a detected surface; a rejected placement shows why. An anchor is a placement aid with unstated accuracy until measured; the UI makes no "aligned to within" claim.
- **Data contract:** `CONVENTIONS.md` §1.1 (`T_W_X`, `calibration_changed`); `xr-runtime` calibration records.
- **Acceptance:**
  - **AC-MRO-002A** Given a detected plane at height 0.75 m, When the user places the bench, Then `T_W_X` is journalled and the virtual support plane's height in `X` equals 0.75 m within tolerance `TBD - needs measurement (M-14)`.
  - **AC-MRO-002B** (negative) Given a device with no plane detection, When placement is requested, Then no plane is assumed and floor-point placement is offered.
- **Verification:** integration — emulator (`MOCK`); device — Quest 3 — evidence in `.sdd/changes/<M-14 change>/evidence.md`
- **Risk / assumption:** Plane-detection quality in an ordinary room is unmeasured.

### REQ-MRO-003 — Anchor persistence across sessions
- **Status:** PROPOSED (IMPLEMENTED in the client; device NOT RUN) · **Milestone:** M-14 · **Provenance:** owner requirement (VIS-04); platform fact (documentation-level, `UNVERIFIED` on device)
- **Intent:** The bench returns to its place without re-setting up, and the user can tell when it did not.
- **Actor / trigger:** The user chooses "remember this place", or starts a new session on the same host page.
- **Preconditions:** The browser exposes persistent anchors (reportedly up to 8 per site, `UNVERIFIED` on device).
- **Behaviour:** The system SHALL, only on the user's explicit action, request a persistent anchor for the bench, store its handle only in the browser under a user-visible name, restore it at the next session when the browser returns it, and show "restored" or "not found — place the bench again" accordingly; SHALL list stored anchors and let the user delete one; and SHALL track its own count against the limit (the observed limit, not an assumed 8).
- **Errors and negative cases:** If persistence is unavailable, the limit is reached or the anchor is not returned, the system says so and falls back to placement (REQ-MRO-002); it never reuses a stale pose silently. Anchor handles never leave the browser and are not written to journals beyond an opaque id.
- **Data contract:** Client-side storage record `{name, created_at, opaque_id}` (design detail); `T_W_X` journalled as in REQ-MRO-002.
- **Acceptance:**
  - **AC-MRO-003A** Given a saved anchor, When a new session starts and the browser returns it, Then the bench appears at the restored pose and the message reads "restored".
  - **AC-MRO-003B** (negative) Given the browser returns no anchor, When the session starts, Then no pose is invented and placement is requested.
  - **AC-MRO-003C** (negative) Given the observed anchor limit reached, When another save is requested, Then the save is refused with the count shown.
- **Verification:** integration — emulator (`MOCK`); device — Quest 3, two sessions on different days — evidence in `.sdd/changes/<M-14 change>/evidence.md`
- **Risk / assumption:** The limit and persistence lifetime are documentation-level; the figure for this browser version is recorded when observed.

### REQ-MRO-004 — The real room is not collision geometry, and physics stays on the host
- **Status:** PROPOSED · **Milestone:** M-14 · **Provenance:** architect recommendation (ADR-0003, MILESTONES M-14); owner requirement (VIS-04)
- **Intent:** Nobody mistakes a visual overlay for a simulation of their room.
- **Actor / trigger:** Any passthrough session.
- **Preconditions:** Passthrough on.
- **Behaviour:** The system SHALL keep every body — robot, bench, objects, proxies — in the single host MuJoCo model with a flat virtual support at the anchored height, SHALL NOT add detected planes, meshes or camera-derived geometry to that model in M-14, and SHALL show once per passthrough session, and in a persistent info panel, "Your room is not part of the simulation: objects pass through real furniture and walls." Client-side physics, prediction and collision are not permitted.
- **Errors and negative cases:** A thrown object leaving the virtual support falls under host gravity to the host's floor and is not stopped by a real table or wall; the client does not hide this. No wording such as "mapped", "scanned" or "your room is simulated" appears.
- **Data contract:** `scenario.schema.json` has no room-geometry field (confirmed); scene digest in the manifest.
- **Acceptance:**
  - **AC-MRO-004A** Given a session in passthrough, When the scene model's geoms are listed, Then none derive from detected planes or camera data.
  - **AC-MRO-004B** (negative) Given a UI string scan, When run, Then none claims the room is simulated, mapped or collidable.
  - **AC-MRO-004C** Given passthrough starts, When the first frame is shown, Then the "not part of the simulation" notice is displayed.
- **Verification:** integration and string scan — emulator; device observation — Quest 3 — evidence in `.sdd/changes/<M-14 change>/evidence.md`
- **Risk / assumption:** Users may still expect real furniture to block objects; the notice is tested in the device protocol.

### REQ-MRO-005 — Physical-safety reminder and reliance on the headset boundary
- **Status:** PROPOSED · **Milestone:** M-14 · **Provenance:** architect recommendation (THREAT_MODEL §3.5)
- **Intent:** A person reaching toward a virtual robot in a real room is reminded to stay safe, and the product does not pretend to provide room safety.
- **Actor / trigger:** Entering passthrough; every bench placement.
- **Preconditions:** Immersive session active.
- **Behaviour:** The system SHALL show a reminder on entering passthrough and on each placement ("Check the space around you. Keep the headset boundary on. Do not lunge or step toward the bench.") that must be acknowledged, SHALL leave the headset's own boundary system to the headset and SHALL NOT claim to detect obstacles, people or pets, and SHALL place the bench at arm's length with no interaction requiring stepping.
- **Errors and negative cases:** The product never instructs turning the boundary off, and never states or implies that the room is safe. The reminder cannot be disabled by a scenario or model; the user may only acknowledge it.
- **Data contract:** none (client behaviour); acknowledgement counted in session log.
- **Acceptance:**
  - **AC-MRO-005A** Given entering passthrough, When the first frame is shown, Then the reminder is displayed until acknowledged.
  - **AC-MRO-005B** (negative) Given a UI string scan, When run, Then no string claims "safe", "clear", "obstacle-free" or the detection of obstacles or people.
- **Verification:** integration — emulator (`MOCK`); device observation — Quest 3 — evidence in `.sdd/changes/<M-14 change>/evidence.md`
- **Risk / assumption:** Reminder fatigue; wording is reviewed with the owner.

### REQ-MRO-006 — Data-mode and estimate labels remain visible in passthrough
- **Status:** PROPOSED · **Milestone:** M-14 · **Provenance:** architect recommendation (EVIDENCE_RULES §6, §3); owner requirement (DATA-12)
- **Intent:** Seeing the real room does not let a live, replayed or stand-in result be mistaken for another, nor an estimate for a measurement.
- **Actor / trigger:** Any frame in passthrough.
- **Preconditions:** Passthrough on.
- **Behaviour:** The system SHALL show the host-supplied data mode (`LIVE SIMULATION`, `REPLAY`, `MOCK`) and the "≈ N, estimated" force readouts, tracking indicators and "push limited" or "throw limited" notices in passthrough with the same content as in the virtual scene, rendered at contrast sufficient against bright and dark room backgrounds (criterion `TBD - needs measurement (M-14)`).
- **Errors and negative cases:** The client cannot choose the data mode; a client-side override is ignored. Labels are not attached to real-world positions and never suggest that a force acted on a real object.
- **Data contract:** `wire-message.schema.json` → `state_snapshot.data_mode`; `interaction-event.schema.json` → `estimate.label`.
- **Acceptance:**
  - **AC-MRO-006A** Given a `REPLAY` session viewed in passthrough, When a frame is rendered, Then "REPLAY" is visible.
  - **AC-MRO-006B** (negative) Given passthrough on and a force readout, When rendered, Then the text carries "estimated" and no readout appears without a host value this frame.
- **Verification:** integration — emulator; device observation — Quest 3 in a bright and a dim room — evidence in `.sdd/changes/<M-14 change>/evidence.md`
- **Risk / assumption:** Legibility against a busy real background is untested.

### REQ-MRO-007 — First deliverable for a real held object: a disclosed hand-relative approximation
- **Status:** PROPOSED (first deliverable IMPLEMENTED, TESTED_ON_LINUX; device NOT RUN; research questions not started) · **Milestone:** M-16 · **Provenance:** owner requirement (XR-09, XR-10, VIS-06); architect recommendation (MILESTONES M-16)
- **Intent:** The user can hold a real ball and have a virtual twin follow their hand, with the approximation and its uncertainty stated, not hidden.
- **Actor / trigger:** The user, in passthrough, confirms association (REQ-MRO-008) with a real object they are holding.
- **Preconditions:** Hand tracking for that side `tracked`; M-14 anchoring present; the user has been shown the disclosure.
- **Behaviour:** The system SHALL assume the real object is at a fixed offset in the tracked hand frame (the offset set at association from the hand pose), SHALL create the virtual twin as a primitive `ObjectSpec` (through the compiler) driven like a held object, and SHALL show a persistent notice "Approximation: assumed to be in your right hand — not tracked itself" together with the estimated position uncertainty (a figure, once measured; until then "uncertainty not measured").
- **Errors and negative cases:** Without a measured accuracy figure the system makes no 6-DoF, "tracked" or "precise" claim. If the hand is lost, the twin is released as for any held object (REQ-OBJ-005, REQ-XRI-007), and a real object moved away from the hand is not followed; the notice says so. The twin's pose is labelled `ESTIMATED`.
- **Data contract:** frame `O:<id>` in `CONVENTIONS.md` §1 with stated uncertainty; `ObjectSpec`; `interaction-event.schema.json` → `source.object_id`.
- **Acceptance:**
  - **AC-MRO-007A** Given an associated real ball and a synthetic tracked hand, When the hand moves, Then the twin keeps the association offset in the hand frame and the notice reads "Approximation".
  - **AC-MRO-007B** (negative) Given the user moves the real ball out of the hand, When the next frames arrive, Then the twin follows the hand, not the ball, and the notice still says so.
  - **AC-MRO-007C** (negative) Given no measured accuracy, When the UI string scan runs, Then none says "tracked object", "6-DoF" or gives a precision figure for the object.
- **Verification:** integration — synthetic hand streams (`MOCK`); device — Quest 3 with a real ball and a measured reference — evidence in `.sdd/changes/<M-16 change>/evidence.md`
- **Risk / assumption:** Whether a fixed hand offset is close enough to be useful is a research result.

### REQ-MRO-008 — Real objects are selected by gesture and associated only after two-hand confirmation
- **Status:** PROPOSED (first deliverable IMPLEMENTED, TESTED_ON_LINUX; device NOT RUN; research questions not started) · **Milestone:** M-16 · **Provenance:** owner requirement (XR-09, XR-11, XR-12, VIS-02, VIS-06); DIFFERENTIATION §3.3
- **Intent:** A real object affects the simulation only when the user has said which one, and has said so deliberately.
- **Actor / trigger:** The user selects a real object by pointing or outline-and-pinch (hand), then confirms with the other hand.
- **Preconditions:** Passthrough on; hand tracking `tracked` on both hands; association feature explicitly enabled by the user.
- **Behaviour:** The system SHALL present each candidate real object only as a user-chosen outline or marker (no automatic tagging), SHALL show the proposed virtual counterpart (a primitive with its numbers) and wait for a two-hand confirm gesture within a time limit `TBD - needs measurement (M-16)`, and SHALL treat a physical prop as a simulation input (for example as a stand-in for a virtual object's motion) only after that confirmation, recording the association, its method and its uncertainty in the journal.
- **Errors and negative cases:** One-hand confirmation, an expired confirmation or lost tracking leaves the association `proposed`, with no effect on the simulation. The user can break an association at any time; after that the prop drives nothing. A prop never drives a robot command; only virtual object state, within the same bounds as any object (`specs/object-authoring`).
- **Data contract:** association record (design detail) with `association_id`, method, uncertainty, `confirmed_by: "human"`; `generated-connector.schema.json` for later bindings.
- **Acceptance:**
  - **AC-MRO-008A** Given a proposed association, When both hands perform the confirm gesture within the limit, Then the association becomes `confirmed` and is journalled with method and uncertainty.
  - **AC-MRO-008B** (negative) Given a proposed association and a single-hand confirm only, When the time limit passes, Then it stays `proposed` and the virtual object ignores the prop.
  - **AC-MRO-008C** (negative) Given a confirmed association and then `disengaged_tracking_lost`, When the prop moves, Then the simulation input from the prop stops.
- **Verification:** integration — synthetic streams (`MOCK`); device — Quest 3 — evidence in `.sdd/changes/<M-16 change>/evidence.md`
- **Risk / assumption:** How a user outlines a real object without segmentation support is a research question (see REQ-MRO-010).

### REQ-MRO-009 — Camera access needs explicit permission; frames stay local and unstored
- **Status:** PROPOSED (DEFERRED — research) · **Milestone:** M-16 · **Provenance:** architect recommendation (THREAT_MODEL §3.6 perception); owner requirement (privacy)
- **Intent:** Pictures of the user's room go nowhere without the user's knowledge.
- **Actor / trigger:** A feature requests headset-camera frames.
- **Preconditions:** The user has enabled the research feature.
- **Behaviour:** The system SHALL request camera access only after an explicit user action naming the purpose, SHALL show an indicator while frames are used, SHALL process frames locally on the headset or host machine, SHALL NOT store a frame (no file, journal or recording) unless the user separately consents to storing it for a stated purpose, and SHALL NOT send frames to any remote service unless the owner has approved that service and the user is told per use.
- **Errors and negative cases:** Permission denied or revoked ends the feature with a clear message and no fallback to another capture path. Journals record only derived results (an association, a position with uncertainty), never pixels. Frames that include other people or screens are not kept even with consent unless stored under the dataset consent scopes (`specs/dataset-recording`).
- **Data contract:** none (client behaviour); journal fields hold derived values only.
- **Acceptance:**
  - **AC-MRO-009A** Given the feature disabled, When the session runs, Then no camera permission is requested.
  - **AC-MRO-009B** (negative) Given frames used for detection, When the run directory is inspected, Then it contains no image or video data.
  - **AC-MRO-009C** (negative) Given a network capture during a detection session, When inspected, Then no frame data leaves the local machines.
- **Verification:** integration and network trace — device — Quest 3; host log inspection — evidence in `.sdd/changes/<M-16 change>/evidence.md`
- **Risk / assumption:** Whether the browser allows headset-camera frames at all is documentation-level (`getUserMedia`, about 1280×960, `UNVERIFIED`).

### REQ-MRO-010 — Research questions and exit criteria are answered before any promise
- **Status:** PROPOSED (DEFERRED — research) · **Milestone:** M-16 · **Provenance:** architect recommendation (MILESTONES M-16; ADR-0002 "Known costs")
- **Intent:** The project states what must be measured, and what result would end each line of work, before building tracking features.
- **Actor / trigger:** M-16 starts.
- **Preconditions:** M-02 and M-14 device records exist.
- **Behaviour:** The system SHALL be developed, for M-16, by running experiments that answer (a) whether the browser headset-camera feed (reported about 1280×960, `UNVERIFIED`) can support detecting a held ball and at what frame rate, (b) what pose accuracy and latency are achieved against a measured reference (method and tolerance `TBD - needs measurement (M-16)`), and (c) whether a native client becomes necessary; each answer SHALL be written with device, browser and OS versions, sample size and uncertainty. Exit criteria: if (a) fails, stay with the hand-relative approximation (REQ-MRO-007); if (b) misses the target fixed before the trials, no object-tracking claim is shipped; if (c) is yes, open an ADR to evaluate a native client; none of these outcomes alters M-14.
- **Errors and negative cases:** A promise to the owner or a UI string about object tracking before measurements exist is a defect. A research result from an emulator, recorded video or a single trial is labelled `MOCK` or "anecdote" and does not answer a question.
- **Data contract:** evidence records per `EVIDENCE_RULES.md` §4.
- **Acceptance:**
  - **AC-MRO-010A** Given M-16 complete, When the evidence folder is read, Then questions (a)–(c) each have a dated record naming device, versions, trials and result, or a `NOT RUN` with reason.
  - **AC-MRO-010B** (negative) Given a record from an emulator only, When assessed, Then it is not counted as answering a question.
- **Verification:** inspection and device trials — Quest 3 with a reference measurement — evidence in `.sdd/changes/<M-16 change>/evidence.md`
- **Risk / assumption:** An accurate reference (for example a calibrated marker setup) may need hardware not yet available.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-MRO-01 | Passthrough on only by user action | 0 sessions starting in passthrough | Session log scan |
| NFR-MRO-02 | Anchored bench height error against the real surface | `TBD - needs measurement (M-14)` | Tape-measure protocol on Quest 3 |
| NFR-MRO-03 | Anchor restore success over repeated sessions | Count recorded for N sessions; threshold `TBD - needs measurement (M-14)` | Device protocol sheet on Quest 3 |
| NFR-MRO-04 | Label legibility in passthrough | Criterion `TBD - needs measurement (M-14)` | Device observation, bright and dim room |
| NFR-MRO-05 | Honest wording about the room and about tracking | 100 % pass the automated string scan (no "mapped", "safe", "tracked object" without measurement) | Automated scan of UI strings |
| NFR-MRO-06 | Camera frames stored or sent off-machine without consent | 0 | Run-directory inspection, network capture |
| NFR-MRO-07 | Real-object position accuracy claim | None until measured; then the measured value with its uncertainty | M-16 trials |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-MRO-001 | XR-08 | M-14 | integration, device | IMPLEMENTED (Enter MR button; PASSTHROUGH chip; EXIT MR keeps the host run); emulator only (2026-11-28) |
| REQ-MRO-002 | XR-08, VIS-04 | M-14 | integration, device | IMPLEMENTED (gaze hit test → placeAt; anchor kind + height journalled with calibration_changed and saved); emulator fallback (manual) only (2026-11-28) |
| REQ-MRO-003 | XR-08, VIS-04 | M-14 | integration, device | IMPLEMENTED (SAVE SPOT pad, restore at the next MR session, Forget list; browser `anchors` feature `UNVERIFIED`); client code, no automated test; device NOT RUN (2026-12-01; evidence CHG-20261201-m08-m09-m14-m16-xr) |
| REQ-MRO-004 | VIS-04, XR-08 | M-14 | integration, string scan | IMPLEMENTED (no room geometry in the model; notice on entry and on the panel) (2026-11-28) |
| REQ-MRO-005 | XR-08 | M-14 | integration, device | IMPLEMENTED (reminder acknowledged on entry and after each placement; no input before) (2026-11-28) |
| REQ-MRO-006 | XR-08, VIS-04 | M-14 | integration, device | IMPLEMENTED (same panel content; contrast on device NOT RUN) (2026-11-28) |
| REQ-MRO-007 | XR-09, XR-10, VIS-06 | M-16 | integration, device | IMPLEMENTED (hand-relative twin, `hand_relative_fixed_offset`, disclosed, removed when hand tracking is lost); TESTED_ON_LINUX (test_real_object_twin_needs_two_hand_confirm_and_stays_disclosed); device NOT RUN (2026-12-01) |
| REQ-MRO-008 | XR-09, XR-11, XR-12, VIS-02, VIS-06 | M-16 | integration, device | IMPLEMENTED (host refuses acceptance without `via: two_hand_confirm`; gesture is client code); TESTED_ON_LINUX for the host; device NOT RUN (2026-12-01) |
| REQ-MRO-009 | VIS-02, XR-10 | M-16 | integration, device | NOT RUN |
| REQ-MRO-010 | XR-09, XR-10, VIS-06 | M-16 | inspection, device | NOT RUN |

## Open questions

1. `wire-message.schema.json` has no stated field for the client's view mode (virtual or passthrough) or for an anchor-restored report; REQ-MRO-001 and REQ-MRO-003 need one so the manifest can say which mode a session used.
2. There is no schema for a real-object association record (association id, method, uncertainty, confirmation); `CONVENTIONS.md` reserves frame `O:<id>` but no document carries it.
3. The persistent-anchor limit (reportedly 8) and lifetime are documentation-level; M-14 records the observed values for the browser and OS version used.
4. Whether plane detection is usable in the web client with enough accuracy for bench height is measured in M-14.
5. How a user selects a real object without a segmentation model (pointing, manual marker, outline by hand) is open until M-16 research; a segmentation model is out of scope here (`specs/perception-realto-sim`).
6. Whether an accuracy reference for M-16 (calibrated markers or an external tracker) is available to the project is an owner question.
