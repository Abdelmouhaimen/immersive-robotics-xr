# ADR-0009 — Specification tooling: Markdown + JSON Schema + in-repository validators; no external spec tool for now

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval.
- **Date:** 2026-11-11
- **Covers:** DATA-10, DEC-014.

## Decision

1. **Spec-anchored development.** People approve behaviour; specifications persist and are the reference; code is written in small slices against requirement IDs; tests and measurements decide whether a requirement is met.
2. **Canonical sources, one per kind of statement:**

| Kind of statement | Canonical location |
|---|---|
| Owner decisions | `.sdd/context/DECISIONS.md` |
| Module behaviour (`REQ-*`, `AC-*`) | `specs/<module>/requirements.md` |
| Data contracts | `specs/**/*.schema.json` |
| Frames, units, time, identifiers | `docs/architecture/CONVENTIONS.md` |
| Architecture decisions | `docs/architecture/adr/ADR-NNNN-*.md` |
| Sequencing | `docs/planning/MILESTONES.md` |
| Capability coverage | `docs/planning/BACKLOG_TRACEABILITY.md` |
| What was actually observed | `.sdd/changes/<id>/evidence.md` and run directories |

   Other documents link to these and do not restate normative text.
3. **Two small validators in the repository, standard library plus `jsonschema`:**
   - `scripts/validate_foundation.py` — required files, skills, capability IDs, requirement-ID uniqueness, every capability mapped to a milestone, every milestone referenced by at least one requirement.
   - `scripts/validate_contracts.py` — schemas are valid, references resolve, valid examples validate, must-reject examples are rejected.
4. **Neither SpecSync nor NotarAI is adopted now.** Both remain candidates to revisit when there is code whose drift from the specs needs policing.

## Evidence on the two tools (read through a page summariser on 2026-11-11; not installed or run)

| | NotarAI | SpecSync |
|---|---|---|
| Licence | Apache-2.0 | MIT |
| Form | Rust binary; YAML specs under `.notarai/` | Rust binary; `*.spec.md` module specs |
| Windows | A Windows x86_64 binary is listed | **Conflicting statements**: one README says Windows binaries exist; the CorvidLabs repository says Windows "is not a supported target as of 6.0" and points to WSL |
| Maturity signals | 0 stars, about 120 commits, last commit April 2026 | 0 stars on the linked repository, last commit July 2026 |

## Why not now

- There is no code yet, so there is no code-to-spec drift to detect. Both tools mainly earn their keep after implementation exists.
- Each tool has its own canonical file format. Adopting one now would mean rewriting the requirements into that format, or keeping two sources of truth — which the project's own principles forbid.
- SpecSync's Windows status is contradictory and one of its documented routes is WSL, which the project excludes on Windows.
- Both are small projects; depending on them for the core record is a risk without a matching benefit today.

## Revisit when

M-07 is complete and there are several implemented modules. Evaluate one tool (not both) on: runs natively on Linux and Windows without WSL, can consume the existing Markdown/JSON Schema without duplicating normative text, and catches a seeded drift in a trial. NotarAI is the first candidate because its Windows binary claim is unambiguous.

## The review loop

understand → interrogate (only for a genuine unresolved blocker) → specify → design/ADR → plan slices → implement → verify → reconcile → review → release. The matching skills are in `.claude/skills/`. Each change gets a workspace under `.sdd/changes/CHG-YYYYMMDD-slug/` using the templates in `templates/change/`. Gate definitions D0–D5 are in `docs/references/SDD_OPERATING_PRINCIPLES.md`.
