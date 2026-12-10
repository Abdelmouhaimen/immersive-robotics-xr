# XR runtime — requirements

**Status:** PROPOSED — not owner-approved. Nothing in this module is implemented.
**Module code:** `XRR` · **Owner role:** XR client engineer (with host server engineer for REQ-XRR-001/002/009/010) · **Milestones:** M-02, M-04 · **Capabilities covered:** XR-01, XR-17, ROB-22, DATA-11, DATA-12
**Related:** ADR-0001, ADR-0002, ADR-0003, ADR-0004, ADR-0012 · `specs/api-contracts/wire-message.schema.json`, `specs/api-contracts/xr-input-sample.schema.json`, `specs/api-contracts/common.schema.json` · `docs/architecture/CONVENTIONS.md` §1, §3

Platform statements marked *(doc-read)* come from documentation or secondary reports read on 2026-11-11. None has been observed on a headset; each is `UNVERIFIED` until M-02 records it on a real Quest 3.

## Scope
- **In scope:** serving the client and connecting it to the host; session handshake; starting an immersive session; the single `X`↔`W` frame adapter and the calibration transform `T_W_X`; bench placement, recenter and `interaction_scale`; drawing host state with interpolation; the data-mode badge; time synchronisation and the status panel; disconnect and reconnect; the observer role; comfort; attribution; recording device and browser versions; labelling of emulated devices.
- **Out of scope:** any input that changes physics (`specs/xr-interactions`); objects (`specs/object-authoring`); passthrough and anchors (`specs/mr-and-real-object`); capture for datasets (`specs/dataset-recording`); message schemas themselves (`specs/api-contracts`); voice.

## Requirements

### REQ-XRR-001 — Serving and connection modes
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (ADR-0004); owner requirement (DEC-008, no required cloud)
- **Intent:** A client reaches the host over a local link that satisfies the browser's secure-context rule, and over nothing else by default.
- **Actor / trigger:** Operator starts the host; a browser opens the host address.
- **Preconditions:** Host process running. For USB: `adb reverse tcp:<port> tcp:<port>` applied. For LAN: LAN mode explicitly enabled.
- **Behaviour:** The system SHALL serve the client application and the WebSocket endpoint from one origin, bound to loopback only unless LAN mode is enabled by an explicit flag; in LAN mode it SHALL serve HTTPS/WSS with a locally generated certificate and SHALL refuse any `hello` that lacks a valid, unexpired pairing token shown on the host console.
- **Errors and negative cases:** LAN connection without token or with an expired token → `error` (`fatal: true`) and socket closed. WebSocket upgrade from a foreign origin → refused. The host opens no outbound connection to any external service.
- **Data contract:** `wire-message.schema.json` → `Hello.pairing_token`, `Error`.
- **Acceptance:**
  - **AC-XRR-001A** Given default settings, When the host starts, Then it listens only on the loopback interface and a client at `http://localhost:<port>` connects.
  - **AC-XRR-001B** (negative) Given LAN mode, When a client sends `hello` with no or a wrong pairing token, Then it receives a fatal `error` and no `welcome`, and the attempt is counted in the host log.
- **Verification:** integration — headless test harness on the development host; device — Quest 3 over USB and Wi-Fi — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** `adb reverse` + `localhost` and LAN HTTPS with a self-signed certificate are documented development workflows *(doc-read)*; whether Quest Browser adds local-network prompts is unknown.

### REQ-XRR-002 — Handshake and protocol version
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (ADR-0002, ADR-0004)
- **Intent:** Client and host agree on a protocol version and role before any state flows.
- **Actor / trigger:** Client opens the socket and sends `hello`.
- **Preconditions:** REQ-XRR-001 satisfied.
- **Behaviour:** The system SHALL answer a valid `hello` with exactly one `welcome` carrying `session_id`, the selected `protocol_version`, `host_version`, `state_rate_hz` and `data_mode`, and SHALL send no `scene_description` or `state_snapshot` before it.
- **Errors and negative cases:** No protocol version in common → fatal `error` naming the versions the host supports. Any message that fails schema validation → non-fatal `error` with `in_reply_to_seq`; the message is discarded and counted. Any message other than `hello` before `welcome` → `error`.
- **Data contract:** `wire-message.schema.json` → `Hello`, `Welcome`, `Error`.
- **Acceptance:**
  - **AC-XRR-002A** Given a client offering `protocol_versions: [1]`, When it sends `hello`, Then it receives `welcome` with `protocol_version: 1` and a UUID `session_id`.
  - **AC-XRR-002B** (negative) Given a client offering only `[99]`, When it sends `hello`, Then it receives a fatal `error` and the socket closes without a `welcome`.
