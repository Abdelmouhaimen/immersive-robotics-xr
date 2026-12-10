# Project context

Status: DRAFT (2026-11-11) — produced by the planning pass; awaiting owner review.

- **Repository / baseline:** not a git repository at the time of planning (no commit to cite). Initialising git is recommended before M-01 so evidence can cite revisions.
- **Classification:** greenfield, planning stage. No application code exists.
- **Purpose and users (APPROVED via DEC-001…DEC-004):** a natural-language-authored, evidence-driven robot test bench with embodied VR interaction, for robotics developers, engineers and researchers; hackathon first, research tool and possible startup after.
- **Existing behaviour inventory (OBSERVED):** none. Two repository validators exist and pass; they check documents only.
- **Runtime / build / test commands (OBSERVED on Linux, 2026-11-11):**
  - `python3 scripts/validate_foundation.py`
  - `python3 scripts/validate_contracts.py` (needs `jsonschema` ≥ 4.18; or `uv run --with jsonschema python scripts/validate_contracts.py`)
  - All other commands in `docs/architecture/adr/ADR-0010-repository-layout.md` are planned and do not exist.
- **Environment boundaries:** one developer machine (Linux, CPU-only, DEC-017) plus a Quest 3. No staging or production. Windows machine is a later verification target (DEC-018, awaiting confirmation).
- **Spec authority:** see ADR-0009 table. Owner decisions in `.sdd/context/DECISIONS.md`; behaviour in `specs/<module>/requirements.md`; contracts in `specs/**/*.schema.json`; conventions in `docs/architecture/CONVENTIONS.md`; sequencing in `docs/planning/MILESTONES.md`.
- **SDD level:** spec-anchored. Rationale: a maintained research tool whose claims must stay checkable; specs persist and are approved by a person; code is written in small slices against requirement IDs.
- **Change gates by risk:**
  - Light (typo, doc fix, test-only): note in the change workspace + validators pass.
  - Standard (a requirement implemented or changed): proposal → design note or ADR → plan → implementation with tests → evidence → review.
  - High (contact model, evidence rules, anything touching consent, network exposure, devices, training claims): standard path plus threat-model review and explicit owner approval.
- **Owner roles and approvals:** the project owner approves product behaviour, ADRs, gates, any use of remote services, any asset-licence decision. The architect/agent proposes and implements. Verification and review are separate passes.
- **Data / security classification:** local only. No personal data stored before M-13. No credentials required. See `docs/architecture/THREAT_MODEL.md`.
- **Conventions to preserve:** existing `.claude/skills/` (21 skills) unchanged; templates under `templates/`; evidence vocabulary in `CLAUDE.md`.
- **First pilot work:** M-01 (Microduck walks under its policy on this machine) and M-02 (headset link), both feasibility spikes.
- **Open assumptions and risks:** `.sdd/context/assumptions.md`, `docs/planning/RISK_REGISTER.md`.
