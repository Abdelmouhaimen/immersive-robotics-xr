# Conventions — frames, units, time, identifiers, status words

**Status:** PROPOSED (architect recommendation, 2026-11-11). Not owner-approved. Nothing here is implemented.
**Authority:** this file is the single canonical definition of coordinate frames, units, time bases and identifier formats. Specs and schemas link here instead of restating it.

## 1. Coordinate frames

All frames are right-handed. Lengths are metres.

| Frame | Symbol | Definition | Owner |
|---|---|---|---|
| Simulation world | `W` | MuJoCo world frame. **+Z up**, gravity along −Z. Origin and X/Y axes are those of the loaded scene. | Host |
| Robot root | `R` | Frame of the robot's floating-base body as defined in the robot's MJCF. Axis meaning (which axis is "forward") is declared per robot in `RobotModel.frames`. | Host |
| Robot body | `B:<name>` | Frame of a named MJCF body. | Host |
| XR reference | `X` | WebXR `local-floor` reference space: **+Y up**, −Z forward at session start, origin on the floor. | Client |
| Head | `H` | Viewer pose in `X`. | Client |
| Hand joint | `J:<left\|right>:<joint>` | WebXR Hand Input joint spaces, names as in the WebXR Hand Input specification. | Client |
| Controller grip / aim | `G:<left\|right>`, `A:<left\|right>` | WebXR `gripSpace` and `targetRaySpace`. | Client |
| Real-object anchor | `O:<id>` | Future. Pose of a tracked or approximated physical object, with stated uncertainty. | Future |

### 1.1 The one conversion boundary

Exactly one component converts between `X` and `W`: the **client frame adapter**. Everything on the wire, in the host and in every journal is expressed in `W`. No other code may apply an axis swap.

The session calibration transform `T_W_X` maps a point in `X` to `W`:

```
p_W = s · Rz(yaw) · C · p_X + t
C   = fixed axis change  (x_W, y_W, z_W) = (x_X, −z_X, y_X)      # Y-up → Z-up, proper rotation
```

- `s` is `interaction_scale` (simulation metres per XR metre). Default `1.0`. When `s ≠ 1` linear velocities scale by `s`; this is logged because it changes what a "push" means physically.
- `yaw` and `t` place the robot's workspace in front of the user (for example on a virtual bench) and change on recenter.
- `T_W_X` is recorded in the session manifest and again every time it changes (`calibration_changed` event). A journal without it is invalid.

### 1.2 Rotations

- **Wire and journal:** unit quaternion as a 4-array in **`[w, x, y, z]`** order, field name always ends in `_wxyz`. This matches MuJoCo.
- WebXR and Three.js use `(x, y, z, w)`; the client frame adapter reorders. A field without the `_wxyz` suffix must not hold a quaternion.
- Quaternions are normalised by the sender; receivers reject `| ‖q‖ − 1 | > 1e-3`.
- Angles are radians. Angular velocity is rad/s expressed in the frame named by the field.

## 2. Units

SI throughout. Field names carry the unit suffix so a value is never ambiguous.

| Quantity | Unit | Suffix |
|---|---|---|
| Length / position | metre | `_m` |
| Time duration | second | `_s` |
| Timestamp (monotonic) | nanosecond or millisecond | `_ns`, `_ms` |
| Linear velocity | m/s | `_mps` |
| Angular velocity | rad/s | `_radps` |
| Angle | radian | `_rad` |
| Mass | kilogram | `_kg` |
| Force | newton | `_n` |
| Impulse | newton-second | `_n_s` |
| Torque | newton-metre | `_nm` |
| Friction coefficient (MuJoCo sliding) | dimensionless | `_mu` |
| Frequency | hertz | `_hz` |

Degrees, centimetres, grams and g-forces do not appear in contracts. User-facing text may show friendlier units but must be derived from the SI field.

## 3. Time

