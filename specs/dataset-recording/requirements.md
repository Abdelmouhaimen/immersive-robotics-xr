# Dataset recording — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `REC` · **Owner role:** data and privacy lead · **Milestones:** M-13 · **Capabilities covered:** XR-14, XR-15, XR-16, DATA-03, DATA-04 (DATA-05 and ROB-21 are parked research, see Scope)
**Related:** ADR-0002, ADR-0003, ADR-0004, ADR-0008; `specs/api-contracts/motion-capture-session.schema.json`, `specs/api-contracts/xr-input-sample.schema.json`, `specs/api-contracts/wire-message.schema.json`; `docs/architecture/CONVENTIONS.md`; DEC-011, DEC-016

All requirements in this module are **DEFERRED** to a future milestone (M-13). They are written now so that the live input path (M-02 to M-05) does not have to be redesigned to support capture later.

## Scope
- **In scope:** opt-in capture of head pose, hand joints and controller poses with synchronised simulation events; consent scopes, recording indicator and stop; validity masks, measured rates and synchronisation uncertainty; export manifest; local storage, deletion and withdrawal; optional passthrough video and audio under separate consent; the statements the product makes about what the data is and is not.
- **Out of scope:** retargeting human motion to a robot (DATA-05, parked); learning from demonstrations (ROB-21, parked); facial-expression or eye-gaze capture (not provided by the target headset through the chosen client); any upload, sharing service or remote storage; capture of other people or of the room beyond the optional passthrough video scope.

## Requirements

### REQ-REC-001 — Capture requires explicit, scoped opt-in
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** owner requirement (DEC-011); architect recommendation (THREAT_MODEL, DATA-04)
- **Intent:** Nothing is recorded for a dataset unless the wearer has agreed to exactly that kind of data.
- **Actor / trigger:** The participant asks to start a capture.
- **Preconditions:** A session is connected; a consent notice with a version identifier exists.
- **Behaviour:** The system SHALL start a capture only after the participant accepts a consent notice that lists each requested scope (`head_pose`, `hand_joints`, `controller_pose`, `sim_events`, `passthrough_video`, `audio`) and lets each be granted or refused individually. `passthrough_video` and `audio` SHALL default to refused and SHALL never be implied by any other scope.
- **Errors and negative cases:** Notice dismissed or timed out → no capture, no files created. A scope the client cannot provide (for example no camera permission) is shown as unavailable, not silently dropped.
- **Data contract:** `motion-capture-session.schema.json` → `consent.granted_at`, `consent.scopes`, `consent.notice_version`; wire `consent_changed`.
- **Acceptance:**
  - **AC-REC-001A** Given a connected participant, When they grant `head_pose` and `hand_joints` only, Then the capture manifest lists exactly those two scopes and no stream of any other scope exists.
  - **AC-REC-001B** (negative) Given the notice is shown, When the participant dismisses it, Then no capture directory is created and the session continues normally.
- **Verification:** integration (scripted client) and device — Linux host; Quest 3 — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Consent wording is a product and possibly legal decision; the notice text needs owner review before M-13 starts.

### REQ-REC-002 — No dataset storage without consent; live interaction is unaffected
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** architect recommendation (ADR-0008, DATA-04)
- **Intent:** Declining capture costs the user nothing, and tracking data used for interaction does not leak into a dataset.
- **Actor / trigger:** Any input sample arriving at the host.
- **Preconditions:** None.
- **Behaviour:** The system SHALL write an input sample to a dataset stream only if the sample's `consent.capture` is true and its data falls inside a granted scope. Without consent, input SHALL still drive live interaction, and the run journal SHALL hold only what replay needs (the latched proxy targets, per ADR-0008), not full hand-joint or head-pose streams.
- **Errors and negative cases:** A sample with `consent.capture` true while the host holds no active consent record → treated as not consented and counted as a protocol error.
- **Data contract:** `xr-input-sample.schema.json` → `consent.capture`; run journal (ADR-0008).
- **Acceptance:**
  - **AC-REC-002A** Given no capture is active, When a full embodied session runs, Then no file under the capture directory is created or modified and the run still replays.
  - **AC-REC-002B** (negative) Given no consent record, When a client sends samples with `consent.capture: true`, Then nothing is stored and an error is logged.