- **Verification:** integration and contract — headless test harness — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** none beyond schema stability.

### REQ-XRR-003 — Immersive session start
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** owner requirement (DEC-006, XR-01); architect recommendation (ADR-0002)
- **Intent:** The user enters an immersive view on the headset from the served page.
- **Actor / trigger:** User presses "Enter VR" on the page in Quest Browser.
- **Preconditions:** Page loaded in a secure context; `welcome` received.
- **Behaviour:** The system SHALL request an `immersive-vr` session with the `local-floor` reference space, request hand tracking as an optional feature, and on success send `xr_input` samples that validate against `xr-input-sample.schema.json` once per XR frame.
- **Errors and negative cases:** Session refused or `local-floor` unavailable → the page shows the reason in text and stays in the non-immersive view; no input is sent. Hand tracking not granted → session continues with controllers only and the status panel says so.
- **Data contract:** `xr-input-sample.schema.json` (all required fields); `Hello.capabilities`.
- **Acceptance:**
  - **AC-XRR-003A** Given a Quest 3 with the page open, When the user enters VR, Then the host receives schema-valid `xr_input` with `source_device: "quest3"`.
  - **AC-XRR-003B** (negative) Given a browser without WebXR, When the page loads, Then the non-immersive viewer works and "Enter VR" is shown as unavailable with a reason.
- **Verification:** device — Quest 3 — evidence in `.sdd/changes/<M-02 change>/evidence.md`; desktop emulator run recorded separately and labelled (REQ-XRR-014)
- **Risk / assumption:** WebXR feature availability on Quest 3 *(doc-read)*; assumption A-003.

### REQ-XRR-004 — The single frame adapter
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (CONVENTIONS §1.1, ADR-0003)
- **Intent:** Exactly one piece of client code converts between XR frame `X` and simulation frame `W`.
- **Actor / trigger:** Any pose leaving or entering the client's rendering or tracking code.
- **Preconditions:** A current `T_W_X` exists (REQ-XRR-005).
- **Behaviour:** The system SHALL convert every outbound pose from `X` to `W` and every inbound pose from `W` to the renderer's frame through one adapter implementing `p_W = s · Rz(yaw) · C · p_X + t` with `C: (x_W, y_W, z_W) = (x_X, −z_X, y_X)`, reordering quaternions between `(x, y, z, w)` and `[w, x, y, z]`, such that a round trip `X → W → X` reproduces position within 1e-9 m and orientation within 1e-9 (quaternion component, up to sign).
- **Errors and negative cases:** A quaternion with `| ‖q‖ − 1 | > 1e-3` is rejected, not renormalised silently. Axis swaps or quaternion reordering anywhere outside the adapter are defects (enforced by a source lint).
- **Data contract:** `common.schema.json` → `Pose`, `QuatWxyz`; field suffix `_wxyz`.
- **Acceptance:**
  - **AC-XRR-004A** Given `s = 1`, `yaw = 0`, `t = 0`, When the `X` point `(1, 2, −3)` is converted, Then the `W` point is `(1, 3, 2)`.
  - **AC-XRR-004B** (negative) Given a host pose of an asymmetric test object, When it is shown on device, Then every item on the printed orientation checklist matches; any mirrored or rotated appearance fails the gate.
- **Verification:** unit — development host; device — Quest 3 checklist — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** none; pure mathematics plus one device observation.