| Time base | Symbol | Source | Notes |
|---|---|---|---|
| Simulation step | `sim_step` | Host, integer counter from 0 per run | The authoritative ordering of everything that affects physics. |
| Simulation time | `sim_time_s` | `sim_step × physics_timestep_s` | Derived, never independently accumulated. |
| Host monotonic | `t_host_ns` | Host monotonic clock | For latency and pacing measurements. Not wall-clock. |
| XR sample time | `t_xr_ms` | Client `DOMHighResTimeStamp` of the XR frame the sample belongs to | Client clock; unrelated to host clock until mapped. |
| Wall clock | `created_at` | Host, RFC 3339 UTC | Metadata only; never used for ordering. |

- **Clock mapping.** Client and host exchange ping/pong (`time_sync`) to estimate `clock_offset_ms` and its uncertainty (half the round-trip). Both are logged. Latency figures are always reported with that uncertainty.
- **Input latching.** An XR input sample affects physics only at a step boundary. The host records, for each sample it uses, the `sim_step` at which it was latched. Replay re-applies latched inputs by `sim_step`, which is what makes an embodied run re-executable.
- **Real-time.** "Real-time" means the host's measured real-time factor, state-publish rate, input rate and end-to-end latency are within stated budgets and are logged. It never means zero latency.

## 4. Identifiers and digests

| Thing | Format | Example |
|---|---|---|
| Run / session / event ids | UUIDv7 string (time-ordered) | `0193a1e2-7c4e-7a10-9b6f-3f2a5d0c1e77` |
| Content digest | `sha256:<64 hex>` over exact file bytes | `sha256:9f2c…` |
| Schema version | SemVer string in every document: `schema_version` | `"1.0.0"` |
| Requirement | `REQ-<DOMAIN>-NNN` | `REQ-XRI-004` |
| Acceptance criterion | `AC-<DOMAIN>-NNN<letter>` | `AC-XRI-004B` |
| Product requirement | `PRD-NNN` | `PRD-003` |
| Architecture decision | `ADR-NNNN` | `ADR-0005` |
| Milestone | `M-NN` | `M-05` |
| Risk | `RISK-NNN` | `RISK-012` |
| Owner decision | `DEC-NNN` | `DEC-017` |
| Capability (vision ledger) | as in `docs/project/CAPABILITY_INVENTORY.md` | `XR-02` |

Requirement domain codes: `SCN` scenario-engine, `PHY` physics-runtime, `RBT` robot-microduck, `XRR` xr-runtime, `XRI` xr-interactions, `EVL` evaluation, `AGT` agent-orchestrator, `OBJ` object-authoring, `MRO` mr-and-real-object, `PER` perception-realto-sim, `REC` dataset-recording, `RLT` rl-training, `AEV` autonomous-evaluation, `CNX` connectors, `DEV` platform-devex, `API` api-contracts.

IDs are never renumbered. A replaced requirement is marked `SUPERSEDED by <id>`.

## 5. Schema compatibility rules

- Contracts are JSON Schema 2020-12 files under `specs/`. The schema file is canonical; code models are checked against it by a contract test.
- Every document carries `schema_version`. A reader rejects a document whose **major** version it does not know. Minor versions only add optional fields.
- Unknown fields are rejected (`additionalProperties: false`) everywhere except inside an explicit `extensions` object. This keeps LLM output and hand-written scenarios from smuggling unvalidated data.
- Numeric bounds in schemas are **absolute sanity bounds**. Tighter, robot-specific bounds come from the robot profile and are enforced by the scenario compiler (see `specs/scenario-engine/requirements.md`).

## 6. Status and evidence words

Two separate vocabularies. Do not mix them.

**Requirement lifecycle** (in specs): `PROPOSED` → `OWNER-APPROVED` → `IMPLEMENTED` → `VERIFIED`; or `DEFERRED`; or `SUPERSEDED`.

**Evidence / provenance labels** (in evidence, reports, UI and docs): `CONFIRMED`, `PROPOSED`, `UNVERIFIED`, `DEFERRED`, `IMPLEMENTED`, `TESTED_ON_LINUX`, `TESTED_ON_WINDOWS`, `TESTED_ON_QUEST`, `MOCK`, `REPLAY`, `ESTIMATED`. Definitions and the proof ladder are in `docs/validation/EVIDENCE_RULES.md`.

`TESTED_ON_LINUX` is new (added with DEC-017). It means observed on the Linux development host and nothing more: it is not evidence for Windows or for the headset.
