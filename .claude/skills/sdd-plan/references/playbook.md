# Slice planning reference

## Example vertical slices for invitations

| Task | Requirements | Deliverable | Tests | Depends on |
|---|---|---|---|---|
| T-001 | REQ-INV-001 | Admin API creates pending record and enqueues email | API success, auth denial, job stub | Approved schema |
| T-002 | REQ-INV-002 | Signed token acceptance with expiry | expired/tampered/duplicate token tests | T-001 |
| T-003 | REQ-INV-003 | UI invites and shows pending status | accessibility + E2E role tests | T-001 |
| T-004 | REQ-INV-001/002 | Retry and provider failure recovery | idempotency, queue outage tests | T-001 |

T-003 and T-004 might be parallel after T-001, if UI contract and worker state are stable.

## Plan file skeleton

```markdown
# Implementation plan — CHG-<id>
Status: PROPOSED / APPROVED
Spec revision: <commit/hash or path>
Design decision references: DEC-...

## Objective
... (one sentence)
## Dependencies and critical path
...
## Slices
### T-001 — <observable behavior>
Requirement(s): REQ-...
Owner/agent: ...
Preconditions: ...
Allowed scope: ...
Explicitly excluded: ...
Implementation notes: ... (not compulsory code design)
Tests to add: ...
Commands to run: ... (as observed in repo)
Acceptance: ... (objective)
Risk and rollback: ...
Status: READY / BLOCKED / IN PROGRESS / VERIFIED
## Coverage table
REQ | Task(s) | Expected proof
## Handoff and merge order
...
```

## Delegation anti-patterns

- An "entire backend" task and an "entire frontend" task with no shared interface contract.
- A vague "implement requirements" task that lets an agent decide business semantics.
- Parallel agents rewriting the same schema or config.
- A review task that begins before independent test evidence exists.
- Milestones defined only by file creation, not behavior.

## Estimation

Use complexity/uncertainty labels (`low/medium/high`) rather than fabricated hours. If the owner asks for estimates, qualify them and identify unknowns requiring a spike.