### REQ-XRR-005 — Calibration transform is recorded whenever it changes
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** architect recommendation (CONVENTIONS §1.1); owner requirement (DATA-12)
- **Intent:** Every tracked pose in a journal can be interpreted, because the transform that produced it is on record.
- **Actor / trigger:** Session start; recenter; bench re-placement; change of `interaction_scale`.
- **Preconditions:** Immersive or desktop session active.
- **Behaviour:** The system SHALL assign a new `calibration_id` and send `calibration_changed` (yaw, translation `t`, `interaction_scale`, reason) before the first `xr_input` that uses the new transform, and the host SHALL write it to the session log and to the journal of any run in progress.
- **Errors and negative cases:** `xr_input` carrying a `calibration_id` the host has not received → sample discarded, `error` returned, discard counted. A journal with embodied input and no calibration record is invalid.
- **Data contract:** `xr-input-sample.schema.json` → `calibration_id`; `wire-message.schema.json` → type `calibration_changed` (payload definition: see Open questions).
- **Acceptance:**
  - **AC-XRR-005A** Given a running session, When the user recenters, Then the journal contains a calibration record whose id equals the `calibration_id` of all later samples.
  - **AC-XRR-005B** (negative) Given a sample with an unknown `calibration_id`, When it arrives, Then it is not latched and an `error` is returned.
- **Verification:** integration — headless test harness — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** payload schema for `calibration_changed` is not yet defined.

### REQ-XRR-006 — Bench placement at true scale, and recenter
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** architect recommendation (MILESTONES M-04); owner requirement (XR-01 "scale correct")
- **Intent:** The robot appears at its real size on a virtual bench at a comfortable height in front of the user, and can be brought back there at any time.
- **Actor / trigger:** Session start; user invokes recenter (controller button, hand menu item or desktop key).
- **Preconditions:** `local-floor` reference space; head pose tracked.
- **Behaviour:** The system SHALL default to `interaction_scale = 1.0` and SHALL set `yaw` and `t` so that the bench centre lies on the user's horizontal head-forward direction at a configurable distance and height (defaults `TBD - needs measurement (M-04)`), keeping `W` +Z aligned with `X` +Y; a change of `interaction_scale` away from 1.0 SHALL require an explicit user action and SHALL be shown on the status panel for as long as it is in force.
- **Errors and negative cases:** Head pose not tracked at recenter → no change, message "head not tracked — try again". `interaction_scale ≤ 0` → rejected.
- **Data contract:** `calibration_changed`; `motion-capture-session.schema.json` → `calibration.interaction_scale` (later use).
- **Acceptance:**
  - **AC-XRR-006A** Given default settings on device, When a 0.10 m reference cube is shown, Then it measures 0.10 m against the physical controller (manual check, recorded).
  - **AC-XRR-006B** (negative) Given `interaction_scale = 2.0` set by the user, When the session runs, Then the status panel shows the scale and the calibration record contains it.
- **Verification:** unit (placement mathematics) — development host; device manual check — Quest 3 — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** Microduck is about 25 cm tall (upstream README, not yet loaded); comfortable bench height is a guess until tried.

### REQ-XRR-007 — Interpolated rendering of host state, never extrapolated
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** architect recommendation (ADR-0003 §5, §7)
- **Intent:** What the user sees of the robot is always a state the simulator produced.
- **Actor / trigger:** Each rendered frame while snapshots are arriving.
- **Preconditions:** `scene_description` received; at least two `state_snapshot` messages buffered.
- **Behaviour:** The system SHALL draw every host-owned body at a pose interpolated between two received snapshots at render time `t_newest − render_delay`, SHALL display the current `render_delay` in milliseconds, and SHALL never draw a host-owned body at a simulation time later than the newest received snapshot.
- **Errors and negative cases:** Buffer underrun → bodies hold the newest received pose and a "waiting for host" indicator appears within 1 s; they are not advanced. Snapshot with a `sim_step` older than one already shown → discarded and counted. Body count different from `scene_description` → snapshot rejected.
- **Data contract:** `wire-message.schema.json` → `StateSnapshot` (`sim_step`, `sim_time_s`, `body_positions_m`, `body_orientations_wxyz`).
- **Acceptance:**
  - **AC-XRR-007A** Given a headless test client, When it reconstructs poses from snapshots, Then each matches host state at that `sim_step` within 1e-6 m.
  - **AC-XRR-007B** (negative) Given snapshots stop for 2 s, When frames keep rendering, Then no body moves and the waiting indicator is shown.
