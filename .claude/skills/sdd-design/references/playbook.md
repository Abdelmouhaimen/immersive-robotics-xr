# Design packet reference

## Option comparison example

| Criterion | A: use existing queue | B: create new service |
|---|---|---|
| Addresses requirement | Yes | Yes |
| New operations burden | Low | High |
| Retry consistency | Leverages current worker | New guarantees needed |
| Time to first slice | Shorter | Longer |
| Failure containment | Existing blast radius | Separate service |
| Reversibility | High | Medium |
| Recommendation | A unless scale evidence demands B | Deferred |

## Standard template

```markdown
# Design — CHG-<id>
Status: PROPOSED / APPROVED
Target requirements: REQ-... (links)

## Constraints / what exists
OBSERVED: ... (file paths, revision)
APPROVED: ...
UNKNOWN: ...
## Architecture choice
Option A: ...
Option B: ...
Decision: ... | DEC-... | approver: ... | date: ...
## Boundaries and contracts
Owner module: ...
Inputs, outputs, errors: ...
Authentication and authorization: ...
Idempotency and retries: ...
State machine: ...
## Data model and migrations
Tables/fields, invariants, compatibility, rollback limitations
## Security and reliability
Assets, trust boundaries, misuse, mitigation, validation
## Performance and operations
Expected workload (assumption if unknown), bottlenecks, SLOs
## Test architecture
REQ → unit/integration/E2E/security/contract assertions
## Remaining risks, questions, approvals
...
```

## Threat-driven review questions

- Can a direct API call bypass UI permission checks?
- Could one tenant enumerate or access another tenant's resources?
- Could a replayed job cause duplicate effects or charges?
- What data reaches logs, metrics, emails, third-party APIs, or LLM prompts?
- What happens during partial infrastructure failure?
- Can a migration be rolled back with already-written new data?
- Is there a human stop or appeal for consequential automated decisions?

## Choosing diagrams

Use diagrams only if they clarify: sequence for distributed calls, state machine for lifecycle rules, data-flow for privacy/trust, deployment map for operations. Keep them consistent with text and tests. Avoid decorative architecture pictures.

## ADR mini-format

`DEC-NNN: Context / Decision / Alternatives / Consequences / Revisit trigger / Owner / Approval state`. A proposal is not an approved ADR simply because an AI wrote it.
