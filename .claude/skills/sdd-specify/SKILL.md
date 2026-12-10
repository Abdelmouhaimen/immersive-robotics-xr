---
name: sdd-specify
description: Write or revise approved behavioral specifications for a feature or module. Use when requirements interrogation is complete or when the user asks for acceptance criteria, invariants, SHALL statements, examples, edge cases, functional/nonfunctional contracts or traceability. Separate normative owner intent from observed code and assumptions; do not silently resolve consequential questions.
---

# /sdd-specify — produce testable intent

## Preconditions
Read latest discovery packet, owner decisions, existing canonical requirements, relevant code/tests (for brownfield), and project constraints. If no discovery exists, construct a first draft from the request and label assumptions. D1 owner approval is mandatory before treating a new production behavior as authoritative.

## Steps
1. Define **module and boundaries**: primary user/actor, trigger, expected observable outcome, excluded behavior and downstream side effects.
2. Reconcile with **existing requirements**: stable IDs, superseded requirements, compatibility commitments, architecture constraints. Never renumber because a new item was inserted.
3. Capture **behavior** as `The system SHALL ...` where warranted; put rationale in notes, not in a vague requirement. One independently testable obligation per ID.
4. Add **preconditions/postconditions**, invariants, permissions, state transitions, errors, retries, concurrency and abuse limits where relevant. State the invariant in falsifiable terms.
5. Write **acceptance criteria** for happy, negative, boundary, and failure paths. Use Gherkin or concise explicit scenarios. Avoid test methods that lock in irrelevant implementation details.
6. Write **NFRs** with measurable thresholds and context (e.g. p95, concurrency, target environment) or mark threshold `NEEDS-DECISION`. Never invent SLAs.
7. Write **out-of-scope** and migration/compatibility requirements; avoid accidental scope creep.
8. Link each requirement to **expected verification method** (unit, integration, E2E, contract, threat review, manual) and evidence owner. Planned check is not executed evidence.
9. Find contradictions with user intent and platform capabilities; surface decision forks rather than silently selecting one.
10. Present `spec diff` to owner for approval. Save only the approved canonical state; unapproved text is a `PROPOSED` draft.

## Canonicality
Default path is `specs/<module>/requirements.md`. If another documented tool owns normative requirements (e.g. NotarAI YAML), create its native format with proper validation **only when configured**; put a pointer in Markdown instead of conflicting behavioral statements. If SpecSync governs a module, follow its requirements/contract format and scaffold via its CLI, not by overwriting native files.

## Quality gate D1
A requirement is acceptable when a knowledgeable person could determine PASS/FAIL by observing the system. Explicitly check actor, precondition, action, expected result, denied actors, boundaries, side effects, and exclusions. Unresolved security or money/data-integrity semantics block approval; cosmetic preferences may be deferred. See `references/playbook.md`.

## Handoff
Output the approved/draft requirement IDs, behavior summary, rejected assumptions, test outline, linked change workspace, approval status and recommended `/sdd-design`. Consult `references/common.md`.
