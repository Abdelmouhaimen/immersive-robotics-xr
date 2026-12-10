---
name: sdd-change
description: Govern a modification to already approved feature behavior or technical contracts. Use for feature changes, bug fixes that alter rules, migrations, breaking APIs and scope expansions. Produce an explicit proposal/delta with impact analysis, authority, compatibility and approvals; preserve stable requirement IDs and auditability.
---

# /sdd-change — change approved intent deliberately

## Purpose
Keep durable specs useful after first delivery. Differentiate **a defect correction within approved behavior** from **a product change to approved behavior**. The latter cannot be legitimized by quietly editing the requirement after writing code.

## Determine change class
- `BUG` — current code violates an unchanged approved requirement. Fix code/test; don't rewrite the rule.
- `FEATURE` — new approved behavior or user journey.
- `RULE CHANGE` — permission, policy, limit, retention, state transition or business semantics change.
- `CONTRACT CHANGE` — public API/schema/event format, with compatibility considerations.
- `OPERATIONAL` — infrastructure/process changes without user-facing behavior, still potentially risky.
- `INCIDENT FAST-PATH` — urgent mitigation under authorized incident policy, followed by retrospective spec reconciliation.

## Workflow
1. Inspect current canonical spec, change history, code/test behavior, active consumers and prior rationale.
2. Capture change request in `.sdd/changes/CHG-YYYYMMDD-slug/proposal.md`: motivation, requested outcome, existing behavior, proposed delta, excluded behavior and requester.
3. Write **before/after behavior** for impacted `REQ-*`. Maintain IDs for unchanged obligations; add new IDs or explicit supersession for changed rules. Never retroactively fake old approval.
4. Analyze impact: users, roles, contracts, data, migration/backfill, docs, tests, SDKs, pricing or privacy, cross-team dependencies, rollback and timing.
5. Identify decision owners and approval class. High-impact auth/data/money changes require appropriate specialized review. Add failure/abuse scenarios.
6. For material unresolved intent, route to `/interrogate`. For clear approved intent, route to `/sdd-design`, `/sdd-plan` and implementation.
7. If SpecSync's change lifecycle is active, respect its official change states/approval and evidence mechanisms; do **not** parallel-authorize a separate workflow. If NotarAI owns YAML specs, reconcile through its propose-and-approve model.
8. Ensure canonical specs are updated at the designated approval/acceptance point, with code and tests synchronized to the same effective behavior. In staged migrations, document transitional behavior explicitly.
9. After delivery, record acceptance, exact revision, which old requirement was superseded and whether documentation/consumers were notified.

## Output and gate
Status `DRAFT`, `NEEDS-DECISION`, `APPROVED`, `IMPLEMENTING`, `VERIFIED`, `ACCEPTED` or `REJECTED` as applicable; never infer a transition without owner approval/evidence. Use `references/playbook.md`. D1 approval precedes production behavior changes except authorized incident mitigation.

## Failure modes
Silent scope creep; treating code as the contract because it deployed; deleting historical requirement IDs; declaring migration rollback safe without analyzing new data; using a reviewer agent's approval as product-owner authorization.