- **Verification:** integration — Linux host, headless — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Assumes the M-05 journal format already limits itself to proxy targets; if it stores more, this requirement constrains that design.

### REQ-REC-003 — Recording is always visibly indicated
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** architect recommendation (DATA-04)
- **Intent:** The wearer and any observer can tell at a glance that capture is on and what it includes.
- **Actor / trigger:** Capture state changes.
- **Preconditions:** A client is connected.
- **Behaviour:** While any capture stream is being written, every connected client SHALL show a persistent recording indicator that names the active scopes; the indicator SHALL disappear only when the host confirms that writing has stopped.
- **Errors and negative cases:** If a client cannot display the indicator (render failure, client version too old), the host SHALL refuse to start or SHALL stop the capture.
- **Data contract:** wire `consent_changed`, `run_status`.
- **Acceptance:**
  - **AC-REC-003A** Given a capture with `hand_joints` active, When the headset and desktop views are inspected, Then both show the indicator naming `hand_joints`.
  - **AC-REC-003B** (negative) Given capture has stopped, When the host has not yet confirmed, Then the indicator is still shown.
- **Verification:** integration (desktop build UI test) and device — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Indicator placement must not obstruct the interaction view; a design detail for M-13.

### REQ-REC-004 — Capture stops with one deliberate action
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** architect recommendation (DATA-04)
- **Intent:** Stopping a recording never requires navigating menus.
- **Actor / trigger:** Participant performs the stop action; or the client disconnects; or emergency stop fires.
- **Preconditions:** Capture active.
- **Behaviour:** The system SHALL stop writing all capture streams on a single participant action available from any state (selecting the recording indicator, a dedicated controller button, or a desktop key), on client disconnect, and on emergency stop. Samples with `t_host_ns` later than the stop SHALL not be stored. The stop action SHALL be distinct from the emergency-stop gesture so that stopping capture does not pause the simulation.
- **Errors and negative cases:** Stop requested while a file is mid-write → the stream is closed consistently and `sample_count` matches the stored samples.
- **Data contract:** wire `consent_changed`; manifest `streams[].sample_count`.
- **Acceptance:**
  - **AC-REC-004A** Given an active capture, When the participant selects the indicator once, Then no sample stamped after that moment is in any stream and the simulation keeps running.
  - **AC-REC-004B** (negative) Given an active capture, When the socket drops, Then the capture closes with a valid manifest.
- **Verification:** integration and device — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Stop latency budget `TBD - needs measurement (M-13)`.

### REQ-REC-005 — Pose streams use the project frames and units
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** owner requirement (DEC-011); architect recommendation (CONVENTIONS §1–2)
- **Intent:** A dataset can be interpreted without guessing axes, units or joint order.
- **Actor / trigger:** Capture writes a pose sample.
- **Preconditions:** Consent covers the stream's scope.
- **Behaviour:** The system SHALL store head pose, 25 hand joints per hand (WebXR Hand Input order, with joint radii when provided) and controller grip and aim poses in simulation world frame `W`, positions in metres, orientations as unit quaternions `[w, x, y, z]`, and SHALL store the history of the calibration transform `T_W_X` and `interaction_scale` so the original XR-space values can be recovered.
- **Errors and negative cases:** A sample whose `calibration_id` is unknown to the host is not stored and is counted.
- **Data contract:** `xr-input-sample.schema.json`; manifest `calibration.frame`, `calibration.interaction_scale`, `calibration.t_w_x_history`.
- **Acceptance:**
  - **AC-REC-005A** Given a synthetic input stream with a known pose in `X` and a known `T_W_X`, When exported and inverted using the stored calibration history, Then the original pose is recovered within 1e-6 m and 1e-6 in quaternion components.
  - **AC-REC-005B** (negative) Given a recenter during capture, When the export is read, Then the calibration history contains both transforms with the step at which the change took effect.
