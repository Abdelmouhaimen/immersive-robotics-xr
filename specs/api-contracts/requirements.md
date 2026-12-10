# API contracts — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `API` · **Owner role:** platform engineer · **Milestones:** M-00, M-02, M-03, M-04 · **Capabilities covered:** DATA-01, DATA-12, SIM-06
**Related:** ADR-0002, ADR-0004, ADR-0008, ADR-0009, ADR-0010; `docs/architecture/CONVENTIONS.md` §1–§5; `docs/validation/EVIDENCE_RULES.md`; every `specs/**/*.schema.json`; `scripts/validate_contracts.py`

## Scope
- **In scope:** the rules that every data contract and every wire message obeys: schema authority, versioning, unknown-field rejection, units, frames, quaternion order, identifier and digest formats, the WebSocket envelope, handshake, time sync, snapshot ordering, emergency stop, journal-line validation, the contract validator and the schema change procedure.
- **Out of scope:** the meaning of individual contracts (robot, policy, scenario, evaluation, interaction: their own modules); the XR client frame adapter (`specs/xr-runtime`); the journal format and replay (`specs/evaluation`); contact mapping (`specs/xr-interactions`).
- **Status of examples:** `specs/api-contracts/examples/` holds hand-written illustrative documents. Their numbers are placeholders or upstream values read on 2026-11-11; none was produced by a run.

## Requirements

### REQ-API-001 — Schema files are canonical; code is checked against them
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (ADR-0009, ADR-0010, CONVENTIONS §5)
- **Intent:** There is one definition of each contract, and code cannot drift from it unnoticed.
- **Actor / trigger:** A developer adds or changes a code model for a contract.
- **Preconditions:** Schemas are JSON Schema 2020-12 files under `specs/`.
- **Behaviour:** The system SHALL treat each `*.schema.json` file as the only definition of its contract. Host and client SHALL validate against those same files (not copies). For every contract the code models, a contract test SHALL load the schema and check that documents produced by the model validate and that the must-reject examples are rejected by the model's own loader.
- **Errors and negative cases:** A model that accepts a must-reject example, or emits a document the schema rejects, fails the contract test and blocks review. A schema generated from code is not accepted as a source.
- **Data contract:** all `specs/**/*.schema.json`; `tests/contract/` (created in M-03).
- **Acceptance:**
  - **AC-API-001A** Given a code model for `EvaluationRun` When the contract test runs Then every valid example loads and re-serialises to a schema-valid document.
  - **AC-API-001B** (negative) Given a model whose loader drops the `parent_run_id` requirement for replays When the contract test runs Then `examples/invalid/evaluation-run.replay-without-parent.json` is accepted and the test fails.
- **Verification:** unit — Linux dev host, headless — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** Contract tests exist only from M-03; until then the schemas are checked by REQ-API-013 alone.

### REQ-API-002 — Schema versioning with SemVer
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (CONVENTIONS §5)
- **Intent:** A reader knows whether it can understand a document.
- **Actor / trigger:** Any component reads a contract document.
- **Preconditions:** The document has a `schema_version` string.
- **Behaviour:** The system SHALL put `schema_version` (SemVer `MAJOR.MINOR.PATCH`) in every contract document. A reader SHALL reject a document whose major version it does not know, naming the version found and the versions supported. A minor version SHALL only add optional fields; a change that removes, renames, retypes or newly requires a field SHALL raise the major version. A reader of an older minor version SHALL still reject unknown fields (REQ-API-003) rather than ignore them.
- **Errors and negative cases:** A missing or non-SemVer `schema_version` is a validation error. A document with a known major and a higher minor than the reader is rejected if it carries a field the reader does not define.
- **Data contract:** `common.schema.json#/$defs/SemVer`; `schema_version` in every schema.
- **Acceptance:**
  - **AC-API-002A** Given a reader supporting major 1 When it receives a document with `schema_version: "1.0.0"` Then it loads.
  - **AC-API-002B** (negative) Given the same reader When it receives `schema_version: "2.0.0"` Then it rejects the document with an error naming 2 and the supported majors.
