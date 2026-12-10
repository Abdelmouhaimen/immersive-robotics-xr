# Review reference — finding quality

## Good finding example

```
HIGH — Unauthorized invitation can reach email queue
Location: src/invitations/service.ts:88 (if actually inspected)
REQ: REQ-INV-001 denied-actor acceptance
Evidence: handler checks auth after scheduling side effect;
nonadmin request could enqueue an email even when HTTP result is 403.
Impact: spam and unintended data disclosure.
Suggested fix: move authorization ahead of all state/side effects,
add integration assertion that the queue remains unchanged.
```

Only include a line number if observed; otherwise say `location not inspected`.

## Prioritization

- **BLOCKER**: exploitable auth/data-isolation bypass, loss/corruption, catastrophic unsafe behavior, critical spec violation.
- **HIGH**: reliable incorrect behavior, important missing negative tests, broken compatibility or rollback.
- **MEDIUM**: bounded fault, maintainability hazard likely to cause regression, weak test.
- **LOW**: small clarity/performance/consistency issue without meaningful risk.
- **QUESTION**: unclear requirement/design, cannot conclude defect.

## Review template

```markdown
# Independent review — CHG-<id>
Code revision / diff: ...
Spec revision: ...
Review independence: YES / NO
Files/tests examined: ...
Tests executed by reviewer: ... / NOT RUN

## Findings (highest severity first)
### REV-001 — <title>
Severity: ...
Source: <path:line or not inspected>
Requirement: ...
Evidence: ...
Expected vs actual: ...
Remediation: ...

## Missing evidence / unresolved questions
...
## Verdict
APPROVE / REQUEST_CHANGES / INCOMPLETE_EVIDENCE
Scope of verdict: ...
```

## Useful independent questions

- What is the strongest argument this implementation is wrong despite green tests?
- Can a user exploit an undocumented route/handler to bypass the intended UI?
- What would fail under retries or a partial database transaction?
- Did the change reproduce code that the repo already had?
- Is the stated exception/waiver actually approved by the right party?
- Would rollback restore the old contract and data safely?

## Review integrity

Avoid unverifiable "looks good" claims. If the agent was also the implementer, disclose that the review is self-review and recommend another reviewer for high-risk changes. No review prompt can confer production approval authority.
