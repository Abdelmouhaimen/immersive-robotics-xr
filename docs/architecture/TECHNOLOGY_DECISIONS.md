# Technology decisions — summary matrix

**Status:** PROPOSED (2026-11-11). Every row is an architect recommendation awaiting owner approval. Full reasoning, alternatives and revisit triggers are in the ADRs; evidence and its strength are in `PLATFORM_COMPATIBILITY_MATRIX.md`.

| # | Decision | Chosen | Main alternatives | Deciding reason | Confidence | Proved or disproved by | ADR |
|---|---|---|---|---|---|---|---|
| 1 | Development platform | Linux CPU-only now; OS-neutral commands; Windows verified later | Windows-only; Linux-only; containers | Owner direction DEC-017; "for now" keeps Windows alive | High (given DEC-018 is confirmed) | M-10 | 0001 |
| 2 | Interpreter | Python 3.12 | 3.11, 3.13 | Upstream robot project requires 3.12; present on host | High | M-01 | 0001, 0010 |
| 3 | Headset client | WebXR + Three.js in Quest Browser | Unity + Meta XR SDK; Godot + OpenXR | Only option buildable on this machine; fastest iteration; desktop viewer for free | Medium — hand tracking rate is the open question | M-02, M-05 | 0002 |
| 4 | Where physics runs | Host only, one MuJoCo instance | Browser WASM physics; client prediction | One answer to "did it fall"; evidence independent of the headset | High | M-03, M-04 | 0003 |
| 5 | Simulator and inference | CPU MuJoCo 3.10.0 + ONNX Runtime 1.24.4 (upstream's pins) | MuJoCo 4.0; GPU simulators | Like-for-like with the policy authors' environment; no GPU needed | High | M-01 | 0003, 0010 |
| 6 | Transport | WebSocket, JSON, schema-validated; USB by default | WebRTC data channel; WebTransport; binary protocol | Simplest thing that is testable headlessly; upgrade path kept | Medium | M-02, M-04 | 0004 |
| 7 | Hand/controller push | Force-limited virtual-coupled proxy; solver contact force logged as estimated | Kinematic collider; velocity-to-impulse formula; touch-triggered scripted push | Bounded, physically coherent, replayable, honestly describable | Medium — stability on a 0.74 kg robot to be shown | M-05 | 0005 |
| 8 | Body contact on the robot | Push-target shapes on a dedicated collision bit, identity-tested | Upstream variant with full body collisions | Cannot change how the policy walks | Medium | M-05 | 0005 |
| 9 | Scenario language | Declarative JSON + compiler; reject, never clamp | Model-written MJCF or code; clamping; custom text DSL | Safety and legibility; logged scenario equals requested scenario | High | M-06 | 0006 |
| 10 | Authoring | One author interface; offline template author default; local and remote models optional | Remote model only; tool-using agent | No required cloud; works on this machine; authors have no power beyond proposing data | High | M-06, M-08 | 0007 |
| 11 | Speech | Host-side transcription of headset microphone audio | Browser speech API | Browser API reported unusable on the headset | Medium | M-08 | 0002, 0007 |
| 12 | Evidence | Run directory + append-only journal; replay by re-execution with digest check | Pose recording; video; database | Re-derivable results; plain durable files | High | M-03, M-05 | 0008 |
| 13 | Spec tooling | Markdown + JSON Schema + two in-repo validators | NotarAI; SpecSync | No code to drift yet; one source of truth; Windows status of one tool unclear | High | revisit after M-07 | 0009 |
| 14 | Repository shape | One Python package, one TypeScript client, schemas under `specs/`, spikes quarantined, assets fetched not committed | Multi-package monorepo; code-generated schemas; committed assets | Small-team simplicity; licence and size of assets | High | M-01 onward | 0010 |
| 15 | Training | Deferred; separate plane; feasibility spike on real GPU hardware | Train now; hosted training | No GPU; upstream native-Windows training unproven; owner allowed deferral (DEC-005) | High | M-17 | 0011 |
| 16 | Use of inspiration projects | Ideas only; no code, names or designs | Fork ControlAnything's client | One project has no licence; independence is an owner goal | High | review at M-07 | 0012 |
| 17 | Robot assets | Fetch at pinned revision; attribute; treat mesh licence as a commercial blocker to resolve | Commit assets; ignore | Meshes are non-commercial share-alike | High | M-01 | 0012 |

## Decisions deliberately not taken yet

| Topic | Why not yet | When |
|---|---|---|
| Product name | Owner's choice; candidates in `docs/product/PRD.md` §9 | Owner |
| Which model provider, if any | Depends on owner approval of remote use and on event rules | M-08 |
| Use of Meta's Immersive Web SDK as the client framework versus plain Three.js | Needs a direct look at its licence file, footprint and emulator integration | M-02 |
| Binary snapshot encoding | Only if measurement shows a need | M-04 |
| MuJoCo 4.0 | After the nominal suite exists to guard the upgrade | after M-07 |
| Second robot | After the adapter contract exists; chosen for permissive licensing | M-21 |
| Real-object tracking method | Research | M-16 |
| Training compute path | Depends on hardware available | M-17 |
