# Change-management reference

## Proposal skeleton

```markdown
# Change proposal — CHG-<id>
Class: BUG / FEATURE / RULE CHANGE / CONTRACT CHANGE / OPERATIONAL / INCIDENT
Status: DRAFT / APPROVED / ...
Requested by: ...
Decision owner: ...

## Problem and evidence
Observed current behavior: ... / NOT OBSERVED
Approved current rule: REQ-... / source
Motivation and desired result: ...
## Proposed delta
| REQ | Before | After (PROPOSED) | Approval owner |
|---|---|---|---|
| REQ-... | ... | ... | ... |
## In scope / out of scope
...
## Impact
Permissions / API consumers / schema / data / privacy /
security / migration / tests / docs / rollout / rollback
## Alternatives and costs
...
## Open questions and decisions
...
## Approval record
Status: NOT APPROVED
Approved by / date / exact delta: ...
```

## Decision branch: requirement vs implementation

When an issue occurs:
1. Can you point to an approved requirement?
2. Does code violate it? If yes, likely bug; fix code and add test.
3. Does the owner actually want a new outcome? If yes, write a change delta and obtain approval.
4. Is behavior currently undocumented? Mark ambiguity and interview; don't assume code is approved intent.
5. Is immediate mitigation essential? Follow existing incident authority; minimize irreversible effects and document retrospectively.

## Compatibility checklist

- Version clients and API consumers; determine whether behavior changes break assumptions.
- Additive vs breaking schema: old/new readers/writers, data backfill, revert constraints.
- Events and queues: consumers may retry messages produced under older contract.
- Security: permission expansion usually requires stronger review than UI copy changes.
- Rollout: flag, canary, monitoring, rollback and owner signoff.

## Tools

SpecSync 5.x documents an approved change lifecycle (`draft → approved → implementing → verifying → accepted → archived`) with evidence bound to revision; use official CLI when installed. NotarAI recommends propose-and-approve reconciliation and deterministic checks. This pack must not pretend either tool is configured just because it exists in the README.
