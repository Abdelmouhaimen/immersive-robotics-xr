# Implementation playbook

## Example coding ticket

```
Task: T-001 — admin invitation creation
Authorized requirements: REQ-INV-001, AC-INV-001A/B
Allowed changes: invitation API, service, persistence and tests
Do not change: billing, permission model, frontend
Expected behavior: active admin creates pending invitation; nonadmin gets
403 with no record or queued email
Test strategy: API integration success, denied actor, queue failure/retry
Stop if: role model differs, schema migration is destructive,
email provider is invoked against production
```

## Evidence capture format

```markdown
# Slice T-001 implementation handoff
Change: CHG-...
Revision: <commit hash> OR <uncommitted diff; status summary>
Files changed: ...
REQ mapping: REQ-INV-001 -> tests/invitations/..., etc.
Commands:
- `npm test -- invitations` — PASS (observed: ...)
- `npm run typecheck` — NOT RUN (reason: unavailable)
Known limitations: ...
Scope departures: none / proposed approval required
State: IMPLEMENTED, NEEDS VERIFICATION
```

## Code review self-check

- Does the code handle *exactly* the authorized roles?
- Does failed authorization guarantee no side effects?
- Are input validation and domain invariant enforcement on the server boundary?
- Is each irreversible effect transactionally safe or recoverable?
- Can retries produce duplicate state or bill twice?
- Are time, locale and clock assumptions explicit?
- Do logs redact credentials/tokens and personal data?
- Does the public interface match the approved contract?
- Is test coverage meaningful or just mocking the code's internal calls?

## On failed tests

Classify: newly introduced regression, pre-existing baseline, test env failure, flaky nondeterminism, or unknown. Include evidence. Fix within authorized scope; if a fix changes requirement semantics, seek approval first. Never delete or skip a failing test to make reporting green unless explicitly approved with a documented replacement and risk.

## Brownfield guardrail

Search for existing feature patterns; check usages before renaming exports; don't duplicate existing entities/queues/tables because a plan says "add service". In stable systems, a minimal compatible change often matters more than a clean-slate architecture.
