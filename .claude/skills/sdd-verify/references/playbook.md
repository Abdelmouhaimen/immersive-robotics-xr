# Verification reference — result taxonomy and matrix

## Coverage matrix

| REQ | Critical? | Evidence method | Actual result | Command/ID | Gap |
|---|---|---|---|---|---|
| REQ-INV-001 | Yes | API integration: admin path | PASS/FAIL/NOT RUN | ... | ... |
| REQ-INV-001 | Yes | API negative: nonadmin | PASS/FAIL/NOT RUN | ... | ... |
| REQ-INV-002 | Yes | Expiry/tamper/replay tests | PASS/FAIL/NOT RUN | ... | ... |
| REQ-INV-003 | No | Screen-reader/accessibility smoke | PASS/FAIL/NOT RUN | ... | ... |

For every PASS, record what was executed and what passed. For every untested row, identify whether a future test or a human risk waiver is necessary.

## Evidence file template

```markdown
# Verification — CHG-<id>
Code revision: <hash> / dirty tree summary
Spec revision: <hash or document version>
Environment: <local/CI/staging; details without secrets>
Verifier: <agent or human; independent Y/N>
Date: <known date or omitted>

## Results
| Check | Command / test ID | Observed outcome | Status | REQ |
|---|---|---|---|---|
| Unit ... | `...` | <exit code; count> | PASS | REQ-... |
| Integration ... | ... | command unavailable | NOT RUN | REQ-... |

## Adversarial cases
... observable tests for denied actors, stale/replayed requests, concurrent effects
## Contract results
SpecSync: PASS/FAIL/NOT INSTALLED
NotarAI: PASS/FAIL/NOT INSTALLED
Structural check caveat: not a behavior proof
## Gaps and risks
...
## Verdict
D4 PASS / BLOCKED / INCOMPLETE; rationale; reviewer; necessary approval
```

## Required distinction

`PASS`: check executed, exit status confirms expected result.
`FAIL`: check executed, relevant condition failed.
`NOT RUN`: check not executed (permissions, missing command, no environment).
`BLOCKED`: prerequisite missing (e.g., no test credentials permitted).
`INCONCLUSIVE`: observed but unreliable (flakiness, ambiguous assertion).
`WAIVED`: recorded approval by authorized reviewer, not equivalent to PASS.

## Threat-oriented verification examples

- Direct API role bypass, including alternate routes and service-to-service endpoints.
- Tenant-ID tampering, path traversal, mass assignment and insecure object references.
- Duplicate job delivery, idempotency token collision, wrong ordering, late response.
- Rate limiting and error response leakage.
- Log/trace scrubbing for tokens and personal information.

Choose a relevant subset. Don't report a security assessment as complete after a few simplistic tests.