- **Verification:** unit — Linux dev host, headless — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** Two readers with different minors may disagree about a new optional field; tolerated because rejection is explicit.

### REQ-API-003 — Unknown fields are rejected except in `extensions`
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (CONVENTIONS §5); owner requirement (CLAUDE.md: LLM text is not executable)
- **Intent:** Hand-written or generated documents cannot smuggle unvalidated data.
- **Actor / trigger:** A document is validated.
- **Preconditions:** The schema declares `additionalProperties: false`.
- **Behaviour:** The system SHALL reject any property not declared in the schema, at every nesting level, except inside an object explicitly named `extensions`. Code SHALL NOT read `extensions` in the physics path or in any decision about bounds, safety or evidence labels.
- **Errors and negative cases:** A document with an extra property fails validation with the JSON path of the property. Where a schema lacks `additionalProperties: false` on an object that is not `extensions`, that is a schema defect reported through REQ-API-013.
- **Data contract:** `additionalProperties: false` throughout; `common.schema.json#/$defs/Extensions`.
- **Acceptance:**
  - **AC-API-003A** Given a `GeneratedConnector` with an `extensions` object holding free keys When validated Then it passes.
  - **AC-API-003B** (negative) Given `examples/invalid/generated-connector.with-code-field.json` (an extra `code` property) When validated Then it is rejected naming `/code`.
- **Verification:** unit — Linux dev host, headless — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** Some `payload` objects in `wire-message.schema.json` are open objects for types without a payload schema (see Open questions).

### REQ-API-004 — Units, frames and quaternion order on every contract
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (CONVENTIONS §1–§2)
- **Intent:** A number is never ambiguous and rotations never silently change convention.
- **Actor / trigger:** A sender produces, or a receiver consumes, a pose, force, time or angle.
- **Preconditions:** none
- **Behaviour:** The system SHALL express all wire and journal values in SI units with the unit suffix of CONVENTIONS §2, and all poses in simulation world frame `W`, converted only by the client frame adapter (CONVENTIONS §1.1). Quaternions SHALL be 4-arrays in `[w, x, y, z]` order in fields ending `_wxyz`; no other field may hold a quaternion. A receiver SHALL reject a quaternion whose norm differs from 1 by more than 1e-3, and a sender SHALL normalise before sending.
- **Errors and negative cases:** A field with a degree, centimetre or gram unit, or an unsuffixed quaternion, is a schema defect. A non-finite number (NaN, infinity) in any field is rejected.
- **Data contract:** `common.schema.json#/$defs/QuatWxyz`, `Pose`, `Vec3`; `xr-input-sample.schema.json`; `wire-message.schema.json`.
- **Acceptance:**
  - **AC-API-004A** Given an `xr_input` message with orientation `[1, 0, 0, 0]` When validated Then it is accepted.
  - **AC-API-004B** (negative) Given an orientation `[0.9, 0, 0, 0]` (norm 0.9) When received Then it is rejected with an error naming the field and the measured norm, even though each component passes the schema's per-component bound.
- **Verification:** unit — Linux dev host, headless (client side verified in M-02 on the desktop emulator; on Quest only by device record sheet) — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** The schema bounds components to ±1.001 and cannot express the norm; the norm check is code.

