# Workflow orchestration — decision tree and handoffs

## Suggested default sequence

```
IDEA / REQUEST
  |
  +-- Is intent unclear? -> interrogate -> discovery packet
  |
  +-- Is repo unfamiliar? -> bootstrap -> context/rules
  |
  +-- Has approved behavior? -> specify -> owner D1
  |
  +-- Need architecture choice? -> design -> engineer D2
  |
  +-- Need small tasks? -> plan -> task ready
  |
  +-- Implement one slice -> implement -> diff + tests
  |
  +-- Actual proof? -> verify -> D4
  |
  +-- Alignment? -> reconcile -> drift findings
  |
  +-- Independent critique -> review -> merge recommendation
  |
  +-- Release risk? -> release -> human D5 decision
```

No arrow represents automatic approval. A failing gate loops back to the relevant stage. In an incident, perform only authorized mitigation first, then document and reconcile.

## Workflow selection

**Minimal (tiny bug):** explain observed issue → expected approved behavior → reproduce → small fix → regression test → review. Maybe one short `.sdd/changes/.../proposal.md`, not ten files.

**Standard (durable feature):** discovery, module requirements, design when needed, slices, implementation, actual tests, drift review, independent review, release packet.

**High-assurance:** additionally obtain experts for threat/privacy/data, formal API/schema contracts, migration rehearsal, strong nonfunctional evidence, auditable waivers, gradual rollout and postrelease validation.

## Handoff example

```markdown
# Active change handoff
ID: CHG-20261110-invitations
Stage: D3 implementation
Active task: T-001
Approved requirements: REQ-INV-001; AC-INV-001A/B
Approved design: DEC-004 (existing queue)
Allow: invitation API/service/tests
Do not change: permissions policy or production config
Expected checks: npm test -- invitations, npm run typecheck
Block on: schema change that cannot be reversed
Reviewer: separate engineer or review agent
```

## Progress check-in

Never say "complete" for an unverified stage. Use a single short state summary:

```
Finished: requirements draft; no code changes
D1: PENDING, owner approval needed for expiry and role policy
Next: clarify Q-002, then /sdd-design
```

## Recovery after lost context

If conversational context is unavailable, reopen artifacts from `.sdd/`, repo history and CI, then explicitly distinguish observed state from missing approval records. Do not recreate fake approvals to keep the plan progressing.

## When to stop

A critical requirement lacks an authorized decision; permission to modify external systems is absent; tests fail against mandatory requirements; a release decision belongs to a human. Stop that action, provide a useful handoff, and continue only independent low-risk work if possible.