- **Verification:** integration — headless test client; device observation — Quest 3 — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** `render_delay` default `TBD - needs measurement (M-04)`; depends on snapshot jitter measured in M-02.

### REQ-XRR-008 — Permanent data-mode badge
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** owner requirement (ROB-22, DATA-12); architect recommendation (ADR-0008 §5)
- **Intent:** The viewer can always tell live simulation from a replay or a stand-in.
- **Actor / trigger:** Any time the client displays host-owned bodies.
- **Preconditions:** `welcome` received.
- **Behaviour:** The system SHALL display, in every view (immersive and desktop) and for the whole time bodies are visible, a badge whose text is derived solely from the `data_mode` of the snapshot currently being drawn: `LIVE SIMULATION`, `REPLAY` or `MOCK`.
- **Errors and negative cases:** `data_mode` missing or unknown → bodies hidden and badge reads `UNKNOWN SOURCE`. The badge cannot be hidden by any user setting.
- **Data contract:** `Welcome.data_mode`, `StateSnapshot.data_mode`.
- **Acceptance:**
  - **AC-XRR-008A** Given a live run followed by a replay of it, When the source changes, Then the badge changes from `LIVE SIMULATION` to `REPLAY` on the first replay snapshot drawn.
  - **AC-XRR-008B** (negative) Given a snapshot stream from a mock source, When it is drawn, Then the badge never reads `LIVE SIMULATION` (automated UI test, desktop build).
- **Verification:** integration (automated UI test) — desktop build on the development host; device spot check — Quest 3 — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** none.

### REQ-XRR-009 — Time synchronisation and the status panel
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** architect recommendation (ADR-0004 §6, CONVENTIONS §3)
- **Intent:** Latency and rates are measured, shown with their uncertainty, and logged.
- **Actor / trigger:** Once per second while connected; continuously for display.
- **Preconditions:** Socket open.
- **Behaviour:** The system SHALL exchange `time_sync_request` / `time_sync_response` at 1 Hz, derive `clock_offset_ms` with uncertainty equal to half the round-trip time, and show on a status panel: snapshot receive rate (Hz), input send rate (Hz), host real-time factor, and round-trip latency (input sample → snapshot whose `last_input_seq` acknowledges it) as median and 95th percentile ± the clock uncertainty; the host SHALL log the same quantities.
- **Errors and negative cases:** No sync response for 3 s → latency shown as "unknown", never as a stale number. No pass threshold exists before M-02 measures it.
- **Data contract:** `wire-message.schema.json` → types `time_sync_request`, `time_sync_response` (payloads: see Open questions); `StateSnapshot.last_input_seq`, `real_time_factor`; `evaluation-run.schema.json` → `xr_quality`.
- **Acceptance:**
  - **AC-XRR-009A** Given a test harness that delays its replies by a known 20 ms each way, When latency is displayed, Then it equals the independently computed value within the stated uncertainty.
  - **AC-XRR-009B** (negative) Given sync replies stop, When 3 s pass, Then the panel shows "unknown" for latency.
- **Verification:** integration — headless test harness; device — Quest 3, at least 60 s each over USB and Wi-Fi — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** Budgets are `TBD - needs measurement (M-02)`; USB and Wi-Fi figures are reported separately.