- **Verification:** unit and integration — Linux host — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Velocities are stored only when the runtime reports them; none are synthesised.

### REQ-REC-006 — Simulation events are captured on the simulation time base
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** architect recommendation (ADR-0003, ADR-0008); DATA-03
- **Intent:** Human motion can be related to what it did to the robot and objects.
- **Actor / trigger:** Capture active during a run.
- **Preconditions:** `sim_events` scope granted.
- **Behaviour:** The system SHALL include, for each run overlapping the capture, the run id, the interaction events, detector state changes and the robot and object base poses at control rate, each indexed by `sim_step`, and for every stored input sample the `latched_sim_step` at which it took effect (absent if it was discarded).
- **Errors and negative cases:** Capture active with no run in progress → pose streams are stored, `run_ids` is empty, and the manifest says so.
- **Data contract:** `interaction-event.schema.json`; `xr-input-sample.schema.json` → `latched_sim_step`; manifest `run_ids`, stream `time_base: sim_step`.
- **Acceptance:**
  - **AC-REC-006A** Given a captured push, When the export is read, Then the interaction's `contact_begin` step lies between the `latched_sim_step` values of the surrounding input samples.
  - **AC-REC-006B** (negative) Given `sim_events` was refused, When the export is read, Then no simulation stream is present.
- **Verification:** integration — Linux host — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Forces in these events remain `ESTIMATED` (ADR-0005); the dataset inherits that label.

### REQ-REC-007 — Every sample carries validity; gaps are never filled
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** architect recommendation; upstream fact (WebXR Hand Input gives no confidence value — W3C specification, read 2026-11-11)
- **Intent:** A consumer can tell tracked data from emulated or missing data.
- **Actor / trigger:** Capture writes a sample.
- **Preconditions:** None.
- **Behaviour:** The system SHALL store, for every sample of every pose stream, the tracking state (`tracked`, `emulated`, `lost`) and a per-joint validity mask, SHALL store missing poses as missing (never interpolated, held or zero-filled), and SHALL report `missing_fraction` per stream and a list of dropped-sample gaps derived from `seq`.
- **Errors and negative cases:** A whole hand untracked → all 25 joints masked invalid for that sample.
- **Data contract:** manifest `streams[].gap_mask`, `streams[].missing_fraction`; `xr-input-sample.schema.json` → `tracking`, null joints, `seq`.
- **Acceptance:**
  - **AC-REC-007A** Given a synthetic stream with injected null joints, emulated samples and skipped sequence numbers, When exported, Then the mask and gap list match the injected pattern exactly.
  - **AC-REC-007B** (negative) Given a 300 ms tracking loss, When exported, Then no pose values exist for that interval.
- **Verification:** unit and integration — Linux host — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** The browser reports a partly occluded hand as fully emulated or fully null; finer-grained confidence is not available in this client (ADR-0002).

### REQ-REC-008 — Rates and synchronisation uncertainty are measured and stated
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** architect recommendation (CONVENTIONS §3, ADR-0004)
- **Intent:** The dataset states how often data really arrived and how well its streams line up.
- **Actor / trigger:** Capture closes.
- **Preconditions:** Time-sync exchanges ran during the capture.
- **Behaviour:** The system SHALL record for each stream its nominal rate, its measured rate over the capture, its time base (`t_xr_ms`, `t_host_ns` or `sim_step`), and SHALL record the client-to-host clock offset and its uncertainty over time, and state for each stream how it aligns to simulation steps and with what uncertainty.
- **Errors and negative cases:** No time-sync data → the capture is exported with synchronisation marked unknown, not with an assumed zero offset.
- **Data contract:** manifest `streams[].nominal_rate_hz`, `measured_rate_hz`, `time_base`, `sync_note`.
- **Acceptance:**
  - **AC-REC-008A** Given a synthetic client sending at a known 72 Hz with a known clock offset, When exported, Then measured rate is within 1 % of 72 Hz and the recorded offset matches within the stated uncertainty.
  - **AC-REC-008B** (negative) Given time sync was disabled, When exported, Then the manifest states synchronisation is unknown.
