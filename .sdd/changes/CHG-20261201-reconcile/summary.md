# CHG-20261201-reconcile: traceability reconciliation (13 modules)

Only the "Traceability" last cell of each row was changed. Sources: `.sdd/changes/CHG-*/evidence.md`, MILESTONES status lines, NEMESIS_PARITY. Nothing is TESTED_ON_WINDOWS. TESTED_ON_QUEST (USB) only where Quest evidence exists (m07).

| Module | IMPLEMENTED | PARTIAL | NOT RUN | DEFERRED |
|---|---|---|---|---|
| agent-orchestrator | 0 | 8 | 3 | 0 |
| api-contracts | 1 | 12 | 0 | 0 |
| autonomous-evaluation | 4 | 3 | 2 | 0 |
| connectors | 0 | 0 | 11 | 0 |
| evaluation | 6 | 8 | 0 | 0 |
| perception-realto-sim | 1 | 5 | 3 | 0 |
| physics-runtime | 9 | 5 | 0 | 0 |
| platform-devex | 3 | 8 | 3 | 0 |
| rl-training | 6 | 3 | 2 | 0 |
| robot-microduck | 8 | 6 | 0 | 1 |
| scenario-engine | 6 | 5 | 3 | 0 |
| xr-interactions | 7 (2 also device) | 7 | 0 | 0 |
| xr-runtime | 4 (3 on Quest, USB) | 9 | 1 | 0 |

## Spec drift noticed (code vs spec; spec not changed)
- REQ-API-006 / XRR-002: live bench socket uses flat messages, not the wire-message envelope.
- REQ-XRR-001: pairing is a cookie after a code, not a token inside `hello`.
- REQ-PHY-012: live bench resets on instability and journals it; spec says halt with status error.
- REQ-SCN-004 / RBT-012: impulse limit in code is 3 N·s; spec placeholder 1.5 N·s.
- REQ-RBT-014 / XRI-004: six push-target boxes (legs too), not only trunk and head; bit-identity holds only with sparse Jacobian.
- REQ-XRI-002: fingertip and controller proxies only; no palm proxy.
- REQ-XRI-005: code limits speed only near the robot (bench-push@1.1.0); spec has a flat limit.
- REQ-XRI-009: two-palm estop gesture not implemented.
- REQ-XRI-014: pointer drag applies a capped force directly, not through proxy guard rails.
- REQ-AGT-002: OpenAI author is primary; offline author is only a fallback (spec: offline default).
- REQ-AGT-005 / AGT-009 / PER-007: remote providers approved by DEC-020; speech is transcribed by Deepgram, not host-locally.
- REQ-RLT-001: "training not available" is superseded by CPU training (M-17/M-18).
- REQ-EVL-011: claim level names in code (no_claim, candidate_better) differ from spec names.
- REQ-DEV-008: fetch command is `scripts/fetch_assets.py`, not `irsp assets fetch`.
- REQ-DEV-012: evidence files lack revision and dirty flag (not a git repository).
- REQ-PER-003: friction range comes from the vision model, not a published lookup.
- Unfilled statuses: still `PROPOSED` in each requirement body; this change does not alter them.