### REQ-XRR-010 — Disconnect and reconnect
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** architect recommendation (ADR-0004 §7)
- **Intent:** A lost link is obvious to the user and harmless to the run.
- **Actor / trigger:** Socket closes or no message arrives.
- **Preconditions:** A session was established.
- **Behaviour:** The system SHALL show a "disconnected" state within 1 s of the socket closing or of 1 s without any host message, SHALL stop presenting bodies as live, and on reconnection SHALL perform a new `hello`/`welcome` and a fresh `scene_description` before drawing; the host SHALL keep running and keep its journal consistent throughout.
- **Errors and negative cases:** Reconnection never resumes a half-applied input stream; input sequence numbering restarts and the host records the gap. Reconnect to a host with a different `host_version` → handled as a new session.
- **Data contract:** `Hello`, `Welcome`, `Error`; `Estop.reason = "client_disconnect"` (host-internal, see `specs/xr-interactions`).
- **Acceptance:**
  - **AC-XRR-010A** Given a live view, When the cable is pulled, Then "disconnected" appears within 1 s and, after reconnecting, viewing resumes with a correct badge.
  - **AC-XRR-010B** (negative) Given a disconnect during a run, When the run ends, Then its manifest and journal validate and record the disconnect.
- **Verification:** integration — headless test harness; device — Quest 3 — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** none.

### REQ-XRR-011 — Observer role and desktop viewer
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** owner requirement (DATA-11); architect recommendation (ADR-0003 consequences)
- **Intent:** A second person can watch the same simulation in a desktop browser without being able to affect it.
- **Actor / trigger:** A client sends `hello` with `role: "observer"`.
- **Preconditions:** Host running.
- **Behaviour:** The system SHALL deliver the same `scene_description` and `state_snapshot` stream to an observer as to a participant, and SHALL discard, with an `error`, any `xr_input`, `scenario_decision` or `run_control` message from an observer other than those the host operator console is explicitly granted (start, pause, reset, start replay).
- **Errors and negative cases:** `estop` from any connected client, including an observer, is always honoured. More observers than a configured limit → refused with reason.
- **Data contract:** `Hello.role`, `RunControl`, `Estop`.
- **Acceptance:**
  - **AC-XRR-011A** Given a headset participant and a desktop observer, When the robot moves, Then both receive snapshots with the same `sim_step` sequence.
  - **AC-XRR-011B** (negative) Given an observer, When it sends `xr_input`, Then nothing is latched and an `error` is returned.
- **Verification:** integration — headless test harness with two clients — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** The operator console's permission set is a design detail for M-04.

### REQ-XRR-012 — Comfort
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** owner requirement (XR-17)
- **Intent:** The view is comfortable seated or standing and never moves the user.
- **Actor / trigger:** Any immersive session.
- **Preconditions:** Immersive session active.
- **Behaviour:** The system SHALL never translate or rotate the user's viewpoint except by an explicit recenter or bench placement, SHALL be fully usable seated and standing with the bench height adjustable, and SHALL keep the measured headset frame rate at or above a budget of `TBD - needs measurement (M-04)` (fixed in this spec before the M-04 gate is assessed) over a 5-minute session.
- **Errors and negative cases:** Frame rate below budget for more than a threshold `TBD - needs measurement (M-04)` → a visible performance warning and a log entry; the system does not silently reduce physics fidelity.
- **Data contract:** none (frame-rate samples go to the session log).
- **Acceptance:**
  - **AC-XRR-012A** Given a 5-minute session on device, When frame times are logged, Then the recorded rate meets the budget fixed before the gate.
  - **AC-XRR-012B** (negative) Given the robot falls or is reset, When the scene changes, Then the user's viewpoint does not move.
- **Verification:** device — Quest 3, logged frame times — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** Default refresh rate 72 Hz and adjustable via `updateTargetFrameRate` *(doc-read)*; mesh rendering cost on the headset unknown.

### REQ-XRR-013 — Attribution and About panel
- **Status:** PROPOSED · **Milestone:** M-04 · **Provenance:** architect recommendation (ADR-0012 §4, §6)
- **Intent:** Licence obligations for third-party assets are met wherever the assets are shown.
- **Actor / trigger:** User opens the About panel; any build that renders third-party meshes.
- **Preconditions:** Robot manifest loaded with `source` and `asset_licenses`.
- **Behaviour:** The system SHALL provide an About panel, reachable from both desktop and immersive views, listing for each third-party asset class its source, revision, licence and required attribution as read from the robot and policy manifests, plus a statement that the project is independent of the listed sources.
- **Errors and negative cases:** Manifest lacks licence data for a rendered asset class → the asset is not rendered and the panel says why. Hard-coded attribution text that can drift from the manifest is a defect.
- **Data contract:** `robot-model.schema.json` → `source`, `asset_licenses`; `policy-artifact.schema.json` → `origin.source`.
- **Acceptance:**
  - **AC-XRR-013A** Given the Microduck manifest, When About is opened, Then it shows the mesh licence (CC BY-NC-SA 4.0), attribution to the rights holder and the source link.
  - **AC-XRR-013B** (negative) Given a manifest with no `asset_licenses` entry for meshes, When the scene loads, Then meshes are replaced by labelled primitive stand-ins.
