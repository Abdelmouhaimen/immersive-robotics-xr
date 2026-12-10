# Change proposal — CHG-20261111-foundation-plan
Status: NEEDS-DECISION (awaiting owner review)
Type: OPERATIONAL (planning and repository foundation; no product behaviour implemented)

## Motivation and current state
- Approved current rule: owner decisions DEC-001…DEC-016; new owner direction DEC-017 (develop for now on a Linux PC without a GPU).
- Observed implementation: none. The repository held a planning brief, skills and templates.
- Proposed outcome: an engineering plan, architecture decisions, specifications, data contracts and validators that a developer can follow from zero, without mistaking the plan for an implementation.

## Requested delta
| Area | Before | Proposed after | Decision owner |
|---|---|---|---|
| Development platform | Windows + RTX 4070 only, PowerShell (DEC-007/008) | Linux CPU-only now; OS-neutral commands; Windows verified at M-10 (DEC-017, DEC-018, ADR-0001) | Owner |
| XR client | Undecided (ARCH-001) | WebXR in Quest Browser (ADR-0002) | Owner |
| Physics authority, transport | Undecided (ARCH-002/003) | Host-authoritative MuJoCo; WebSocket + validated JSON (ADR-0003/0004) | Owner |
| Push mapping | Undecided (ARCH-004) | Force-limited virtual-coupled proxy; estimated forces (ADR-0005) | Owner |
| Scenario language and authoring | Undecided (ARCH-005) | Typed data, reject-not-clamp; offline default author (ADR-0006/0007) | Owner |
| Evidence | Principles only | Run journal, replay by re-execution, proof ladder (ADR-0008, EVIDENCE_RULES) | Owner |
| Spec tooling | Optional SpecSync / NotarAI | Markdown + JSON Schema + in-repo validators (ADR-0009) | Owner |
| Training | Deferred, unplanned (ARCH-008) | Separate plane, GPU-gated spike M-17 (ADR-0011) | Owner |
| Provenance | Policy text | Clean-room rule; assets fetched not committed; mesh licence flagged (ADR-0012) | Owner |
| Roadmap | None | 22 milestones M-00…M-21 with gates | Owner (sequencing delegated by DEC-013) |
| Specifications | None | 16 modules, 194 requirements, all `PROPOSED` | Owner, per module |
| Contracts | Named only | 14 JSON Schemas with 18 valid and 11 must-reject examples | Owner |
| Agent instructions | Windows-only wording | `CLAUDE.md`, `AGENTS.md`, `README.md` rewritten for DEC-017 | Owner |

## Scope and excluded work
- In: documents, schemas, example documents, two document validators.
- Out: any application code, any installation, any download of robot assets, the M-01 and M-02 spikes, git initialisation.

## Impact and reversibility
- No data, API, consumers or migration. Fully reversible: every file is text.
- `CLAUDE.md`, `AGENTS.md`, `README.md`, `.sdd/context/DECISIONS.md`, `.sdd/context/assumptions.md` and `scripts/validate_foundation.py` were modified in place; there is no git history to diff against, so the originals are not preserved in the repository. The original brief `START_HERE_FOR_CLAUDE.md` and all files under `docs/project/`, `docs/references/`, `templates/` and `.claude/skills/` are unchanged.
- Renames relative to `docs/planning/SDD_DELIVERABLES.md`: `specs/windows-devex` → `specs/platform-devex`; `WINDOWS_COMPATIBILITY_MATRIX.md` → `PLATFORM_COMPATIBILITY_MATRIX.md`. Added beyond that list: `PLAN.md`, `CONVENTIONS.md`, `contact-mapping` and `wire-message` contracts, `SCHEMA_BACKLOG.md`.

## Decision and approvals
Approver: NOT RECORDED
Approved revision/scope: NOT APPROVED
Questions for the approver: `PLAN.md` §8.
