---
name: sdd-reconcile
description: Investigate drift among approved specifications, code, tests and documentation after changes. Use when specs may be stale, behavior changed unexpectedly, contracts mismatch exports, PRs touch undocumented code, or before closing a change. Classify drift and propose fixes without automatically changing canonical intent to match code.
---

# /sdd-reconcile — intent ↔ implementation integrity

## Purpose
Detect and **classify discrepancies** between approved intended behavior, actual code, executable test outcomes, interfaces, and descriptive documentation. Reconciliation is not a policy of always editing specs to fit whatever code exists.

## Procedure
1. Establish canonical behavioral authority (`specs/<module>/requirements.md`, NotarAI YAML, or declared alternative) and current revision. If two canonical sources conflict, stop and propose governance resolution.
2. Gather changed file list, diff, relevant approved `REQ-*`, tests, API export/schema snapshots and owner-approved change deltas. Inspect files only within appropriate permissions.
3. Separate **deterministic checks** (missing exports, orphaned mappings, changed files) from **semantic checks** (does the implementation actually obey the rule?).
4. If installed/configured, call `specsync check --strict` for supported module contracts and `specsync coverage` as appropriate, or `notarai check` / `notarai lint` for structured spec drift. Use version-specific `--help`; do not promise capabilities or fabricate tool output.
5. Manually/agent-review representative behavior paths. Check negative and edge cases; do not substitute a semantic LLM impression for test evidence.
6. Classify each issue:
   - `CODE_DEFECT`: approved spec stands; implementation violates it.
   - `SPEC_STALE`: owner **approved** a behavior change but canonical doc was not updated.
   - `TEST_STALE`: test asserts superseded behavior or misses active rule.
   - `DOC_STALE`: descriptive explanation lags actual approved state.
   - `UNAPPROVED_DRIFT`: code behavior changed without authorization.
   - `AMBIGUOUS`: original intent or observed behavior insufficient to decide.
   - `FALSE_POSITIVE`: tool heuristic mismatches legitimate implementation.
7. Propose minimum remediation and owner for each finding. For new behavior, obtain approval through `/sdd-change` before changing canonical requirements. Never use a passing codebase as evidence that a stale spec should be rewritten without review.
8. Re-run applicable checks after resolution; preserve original finding and resolution in audit trail. Note revision and execution results.

## Deliverable
`.sdd/changes/<id>/drift.md` containing finding IDs, source/diff citations (paths, line numbers), observed vs approved states, category, severity, proposed fix, responsible approver, status and verification evidence. Use `references/playbook.md`.

## Exit
`NO_KNOWN_DRIFT` only within the examined scope and after observable checks; never claim globally that the entire system is aligned. Unapproved drift affecting data, access or money blocks D4/D5. See `references/common.md`.