### REQ-API-005 — Identifier and digest formats
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (CONVENTIONS §4)
- **Intent:** Identifiers sort by time and digests are comparable byte for byte.
- **Actor / trigger:** A component creates or reads an identifier or digest.
- **Preconditions:** none
- **Behaviour:** The system SHALL generate run, session and event identifiers as lowercase UUIDv7 strings and SHALL write content digests as `sha256:` followed by 64 lowercase hex characters computed over the exact file bytes. A reader SHALL reject other formats. Identifiers SHALL NOT embed names, paths or personal data; `subject_ref` and similar fields SHALL be pseudonymous.
- **Errors and negative cases:** A digest with uppercase hex, a different length or another algorithm prefix is rejected. A version nibble other than 7 in a newly generated identifier is a generator defect.
- **Data contract:** `common.schema.json#/$defs/Uuid`, `Digest`, `Slug`.
- **Acceptance:**
  - **AC-API-005A** Given a file of known bytes When its digest is written Then it matches `sha256:<64 lowercase hex>` and equals an independent computation.
  - **AC-API-005B** (negative) Given a `policy.digest` of `sha256:ABC` When the document is validated Then it is rejected.
- **Verification:** unit — Linux dev host, headless — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** The `Uuid` pattern accepts any version; UUIDv7 is enforced by the generator and its test, not by the schema.

### REQ-API-006 — Wire envelope, validation before use, error reply and limits
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (ADR-0004)
- **Intent:** No inbound message affects the host until it has been validated, and abuse is bounded.
- **Actor / trigger:** The host or client receives a WebSocket text frame.
- **Preconditions:** A connection exists.
- **Behaviour:** The system SHALL carry every message as one JSON text frame matching `wire-message.schema.json`: protocol version `v`, `type`, monotonically increasing per-sender `seq`, optional `t_host_ns`, and `payload`. The receiver SHALL validate the envelope and the payload for its type before any other use. On failure it SHALL send an `error` message with a `code`, a `message` and `in_reply_to_seq`, count the failure, and not act on the message. Maximum message size SHALL be `TBD - needs measurement (M-02)` bytes and maximum inbound rate per connection SHALL be `TBD - needs measurement (M-02)` messages per second, per type class; a connection exceeding either is sent a fatal `error` and closed.
- **Errors and negative cases:** A frame that is not valid JSON, is binary, exceeds the size limit or has an unknown `type` or `v` is rejected with a coded `error`; repeated violations close the connection. A `seq` that goes backwards is rejected.
- **Data contract:** `wire-message.schema.json` (envelope, `Error`).
- **Acceptance:**
  - **AC-API-006A** Given a valid `hello` envelope When received Then it is processed and the sender gets a `welcome`.
  - **AC-API-006B** (negative) Given `examples/invalid/wire-message.unknown-type.json` When received Then the host replies with an `error` carrying a code and takes no action, and its error counter increases by one.
- **Verification:** integration — Linux dev host, headless, scripted socket client — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** Limits are placeholders until M-02 measures real snapshot and hand-joint message sizes.

### REQ-API-007 — No message carries code, file paths or robot state toward the host
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (ADR-0003, ADR-0004); owner requirement (CLAUDE.md: LLM text is not executable code); capability SIM-06
- **Intent:** A client or author can influence physics only through bounded, validated inputs.
- **Actor / trigger:** A message type is added or a client sends a message.
- **Preconditions:** none
- **Behaviour:** The system SHALL define no client-to-host message type whose payload can carry executable code, expressions, file system paths, URLs to fetch, or body poses, velocities, contacts or outcomes of the robot. Host-bound payloads that name resources (`scenario_id`, `replay_of_run_id`) SHALL use identifiers resolved on the host, never paths. Adding a message type requires the change procedure of REQ-API-013 and a statement of what it can influence.
- **Errors and negative cases:** A payload with a path-like or code-like string in an identifier field fails the `Slug` or `Uuid` pattern and is rejected. A new type whose payload schema is an unconstrained object is refused at review.
- **Data contract:** `wire-message.schema.json` (type enum, `RunControl`, `ScenarioDecision`).
- **Acceptance:**
  - **AC-API-007A** Given a `run_control` with `command: "start"` and a valid `scenario_id` slug When validated Then it is accepted.
  - **AC-API-007B** (negative) Given a `run_control` with `scenario_id: "../../etc/passwd"` When validated Then it is rejected by the slug pattern and no file is opened.
