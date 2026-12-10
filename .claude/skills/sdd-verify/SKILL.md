---
name: sdd-verify
description: Independently verify implemented software against requirement IDs using executable tests, contract checks, security checks and evidence tracking. Use when verifying after code changes, before PR merge or release, or when asked whether requirements are actually met. Report PASS/FAIL/NOT RUN with commands, revision and gaps; never fabricate results.
---

# /sdd-verify — obtain observed evidence, not assurances

## Mission
Decide which requirements are supported by **observed evidence**, which fail, and which remain untested. Separate execution from expected plan. Re-running the coding agent's happy-path tests alone is insufficient when the feature has risk-bearing edge cases.

## Protocol
1. **Freeze scope:** list relevant `REQ-*`, approved contract revision, code commit or dirty working tree state, environment, and tests available. If implementation changed since last evidence, previous evidence may be stale.
2. **Traceability audit:** for every critical requirement, locate at least one plausible verification method; create independent or property-based negative cases where warranted. Be explicit about `NOT COVERED` vs `TEST FAILED`.
3. **Execute** safe relevant checks when tools and permissions allow: unit, integration, API/contract, E2E, lint, typecheck, build, dependency/security checks. Never call an unavailable test "passing".
4. **Adversarial cases:** unauthorized actor, cross-tenant isolation, invalid input, replay, races, partial failure, stale state, retry and rollback; choose cases proportionate to risks.
5. **Test validity:** ensure assertions test observable outcomes and not just mocks mirroring implementation. Flag snapshots that can be trivially updated without reviewing intent.
6. **Optional tools:** run `specsync check --strict` or `notarai check` when installed/configured and relevant. Record their particular detection scope. Structural drift checks are not functional correctness proofs.
7. **Report results:** exact command, exit status, summary (avoid leaking private logs), environment, affected requirement IDs and revision/dirty state. If a command fails, preserve the finding. If execution impossible, state `NOT RUN` and specify what remains to be done.
8. **Triage:** `FAIL` (observed break), `BLOCKED` (needed infrastructure/decision absent), `INCONCLUSIVE` (flaky or ambiguous evidence), `PASS` (observed within specified scope). Not all PASS checks imply D4 pass.
9. **Recommend** fix, additional test, risk acceptance (only by authorized person), or independent review.

## Exit gate D4
`PASS` only when *critical* acceptance tests and required checks actually pass for the target revision, or an authorized documented waiver is explicitly accepted. A waiver is a residual risk, not hidden success. Otherwise `D4 BLOCKED` or `D4 INCOMPLETE`. `NOT RUN` is never silently converted to PASS.

## Evidence artifact
Write `.sdd/changes/<id>/evidence.md` from `references/playbook.md`. Include requirement matrix, test result records, exact revision, coverage gaps, known defects, risk-based verdict. Update `specs/<module>/testing.md` as a traceability map (not contradictory canonical requirements). Read `references/common.md`.

## Safety
Don't run destructive load tests in production, leak tokens in logs, change test data in real customer systems, or click deploy as part of validation. Ask permission for integration tests with paid/side-effecting services.