- **Verification:** integration (automated UI test) — desktop build — evidence in `.sdd/changes/<M-04 change>/evidence.md`
- **Risk / assumption:** Licence readings are from ADR-0012 and are not legal advice; RISK-002.

### REQ-XRR-014 — Device evidence carries versions; emulated devices are labelled
- **Status:** PROPOSED · **Milestone:** M-02 · **Provenance:** owner requirement (CLAUDE.md hard rules: no hardware claim without hardware); architect recommendation (ADR-0002)
- **Intent:** A claim about the headset can be traced to the exact browser and OS it was observed on, and emulator runs can never be mistaken for device runs.
- **Actor / trigger:** Every `hello`; every evidence record of a device test.
- **Preconditions:** none.
- **Behaviour:** The system SHALL record `client_kind`, `client_version` and the full `user_agent` of every session in the session log, SHALL set `source_device` on every input sample to `quest3`, `desktop_emulator`, `desktop_pointer` or `replay` according to the actual source, and SHALL show a persistent "EMULATED DEVICE" label in the client whenever the source is an emulator.
- **Errors and negative cases:** A device evidence record without headset OS version and browser version is incomplete and cannot support `TESTED_ON_QUEST`. Emulator sessions carry evidence label `MOCK` for their input.
- **Data contract:** `Hello.client_kind`, `Hello.user_agent`; `xr-input-sample.schema.json` → `source_device`; `evaluation-run.schema.json` → `xr_quality.source_device`, `evidence_labels`.
- **Acceptance:**
  - **AC-XRR-014A** Given a session from Quest Browser, When the session log is read, Then it contains the user-agent string and the device record sheet lists OS and browser versions.
  - **AC-XRR-014B** (negative) Given a session driven by the desktop emulator, When its run manifest is written, Then `source_device` is `desktop_emulator` and `evidence_labels` does not include `TESTED_ON_QUEST`.
- **Verification:** integration — headless test harness; manual — device record sheet in `tests/device/` — evidence in `.sdd/changes/<M-02 change>/evidence.md`
- **Risk / assumption:** The user-agent string may not expose the headset OS version; it is then entered by hand on the record sheet.

## Non-functional requirements

| ID | Statement | Threshold | How measured |
|---|---|---|---|
| NFR-XRR-01 | Headset frame rate with the robot rendered | `TBD - needs measurement (M-04)` | Logged frame times, 5-minute session on Quest 3 |
| NFR-XRR-02 | Round-trip latency, USB | `TBD - needs measurement (M-02)` | REQ-XRR-009 over ≥ 60 s; median, p95, clock uncertainty |
| NFR-XRR-03 | Round-trip latency, Wi-Fi | `TBD - needs measurement (M-02)` | Same, reported separately from USB |
| NFR-XRR-04 | Snapshot publish rate | 60 Hz initial value (ADR-0004), confirmed or changed by `M-04` measurement | Receive-rate counter in client and host log |
| NFR-XRR-05 | Interpolation render delay | `TBD - needs measurement (M-04)` | Derived from measured snapshot jitter |
| NFR-XRR-06 | Disconnected state shown | ≤ 1 s after link loss | Automated test with a dropped socket |
| NFR-XRR-07 | Client pose reconstruction error | ≤ 1e-6 m | Headless test client versus host state |
| NFR-XRR-08 | Privacy | No tracking data leaves the local host; no third-party script or font is loaded at run time | Network capture during a session; build audit |
| NFR-XRR-09 | Portability | Client builds with `npm run build` on Linux and Windows without shell scripts | Build on each OS (Windows in M-10) |