- **Verification:** unit + integration — Linux dev host, headless — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** Message types without payload schemas today (scene_description, interaction_feedback, scenario_*, time_sync_*, calibration_changed, consent_changed) must receive them before M-02 closes.

### REQ-API-008 — Handshake, protocol negotiation, roles and pairing
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (ADR-0004)
- **Intent:** Both sides agree on a protocol and the host knows who may do what.
- **Actor / trigger:** A client opens a connection.
- **Preconditions:** The host is listening, on loopback unless LAN listening was enabled by flag.
- **Behaviour:** The system SHALL require `hello` as the first client message, carrying `protocol_versions`, `client_kind`, `capabilities` and `role` (`participant` or `observer`, default `participant`). The host SHALL answer `welcome` with the chosen `protocol_version`, `session_id`, `state_rate_hz` and `data_mode`, or an `error` if there is no common version. An `observer` SHALL receive snapshots and SHALL NOT have its `xr_input` or `run_control` applied; `estop` is accepted from every role (REQ-API-011). For a non-loopback peer the host SHALL require a valid, unexpired `pairing_token` shown on the host and SHALL check the WebSocket `Origin`.
- **Errors and negative cases:** Any message before `hello`, a second `hello`, an expired or wrong pairing token, or a disallowed origin ends the connection with a fatal `error`. The token is never logged in full.
- **Data contract:** `wire-message.schema.json#/$defs/Hello`, `Welcome`.
- **Acceptance:**
  - **AC-API-008A** Given a loopback client sending `examples/wire-message.hello.json` When received Then it gets a `welcome` whose `protocol_version` is 1.
  - **AC-API-008B** (negative) Given a LAN client with a wrong `pairing_token` When it sends `hello` Then it receives a fatal `error`, the socket closes and no session is created.
- **Verification:** integration — Linux dev host, headless, scripted socket client; LAN path on Quest only by device record sheet — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** Pairing-token lifetime and length are `TBD - needs measurement (M-02)`. `Welcome` has no `role` field today.

### REQ-API-009 — Time synchronisation with stated uncertainty
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (ADR-0004, CONVENTIONS §3)
- **Intent:** Every latency figure carries the uncertainty of the clock mapping behind it.
- **Actor / trigger:** A client and the host exchange `time_sync_request` and `time_sync_response`.
- **Preconditions:** A session is established.
- **Behaviour:** The system SHALL exchange `time_sync_request`/`time_sync_response` at a rate `TBD - needs measurement (M-02)` (proposed: once per second) and SHALL compute `clock_offset_ms` from the NTP-style four timestamps and an uncertainty equal to half the round-trip time. Both values SHALL be logged and SHALL accompany every latency figure in a run manifest or report; the offset SHALL NOT be used to order physics events, which are ordered by `sim_step`.
- **Errors and negative cases:** A response not matching an outstanding request is dropped and counted. If no valid exchange completed within `TBD - needs measurement (M-02)` seconds, latency fields are reported as absent, never as zero.
- **Data contract:** `wire-message.schema.json` (types `time_sync_*`); `evaluation-run.schema.json` → `xr_quality.clock_offset_uncertainty_ms`.
- **Acceptance:**
  - **AC-API-009A** Given a test client whose clock is offset by a known 500 ms and a simulated 20 ms round trip When time sync runs Then the estimated offset is within the reported uncertainty (10 ms) of 500 ms.
  - **AC-API-009B** (negative) Given a response with an unknown request id When received Then it is ignored, counted, and the previous offset is kept.
- **Verification:** integration — Linux dev host, headless, scripted socket client with injected delay — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** Asymmetric network delay breaks the half-round-trip assumption; the uncertainty is a bound under symmetric delay only and is documented as such.

