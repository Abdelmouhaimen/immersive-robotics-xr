# Project domain skills — common contract

Read in order: `START_HERE_FOR_CLAUDE.md`, `.sdd/context/DECISIONS.md`, `docs/project/CAPABILITY_INVENTORY.md`, `docs/architecture/TECHNICAL_CONSTRAINTS.md` and the relevant approved spec. Current files are a **planning handoff**, not proof that any system is implemented.

## Absolute constraints

- Windows host with NVIDIA RTX 4070 and Meta Quest 3 client. **No WSL, Linux-required host paths, Docker Linux, or mandatory cloud.** Native Windows feasibility must be evidenced, not inferred from Linux docs.
- Microduck is initially **simulated**; physics engine is authoritative. No claimed physical deployment.
- Correctly distinguish generated config vs code; estimated force vs measured force; desktop emulator vs actual Quest; a pretrained checkpoint vs a genuinely trained/improved policy.
- Specs and acceptance tests are first-class. Write `REQ-*` IDs and link to real outputs when tests eventually execute. Never claim tests executed merely because the spec describes them.
- Owner delegates milestone sequencing. Make reversible implementation recommendations and expose unproven assumptions, without more multiple-choice interviews.
- Do not copy reference project UI, names, artwork, prompts or architecture wholesale. Check licenses and credit material usage.
- Respect privacy for hand/head/video tracking; only use locally captured data with explicit opt-in, retention and deletion.

## Status and evidence

Use `CONFIRMED`, `PROPOSED`, `UNVERIFIED`, `DEFERRED`, `IMPLEMENTED`, `TESTED_ON_WINDOWS`, `TESTED_ON_QUEST`, `ESTIMATED`, `REPLAY`, `MOCK` accurately. A README statement is evidence of upstream claims, **not** an observed test on this project hardware.

## Change lifecycle

For actual implementation work, use `/sdd-specify`, `/sdd-design`, `/sdd-plan`, `/sdd-implement`, `/sdd-verify`, `/sdd-reconcile`, `/sdd-review`. Project domain skills help those stages rather than replacing them. Reject undocumented requirements changes, unvalidated agent command execution and cherry-picked result reporting.