- **Verification:** integration — Linux host; device run for real rates — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Hand joints are documented to update at about 30 Hz by default while samples arrive per display frame (Meta documentation, read 2026-11-11); whether repeated poses can be told from fresh ones is `TBD - needs measurement (M-02)`.

### REQ-REC-009 — Export is a validated, self-describing bundle
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** owner requirement (DEC-011); architect recommendation (ADR-0008)
- **Intent:** A capture can be handed to another researcher and understood from its manifest alone.
- **Actor / trigger:** Participant or operator requests export.
- **Preconditions:** Capture closed.
- **Behaviour:** The system SHALL produce an export directory whose manifest validates against `motion-capture-session.schema.json`, lists every stream file with its digest, identifies the subject only by a pseudonymous reference, includes the device and client versions, the retention setting, the export licence field and the retargeting notice, and uses plain documented file formats.
- **Errors and negative cases:** A stream file whose digest does not match → export fails and names the file. A name or e-mail address in `subject_ref` → rejected.
- **Data contract:** `motion-capture-session.schema.json` (all fields).
- **Acceptance:**
  - **AC-REC-009A** Given a closed capture, When exported, Then `scripts/validate_contracts.py`-equivalent validation of the manifest passes and every listed digest matches its file.
  - **AC-REC-009B** (negative) Given one stream file altered after capture, When exported, Then export fails with the file named.
- **Verification:** contract and integration — Linux host — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Stream file format (NumPy `.npz` or JSON Lines, as in ADR-0008) is chosen in M-13 design.

### REQ-REC-010 — Local-only storage, deletion and withdrawal
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** architect recommendation (DEC-008 intent; DATA-04)
- **Intent:** Captured data stays on the owner's machine and can be removed completely.
- **Actor / trigger:** Capture writes data; participant requests deletion or withdraws consent.
- **Preconditions:** None.
- **Behaviour:** The system SHALL store capture data only in a local, git-ignored directory on the host, SHALL never transmit it to any other machine or service, SHALL delete every file of a capture on request and confirm by listing what was removed, and on consent withdrawal SHALL stop the capture, record `withdrawn_at` and offer deletion immediately.
- **Errors and negative cases:** A file cannot be deleted (locked, permission) → the failure is reported with the path; deletion is not reported as complete.
- **Data contract:** manifest `retention.storage: local_only`, `retention.delete_after`, `consent.withdrawn_at`.
- **Acceptance:**
  - **AC-REC-010A** Given a capture, When deletion is requested, Then no file with that `capture_id` remains under the capture directory and the removed paths are listed.
  - **AC-REC-010B** (negative) Given a full capture session, When host network activity is observed, Then no connection other than to the paired client is made.
- **Verification:** integration — Linux host — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** Exported copies leave the system's control; the export step says so. Encryption at rest is an open question below.

### REQ-REC-011 — The product states what the data is and is not
- **Status:** PROPOSED (DEFERRED — future milestone) · **Milestone:** M-13 · **Provenance:** owner requirement (DEC-011); interpretation DEC-016; architect recommendation
- **Intent:** Nobody mistakes head pose for facial capture, or human motion for robot actions.
- **Actor / trigger:** Consent notice shown; export produced.
- **Preconditions:** None.
- **Behaviour:** The consent notice and every export SHALL state that: the head stream is headset position and orientation only; no facial expression is captured; eye gaze is not captured; "face direction" means the head-forward ray derived from head pose; hand data are tracking estimates with gaps; and the data are raw human motion, not robot actions, so training a robot from them requires embodiment-specific retargeting that the dataset does not contain.
- **Errors and negative cases:** Any product text, label or field naming a "gaze", "face" or "expression" stream is a defect.
- **Data contract:** manifest `retargeting_notice` (constant text).
- **Acceptance:**
  - **AC-REC-011A** Given an export, When its manifest and accompanying README are read, Then all six statements are present.
  - **AC-REC-011B** (negative) Given the client UI strings and schema field names, When searched for "gaze", "facial" and "expression", Then matches appear only inside the boundary statement.