### REQ-API-010 — State snapshots: ordering from the scene description and host-set data mode
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** architect recommendation (ADR-0003, ADR-0004); capability DATA-12
- **Intent:** A client can draw the authoritative state without guessing, and always knows what it is looking at.
- **Actor / trigger:** The host publishes `state_snapshot`.
- **Preconditions:** A `scene_description` has been sent for the current run.
- **Behaviour:** The system SHALL publish `state_snapshot` bodies in exactly the order given by the most recent `scene_description` of the same `run_id`, with `body_positions_m` and `body_orientations_wxyz` of equal length equal to the body count. `data_mode` (`LIVE_SIMULATION`, `REPLAY`, `MOCK`) SHALL be set by the host only, SHALL match the run kind, and SHALL be shown permanently by every client. A snapshot SHALL NOT be sent before its `scene_description`.
- **Errors and negative cases:** A client SHALL discard a snapshot whose array lengths differ from the scene description and report an `error`. A client message attempting to set `data_mode` fails validation (no such field on any client-to-host type). Non-finite values are never published (REQ-PHY-012).
- **Data contract:** `wire-message.schema.json#/$defs/StateSnapshot`, `Welcome.data_mode`.
- **Acceptance:**
  - **AC-API-010A** Given a scene with two bodies When a snapshot is published Then it has two positions and two orientations in scene order and `data_mode` equals the run's mode.
  - **AC-API-010B** (negative) Given a snapshot with three positions for a two-body scene When a client receives it Then the client discards it and reports an error; the host-side serializer test fails for such output.
- **Verification:** integration — Linux dev host, headless; on-device display of the badge only by device record sheet — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** Re-sending `scene_description` on scene change must reset ordering; a late snapshot of the old scene is dropped by `run_id` mismatch.

### REQ-API-011 — Emergency stop is always honoured
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** architect recommendation (ADR-0004, ADR-0005); owner requirement (safety of embodied interaction)
- **Intent:** Anyone can stop an interaction immediately, and a disconnect stops it too.
- **Actor / trigger:** An `estop` message arrives, or a socket closes, or the watchdog fires.
- **Preconditions:** A session exists.
- **Behaviour:** The system SHALL process `estop` from any participant or observer ahead of any queued message, SHALL disengage every embodied proxy and pause the run at the next step boundary, and SHALL journal the stop with its `reason` (`user_gesture`, `user_button`, `host_operator`, `client_disconnect`, `watchdog`). A socket close SHALL generate an internal `estop` with reason `client_disconnect`. Rate limits (REQ-API-006) SHALL NOT drop an `estop`. Resuming requires an explicit `run_control` from a participant.
- **Errors and negative cases:** A malformed `estop` (missing `reason`) is rejected with an `error`, and the host SHALL also treat a closed connection or silence beyond `stale_input_s` as a stop. An `estop` is never ignored because the sender is an observer.
- **Data contract:** `wire-message.schema.json#/$defs/Estop`; `interaction-event.schema.json` phase `disengaged_estop`.
- **Acceptance:**
  - **AC-API-011A** Given an active embodied push and a queue of 1 000 pending `xr_input` messages When an `estop` arrives Then all proxies are disengaged by the next step boundary and the journal contains a `disengaged_estop` event.
  - **AC-API-011B** (negative) Given an observer-role connection When it sends `estop` Then the stop is honoured, whereas the same connection's `run_control` is rejected.
- **Verification:** integration — Linux dev host, headless, scripted clients; Quest gesture and button paths by device record sheet — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** Latency from estop to proxy disengagement is `TBD - needs measurement (M-04)`.

