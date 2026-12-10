# Release readiness reference

## Packet skeleton

```markdown
# Release decision — CHG-<id>
Target code revision: ...
Target spec revision: ...
Target environment: ...
Release owner: ... / NOT IDENTIFIED
Deployment action: NOT EXECUTED

## Approval gates
| Gate | Evidence reference | Status | Owner |
|---|---|---|---|
| D1 product intent | ... | APPROVED/PENDING | ... |
| D2 design/security | ... | APPROVED/PENDING/N/A | ... |
| D3 scope | ... | PASS/BLOCKED | ... |
| D4 observed verification | evidence.md | PASS/FAIL/INCOMPLETE | ... |
| Drift | drift.md | NO_KNOWN_DRIFT/OPEN | ... |
| Independent review | review.md | APPROVE/REQUEST_CHANGES | ... |

## Rollout / blast radius
Candidate strategy: flag/canary/full rollout; capabilities observed: ...
Monitoring and owner: ...
Smoke tests (NOT RUN before release): ...
Stop/rollback triggers: ...
Migration reversal constraints: ...

## Residual risks and approved waivers
... (approver, exact scope, date)
## Verdict
READY_FOR_HUMAN_GO_NO_GO / NO_GO / INCOMPLETE
Human authorization to deploy: NOT GIVEN / RECORDED
```

## Anti-patterns

- "Unit tests pass, so we're safe to ship" without reviewing production effects.
- Calling a schema change reversible because the code can be rolled back.
- Assuming CI `success` authorizes a production deployment.
- Announcing an owner signed off when they only reviewed a draft.
- Reporting post-deploy metrics before a deployment actually occurred.

## Post-release handoff

If the user separately authorizes deployment through an available tool, use the existing release process and report observed results. Afterward update evidence with smoke-test outcomes and operational findings. If deployment is not requested or unavailable, stop at the decision packet; the user can carry it into their deployment system.