- **Verification:** contract and manual — evidence in `.sdd/changes/<M-13 change>/evidence.md`
- **Risk / assumption:** That the target headset exposes no eye tracking to this client is the architect's understanding and is to be confirmed against current device documentation at M-13.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-REC-01 | Capture does not degrade the live session | Real-time factor and overrun count with capture on vs off: `TBD - needs measurement (M-13)` | Paired runs on the development host |
| NFR-REC-02 | Time from stop action to last stored sample | `TBD - needs measurement (M-13)` | Scripted client with timestamps |
| NFR-REC-03 | Pose-to-simulation synchronisation error | Reported, not bounded in advance; `TBD - needs measurement (M-13)` | Clock-offset uncertainty plus latch delay |
| NFR-REC-04 | Storage growth | Bytes per minute per scope: `TBD - needs measurement (M-13)`; capture refuses to start below a free-disk floor `TBD` | Measured on device session |
| NFR-REC-05 | Optional video resolution, rate and alignment to pose | `TBD - needs measurement (M-13)`; browser camera feed is reported at about 1280×960 (community report, unverified) | Device test |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-REC-001 | DATA-04 | M-13 | integration, device | IMPLEMENTED (approved scopes, each can be unticked; video/audio not offered; refused requests create nothing); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-002 | DATA-04 | M-13 | integration | IMPLEMENTED (nothing stored without Record; live interaction unaffected, replay identical); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-003 | DATA-04 | M-13 | integration, device | IMPLEMENTED (RECORDING chip in the headset panel and on the desktop); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-004 | DATA-04 | M-13 | integration, device | IMPLEMENTED (REC pad / Stop button; disconnect saves what was recorded, marked ended_by disconnect); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-005 | XR-14, XR-15 | M-13 | unit, integration | IMPLEMENTED (frame W, metres, quaternions w-x-y-z; calibration history saved); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-006 | DATA-03 | M-13 | integration | IMPLEMENTED (journal entries and robot state per control step, sim_step time base); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-007 | XR-15, DATA-03 | M-13 | unit, integration | IMPLEMENTED (per-sample and per-joint masks; NaN gaps; tested with injected gaps); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-008 | DATA-03 | M-13 | integration, device | PARTIAL (measured rates; clock offset and uncertainty from time sync stated; pose-to-event sync error not yet measured); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-009 | DATA-03, DATA-04 | M-13 | contract, integration | IMPLEMENTED (manifest validated against motion-capture-session.schema.json; digests; zip export); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-010 | DATA-04 | M-13 | integration | IMPLEMENTED (local only under runs/captures/; delete removes every file); TESTED_ON_LINUX (2026-11-28) |
| REQ-REC-011 | XR-14, XR-16 | M-13 | contract, manual | IMPLEMENTED (desktop text: head pose not face or eyes; raw human motion not robot actions; retargeting notice in the manifest); TESTED_ON_LINUX (2026-11-28) |

Parked, not covered by any requirement here: DATA-05 (embodiment retargeting) and ROB-21 (demonstration-informed robot learning). See `docs/planning/MILESTONES.md` §11.

## Open questions
1. Who approves the consent notice text, and does the hackathon or any institution involved impose its own consent rules? (owner)
2. Should captures be encrypted at rest on the host, or is local file permission enough for a single-user research machine? (owner; affects NFR-REC-01)
3. Is passthrough video worth including at M-13 at all, given the browser's reported resolution, approximate pose alignment and the sensitivity of room imagery? Recommendation: pose and simulation streams first; video only if a concrete consumer needs it.
4. Can fresh hand-joint updates be distinguished from repeated ones in the browser? Depends on M-02 measurements.
5. Default retention: `manual` deletion or an automatic expiry? Recommendation: manual, with the retention setting shown at capture start.