### REQ-API-012 — Journal lines are validated when written
- **Status:** PROPOSED · **Milestone:** M-03 · **Provenance:** architect recommendation (ADR-0008); capability DATA-01
- **Intent:** A journal can always be read back; a bad record is caught where it is made.
- **Actor / trigger:** The host appends a record to a run journal.
- **Preconditions:** A run directory exists.
- **Behaviour:** The system SHALL validate each journal record against its schema (for interaction records `interaction-event.schema.json`) before appending it as one JSON line, SHALL stamp `sim_step`, `sim_time_s` and `t_host_ns`, and SHALL write the run manifest (`evaluation-run.schema.json`) validated at run end, including for aborted runs. The `estimate.label` of an embodied force SHALL be `ESTIMATED` and SHALL name the contact mapping and its version; a scripted force SHALL be `SCRIPTED_EXACT`.
- **Errors and negative cases:** A record that fails validation is not written; the run ends with `status: error` and the failure is recorded in the manifest `errors`. A replay manifest without `parent_run_id` and an embodied manifest without `contact_mapping` are rejected.
- **Data contract:** `interaction-event.schema.json`, `evaluation-run.schema.json`.
- **Acceptance:**
  - **AC-API-012A** Given a valid contact event When appended Then the journal line validates and round-trips through the reader unchanged.
  - **AC-API-012B** (negative) Given an event with `estimate.label: "MEASURED"` (`examples/invalid/interaction-event.measured-label.json`) When appended Then it is refused and the run ends with `status: error`.
- **Verification:** unit + integration — Linux dev host, headless — evidence in `.sdd/changes/<M-03 change>/evidence.md`
- **Risk / assumption:** Validation cost per line must stay within the step budget; measured in M-03 (`TBD - needs measurement (M-03)`).

### REQ-API-013 — Contract validator and schema change procedure
- **Status:** PROPOSED · **Milestone:** M-00 · **Provenance:** architect recommendation (ADR-0009)
- **Intent:** A schema or example cannot change without the check that keeps them consistent.
- **Actor / trigger:** Anyone proposes a change to a schema, an example or this module.
- **Preconditions:** `jsonschema>=4.18` is available (`uv run --with jsonschema python scripts/validate_contracts.py`).
- **Behaviour:** The system SHALL provide `scripts/validate_contracts.py`, which SHALL pass before any change touching `specs/` is reviewed: every schema is valid 2020-12, every `$ref` resolves, every `examples/<schema>.<label>.json` validates and every `examples/invalid/<schema>.<label>.json` is rejected. A schema change SHALL follow this procedure: (1) a change proposal under `.sdd/changes/CHG-YYYYMMDD-slug/` stating the compatibility class; (2) `schema_version` bump per REQ-API-002; (3) valid and must-reject examples updated; (4) validator output recorded in `evidence.md`; (5) dependent specs and code models listed. Examples SHALL NOT be edited to hide a schema defect.
- **Errors and negative cases:** A change that bumps no version despite removing or retyping a field is rejected at review. If the validator cannot run, its result is recorded as `NOT RUN`, never as pass.
- **Data contract:** `scripts/validate_contracts.py`; `specs/api-contracts/examples/`.
- **Acceptance:**
  - **AC-API-013A** Given the committed schemas and examples When the validator runs Then it prints `PASS: contract validation`.
  - **AC-API-013B** (negative) Given a must-reject example edited so that it validates When the validator runs Then it exits non-zero naming the file as 'expected to be REJECTED but it validated'.
