# Threat model

**Status:** PROPOSED (2026-11-11). Not owner-approved. Describes the planned system; nothing is implemented, so nothing here has been tested.
**Scope:** the host process, clients on the local network or USB, scenario authors (including language models), stored evidence, and — for later milestones — captured data, training and device connectors.

## 1. What is being protected

| Asset | Why it matters |
|---|---|
| The user's computer | The host runs with the user's permissions; nothing arriving over the network or from a model may gain code execution or file access |
| Integrity of evidence | Runs, journals and reports are the product's value; they must not be alterable unnoticed or misattributed |
| The user's body and surroundings | A person wearing a headset moves physically; later, connected devices can move too |
| Captured motion, camera images and audio | Personal and possibly sensitive (the room, the person) |
| Credentials | An optional model API key supplied by the user |
| Third-party licence compliance | Non-commercial meshes; attribution obligations |

## 2. Trust boundaries

```
 untrusted                         │ trusted (reviewed code, user's machine)
───────────────────────────────────┼──────────────────────────────────────────
 natural-language text  ─▶ author ─┼─▶ ScenarioSpec ─▶ compiler ─▶ simulator
 model output (if any)             │      (data)        (validates)
 network messages from any client ─┼─▶ schema validation ─▶ session server
 fetched third-party assets ───────┼─▶ digest check ─▶ loader
 imported run bundles ─────────────┼─▶ integrity check ─▶ viewer / re-execution
 (later) camera images, photos ────┼─▶ perception ─▶ proposals for user confirmation
 (later) generated bindings ───────┼─▶ validation ─▶ human arming ─▶ reviewed driver
```

Everything on the left is data to be validated. Nothing on the left is ever executed.

## 3. Threats and controls

### 3.1 Language and model input

| Threat | Control | Requirement area |
|---|---|---|
| A request or a model's output tries to make the system run code, read files or reach the network | Authors have no tools. Their only output is a `ScenarioSpec`. The schema has no field for code, paths or URLs and rejects unknown fields. | `specs/scenario-engine`, `specs/agent-orchestrator` |
| Prompt injection inside scenario text, object names or imported documents | Free text is stored and displayed, never interpreted by the runtime; when sent to a model it is delimited as data; whatever the model returns still faces the same validation | same |
| Physically absurd or simulator-breaking values | Three validation layers; robot-scaled bounds; reject, not clamp; count and duration limits | `specs/scenario-engine` |
| A model fabricates results in an explanation | Narrative may only cite numbers present in the report; narrative carries its author; checked by comparison | `specs/evaluation` |
| Data leakage to a remote model | Remote authors are off by default and need owner approval; only the request text, schema, bounds and current spec are sent; each transmission is listed in the session log | `specs/agent-orchestrator` |
| Resource exhaustion through repeated authoring or search | Attempt limits and budgets | `specs/agent-orchestrator`, `specs/autonomous-evaluation` |

### 3.2 Network and session

| Threat | Control |
|---|---|
| Another device on the same network connects to the host | Loopback-only by default; LAN mode is opt-in and requires a short-lived pairing token shown on the host; USB tethering recommended for demonstrations |
| A web page in the user's browser connects to the local host (cross-site WebSocket) | Origin check on the WebSocket upgrade; token required for anything but the page the host served |
| Malformed, oversized or flooding messages | Schema validation, size limits, rate limits per connection, counters; invalid messages dropped with an error reply |
| A client forges physics state or results | Clients cannot: no message type carries robot state or outcomes toward the host. Clients send tracked poses and commands only |
| A client sends impossible poses to produce extreme forces | Contact mapping bounds: force ceiling, speed limit, teleport disengage, stale-input rejection (ADR-0005) |
| Eavesdropping on Wi-Fi | TLS in LAN mode; USB otherwise |
| Self-signed certificate habituation | Documented as a development convenience; certificate generated locally per machine, never committed |
| Observer acts as a participant | Role is fixed at handshake; observers' input messages are rejected |

### 3.3 Evidence integrity

| Threat | Control |
|---|---|
| A run is edited after the fact | Digests of scenario, model, policy and final state in the manifest; replay check re-derives the outcome |
| A report cites runs that do not support it | Report lists run ids; every number is recomputable by an independent script |
| A different policy or model is substituted | Digest mismatch → run refused |
| An imported bundle is tampered with or malicious | Integrity check on import; bundles contain data only; paths inside bundles are validated to stay within the bundle directory; nothing in a bundle is executed |
| A stand-in is passed off as live | Data mode comes from the host; evidence labels in every manifest |

### 3.4 Supply chain and assets

| Threat | Control |
|---|---|
| Dependency compromise or drift | Lock files committed; versions pinned; minimal dependency set; upgrades are explicit changes |
| Fetched model or policy file altered upstream | Pinned revision and digest; mismatch stops the load |
| A policy file that misbehaves when loaded | ONNX is loaded by ONNX Runtime as a computation graph, not as arbitrary code; only files whose digest is in a committed manifest are loaded; custom operator libraries are not enabled |
| MJCF from an untrusted source | Only the pinned upstream model and compiler-generated additions are loaded; scenarios cannot supply MJCF |
| Instructions embedded in third-party repositories or documentation aimed at coding agents | Treated as untrusted content and not followed (one such case was observed in vendor documentation during research) |
| Licence violation by redistribution | Assets fetched, not committed; attribution displayed; provenance register |

### 3.5 Human safety

| Threat | Control |
|---|---|
| User strikes real objects while reaching for a virtual robot | Stationary bench at arm's length; headset boundary system left on; reminder on entering a session; no interaction that requires stepping or lunging |
| Motion discomfort | No artificial locomotion; the world never moves without the user; frame-rate budget |
| Surprise from haptics or sound | Cosmetic effects bounded and optional |

### 3.6 Later milestones (controls fixed now, implemented then)

| Area | Threat | Control |
|---|---|---|
| Dataset capture (M-13) | Recording without knowledge; sensitive surroundings in video | Explicit opt-in per scope; permanent indicator; one-gesture stop; local-only; deletion; video is a separate consent |
| Perception (M-15, M-16) | Photos or camera frames sent off-machine | Local processing preferred; remote only with owner approval and per-use notice |
| Automated probing (M-12) | Runaway compute | Run and time budgets; stop control; proposals only |
| Training (M-18) | Leakage of held-out suites; unverifiable "improvement" | Digest-based leakage check; frozen suites; human promotion |
| Bindings and connectors (M-19, M-20) | An agent causes a device to act harmfully | No generated code; actions come only from human-reviewed drivers; proposed → dry run → human arming; rate and range limits; watchdog; global stop; audit log |
| Physical robot (parked) | Injury or damage | Not built without a separate safety case and owner decision |

## 4. Secrets

- The repository contains no keys. `.gitignore` excludes key and environment files.
- An optional model API key is read from the environment at run time, never written to disk, logs, journals or reports.
- No credentials of any kind are needed for the core experience.

## 5. Residual risks accepted for early milestones

- LAN mode relies on a pairing token and a self-signed certificate; acceptable on a private network, not recommended on shared event Wi-Fi (use USB).
- A person with access to the host machine can alter files; integrity controls detect inconsistency, they do not prevent a determined local user.
- The headset browser is trusted to report poses honestly.

## 6. Review triggers

Re-review this model before: enabling any remote service; M-13 (capture); M-15 (images); M-19 and M-20 (bindings and devices); any multi-user or hosted deployment.
