---
name: sdd-design
description: Turn approved feature requirements into a technical design. Use for architecture, APIs, schemas, data flows, dependencies, state machines, migration and security decisions. Compare alternatives, reuse existing code, identify failure modes and request approval for irreversible or risk-bearing choices before implementation.
---

# /sdd-design — choose a credible implementation

## Mandate
Translate approved intent into the minimum architecture necessary to build and verify it. Keep product behavior separate from technical realization. A design document is a proposal unless an authorized engineer approves it.

## Inspection-first sequence
1. Read relevant `REQ-*` IDs and acceptance tests, project context, existing module boundaries and related code. Explicitly locate reuse opportunities and potentially conflicting interfaces.
2. Write **constraints and non-goals**: target runtime, backwards compatibility, operating costs, existing data, observability, security, deploy requirements.
3. Sketch **two credible options** for nontrivial choices and a smaller variant if possible. Compare complexity, failure behavior, migrations, performance, testing burden, operability, reversibility and cost. Do not create fake tradeoffs for trivial design.
4. Define **component responsibilities** and edge boundaries: APIs/commands/events, public exports, owned data, authorization, idempotency, retries, concurrency, clock/time semantics.
5. Specify **data contracts** and invariants. For schema change, consider old/new readers and writers, backfill, rollback constraints, dual-write hazards, indices, referential integrity, privacy and retention.
6. Design **negative paths**: unauthorized action, validation error, timeout, retry, partial failure, stale version, external service down, races and abusive input.
7. Perform **risk-proportional threat review**: asset, actor, entry point, trust boundary, abuse scenario, mitigation and test. High-impact changes require knowledgeable security review.
8. Define **verification hooks** by linking each architecture choice to unit/integration/contract/E2E tests and monitoring. A diagram is not evidence.
9. Document **decision records** and explicit alternatives rejected; mark unsettled external dependencies as blockers where necessary.
10. Invite review and obtain D2 approval before risky edits (identity, money, secrets, privacy, data migrations, irreversible external actions).

## Output
A design packet in `.sdd/changes/<id>/design.md`: context, current boundaries, requirements trace, architecture option matrix, recommended design, API/data contracts, sequence/state diagrams if helpful, migration/rollback, threat cases, observability, test implications, decision IDs and open gates. Use `references/playbook.md` and `references/common.md`.

## Hard constraints
No new infrastructure solely for elegance, no unexplained framework switch, no raw production credential access, no speculative performance promises. Do not confuse a SpecSync export check with business logic verification. Any change to approved behavioral intent requires `/sdd-change` or a newly approved spec delta.

## Exit criteria
The proposed implementation is clear enough for a developer to write narrowly scoped tasks; critical permission/data constraints are resolved or blocked; the decision maker knows the alternatives and reversal cost.