- **Verification:** unit — Linux dev host, headless (validator on Windows at M-10) — evidence in `.sdd/changes/<M-00 change>/evidence.md`
- **Risk / assumption:** The validator checks documents, not code or on-device behaviour.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-API-01 | Maximum inbound message size | `TBD - needs measurement (M-02)` | Largest `xr_input` with 2 hands plus margin, from a recorded session |
| NFR-API-02 | Maximum inbound message rate per connection | `TBD - needs measurement (M-02)` | Observed device rates (expected 72–90 Hz input; ADR-0004) plus margin |
| NFR-API-03 | Validation time per `xr_input` message on the host | `TBD - needs measurement (M-02)` | Timer around validation, 10 000 messages, headless |
| NFR-API-04 | Snapshot serialisation size and rate for one Microduck | `TBD - needs measurement (M-04)` | Bytes per second at the state rate; decides whether a binary frame is needed (ADR-0004) |
| NFR-API-05 | Validator runtime for all schemas and examples | `TBD - needs measurement (M-00)` | Wall time of `validate_contracts.py` |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-API-001 | DATA-12 | M-00 | unit | PARTIAL: validate_contracts.py passes on 14 schemas; per-model contract tests not evidenced (evidence: CHG-20261111-foundation-plan) (reconciled 2026-12-01) |
| REQ-API-002 | DATA-12 | M-00 | unit | PARTIAL: additive minor bump shown (contact mapping 1.1.0, old versions load); major-version rejection not evidenced (evidence: CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-API-003 | SIM-06 | M-00 | unit | PARTIAL: unknown fields rejected for scenario and object documents; other contracts and extensions rule not itemised (evidence: CHG-20261122-m03-eval-kernel, CHG-20261128-m09-objects) (reconciled 2026-12-01) |
| REQ-API-004 | DATA-01 | M-02 | unit | PARTIAL: frame W adapter tested (5 unit tests), used on Quest; quaternion norm rejection not evidenced (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-API-005 | DATA-01 | M-00 | unit | PARTIAL: UUIDv7-style session ids and sha256 digests observed; reader rejection of other formats not evidenced (evidence: CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-API-006 | SIM-06, DATA-01 | M-02 | integration | PARTIAL: XR payloads schema-checked; live socket uses flat messages, not the wire-message envelope (drift) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-API-007 | SIM-06 | M-02 | unit + integration | PARTIAL: inputs validated and bounded, code-like text rejected; message-type inventory check not evidenced (evidence: CHG-20261122-m03-eval-kernel, CHG-20261122-m23-live-sandbox) (reconciled 2026-12-01) |
| REQ-API-008 | SIM-06 | M-02 | integration | PARTIAL: welcome, pairing code and origin check tested; hello role negotiation and observer role not evidenced (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-API-009 | DATA-01 | M-02 | integration | PARTIAL: time sync with uncertainty measured on Quest, TESTED_ON_QUEST (USB); sync rate TBD unrecorded (evidence: CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-API-010 | DATA-12 | M-04 | integration | PARTIAL: host-set data_mode shown (LIVE, REPLAY, MOCK); scene_description ordering check not evidenced (evidence: CHG-20261122-m23-live-sandbox, CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-API-011 | DATA-01 | M-04 | integration | PARTIAL: estop disengages proxies, pauses, journalled, socket loss = estop (Linux/emulator); device stop paths NOT RUN (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-API-012 | DATA-01, DATA-12 | M-03 | unit + integration | PARTIAL: run manifests validated, ESTIMATED label with mapping version; journal-line schemas not done (evidence: CHG-20261122-m03-eval-kernel, CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-API-013 | DATA-12 | M-00 | unit | IMPLEMENTED; TESTED_ON_LINUX (validate_contracts.py passed on 14 schemas (2026-11-12); additive schema change followed) (evidence: CHG-20261111-foundation-plan, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |

## Open questions
- Message types `scene_description`, `interaction_feedback`, `scenario_request`, `scenario_proposal`, `time_sync_request`, `time_sync_response`, `calibration_changed` and `consent_changed` have no payload schema in `wire-message.schema.json`; their fields must be defined (and must-reject examples added) before M-02 closes.
- `Welcome` does not report the accepted `role`; should it?
- Should the schema express quaternion unit norm (it cannot), or is a code check plus a test enough? Proposed: code check plus test.
- Per-type rate limits: one global limit or one per message class (input, control, other)?
- Is `v` (a constant 1 in the schema) the only protocol version signal, with `hello.protocol_versions` for negotiation? Proposed: yes; a new major creates a new schema file.
