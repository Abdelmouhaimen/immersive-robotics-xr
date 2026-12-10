# Contract backlog — changes identified but deliberately not made yet

**Status:** PROPOSED list (2026-11-11). Each item is made at the milestone that first needs it, as a versioned schema change with updated examples (procedure in `requirements.md` of this module). Listing them here keeps the version-1 contracts small without losing what the specification work uncovered.

## Fixed during the planning pass

| Item | What was wrong | Fix |
|---|---|---|
| `common.schema.json` → `Timestamp` | Only `format: date-time`, which validators do not enforce by default; this made `retention.delete_after: "manual"` in `motion-capture-session` impossible to validate (it matched both branches of a `oneOf`) | Added an RFC 3339 pattern; regression examples `motion-capture-session.manual-retention.json` (valid) and `invalid/motion-capture-session.bad-timestamp.json` |
| `generated-connector.schema.json` | An `armed` binding could omit `permission` | `permission` required when `state` is `armed`; regression example `invalid/generated-connector.armed-without-permission.json` |
| `wire-message.schema.json` → `Welcome` | No field for the role the host granted | Optional `role` added |

## Deferred

| # | Contract | Change | Needed by | Raised from |
|---|---|---|---|---|
| 1 | `wire-message` | Payload definitions for `scene_description`, `time_sync_request/response`, `calibration_changed`, `run_status` | M-02 / M-04 | api-contracts |
| 2 | `wire-message` | Payload definitions for `interaction_feedback`, `scenario_request`, `scenario_proposal`, `consent_changed` | M-05 / M-06 / M-13 | api-contracts |
| 3 | `wire-message` | View mode (VR / passthrough) and anchor-restored indication | M-14 | mr-and-real-object |
| 4 | Journal | A schema for each journal line type other than interaction events (latched input, scripted begin/end, run control, status change, overrun, error) | M-03 | evaluation |
| 5 | Suite file | Schema for locked suites (scenario digests, seeds, role, digest) | M-07 | evaluation |
| 6 | `evaluation-report` | First-class field for a fitted threshold (for example the force at which half of trials fall, with interval) | M-07 | evaluation |
| 7 | `robot-model` | Joint ranges for Microduck are placeholders in the draft example; fill from the compiled model | M-01 | api-contracts examples |
| 8 | `robot-model` → `bounds_profile` | Per-object limits (mass, size, speed, kinetic energy) | M-09 | object-authoring |
| 9 | `contact-mapping` | `grasp` block (force ceiling for held objects, grab distance) | M-09 | object-authoring |
| 10 | `interaction-event` | `launch` details for thrown objects, with a capped flag | M-09 | object-authoring |
| 11 | `scenario` → `ObjectSpec` | Decide whether an initial velocity field is wanted (currently none; objects start at rest) | M-09 | object-authoring |
| 12 | Failure library, bundle manifest | Index and bundle schemas | M-11 | evaluation |
| 13 | `perturbation` | `sensor_noise`, `actuator_scale`, `action_delay` exist in the schema; their compiler semantics are specified at M-11 | M-11 | scenario-engine |
| 14 | Search, challenge and audit records | New contracts; `evaluation-report` fields for untested hazards and the audit caveat | M-12 | autonomous-evaluation |
| 15 | `scenario` | Terrain operators (steps, ramps, patches, routes) in a new minor or major version; terrain bounds in `robot-model` | M-15 | perception-realto-sim |
| 16 | `common` → `GeneratedBy.author_kind` | A value for perception-proposed content; source-image digest on scenarios derived from photos | M-15 | perception-realto-sim |
| 17 | Real-object association record | New contract with stated pose uncertainty | M-16 | mr-and-real-object |
| 18 | `generated-connector` | `permission.expires_at`; a two-hand-confirm input kind; driver manifest and binding audit-event contracts | M-19 / M-20 | connectors |

## Known limits of schema validation (enforced in code, covered by requirements)

- A quaternion's unit norm cannot be expressed in JSON Schema; the per-component bound is only a sanity check. Receivers check `| ‖q‖ − 1 | ≤ 1e-3` in code (CONVENTIONS §1.2).
- Robot-specific bounds (maximum force, impulse, payload, slope) are in the robot manifest and enforced by the scenario compiler, not by the scenario schema, whose numeric limits are absolute sanity bounds only.
- Cross-document rules (a held-out scenario digest must not appear among training inputs; a body name must exist in the model) are semantic checks in code.