## Traceability

| Requirement | Capability | Milestone | Verification | Latest evidence |
|---|---|---|---|---|
| REQ-XRR-001 | XR-01 | M-02 | integration, device | PARTIAL: LAN HTTPS, pairing, origin check tested on Linux (pairing is a cookie, not in hello); Quest only via USB localhost, Wi-Fi NOT RUN (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-002 | XR-01 | M-02 | integration, contract | PARTIAL: welcome precedes state (tested); flat messages, not the wire envelope (drift) (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRR-003 | XR-01 | M-02 | device | IMPLEMENTED; TESTED_ON_QUEST (USB): immersive-vr, local-floor, hand tracking; samples schema-checked, 0 failures (evidence: CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-004 | XR-01 | M-02 | unit, device | IMPLEMENTED; TESTED_ON_LINUX (5 unit tests); used in Quest session (TESTED_ON_QUEST, USB) (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-005 | DATA-12 | M-04 | integration | IMPLEMENTED; TESTED_ON_LINUX (calibration_changed journalled; MR anchor kind recorded) (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m14-mr) (reconciled 2026-12-01) |
| REQ-XRR-006 | XR-01, XR-17 | M-04 | unit, device | PARTIAL: placement and recenter in unit and emulator (MOCK); device placement (B-3) NOT RUN (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-007 | XR-01, ROB-22 | M-04 | integration, device | PARTIAL: interpolation without extrapolation implemented, emulator only; render-delay display and device check not evidenced (evidence: CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRR-008 | ROB-22, DATA-12 | M-04 | integration, device | PARTIAL: badge on desktop (TESTED_ON_LINUX) and VR panel (emulator only) (evidence: CHG-20261122-m22-web-lab, CHG-20261122-m23-live-sandbox, CHG-20261127-m02-m05-headset-emulated) (reconciled 2026-12-01) |
| REQ-XRR-009 | XR-17, DATA-12 | M-02 | integration, device | IMPLEMENTED; TESTED_ON_QUEST (USB): 72 Hz, input to ack median about 18 ms, clock ±1 ms; Wi-Fi NOT RUN (evidence: CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-010 | XR-17 | M-04 | integration, device | PARTIAL: disconnected badge within 1 s implemented, emulator only; reconnect and B-6/B-7 NOT RUN (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-011 | DATA-11 | M-04 | integration | IMPLEMENTED: `?observe=1` read-only view, host refuses all but time sync; TESTED_ON_LINUX (test_observer); phone over the LAN with a headset session NOT RUN (evidence: CHG-20261201-m21-robots) (2026-12-01) |
| REQ-XRR-012 | XR-17 | M-04 | device | PARTIAL: Quest frame rate median 74 fps, 1st percentile 57 fps; comfort and seated use not observed (evidence: CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-013 | DATA-12 | M-04 | integration | PARTIAL: About panel built, tested in headless browser; immersive reachability not evidenced (evidence: CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |
| REQ-XRR-014 | DATA-12, ROB-22 | M-02 | integration, manual | PARTIAL: device record (OS, browser build) and source_device values done; EMULATED DEVICE label not evidenced (evidence: CHG-20261127-m02-m05-headset-emulated, CHG-20261128-m07-quest-session) (reconciled 2026-12-01) |

## Open questions

1. `wire-message.schema.json` lists the types `calibration_changed`, `scene_description`, `time_sync_request` and `time_sync_response` but defines no payload for them. REQ-XRR-005, -007 and -009 need those payloads specified before M-02 code is written.
2. Default bench distance and height, and the render delay, need a first on-device trial (M-04).
3. Which refresh rates Quest Browser offers on Quest 3, and whether a higher rate is worth its rendering cost, is unknown until M-02.
4. Whether an in-headset text panel is readable enough for the status panel, or a different placement (for example attached near the bench) is needed, is a design question for M-04.
5. Whether the Meta Immersive Web SDK is used as the client library is decided in M-02 (ADR-0002); these requirements do not depend on it.
