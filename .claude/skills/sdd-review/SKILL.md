---
name: sdd-review
description: Conduct an independent evidence-led review of a spec-driven PR or feature. Use when reviewing before merge or release, for a second-agent critique, or to assess whether implementation matches approved requirements. Focus on demonstrable correctness, threat cases, test quality, maintainability and change scope, and provide prioritized actionable findings.
---

# /sdd-review — independent adversarial review

## Objective
Challenge whether the proposed change meets **approved intent and engineering standards**. The reviewer should not simply summarize the implementer's claims; independently inspect relevant code paths and tests when available.

## Procedure
1. Identify the exact reviewed diff/revision; compare to baseline and approved `REQ-*`/design/tasks. Record whether review is independent from implementation.
2. Audit for **unexpected scope**: unrelated refactors, accidental public API changes, secrets, generated output churn and undocumented dependencies.
3. Walk the primary flow through boundaries, data state and side effects; inspect server-side auth checks, invariants, errors, retries and concurrency.
4. Construct at least one **counterexample** for each risk-bearing invariant: different actor, different tenant, repeated request, race or partial failure. Determine whether a test actually detects it.
5. Assess tests: do they execute the relevant path, assert observed behavior, cover negative paths, avoid meaningless mocks, and run in CI? Do not infer a passing status if not executed.
6. Assess design/operability: migration compatibility, performance claims, observability, resource use, accessibility when relevant, rollback and incident recovery.
7. Rank findings by severity and evidence: `BLOCKER` (unauthorized access/data loss/major functional contradiction), `HIGH`, `MEDIUM`, `LOW`, `QUESTION`. Include specific file:line when known, reproduction or reasoning, REQ ID, user impact, and safe fix direction.
8. Distinguish **defect** from **preference** and **unverified risk**. Don't bury major findings in a compliment-filled summary.
9. Provide a merge verdict `APPROVE`, `REQUEST_CHANGES`, or `INCOMPLETE_EVIDENCE` within reviewed scope. Only an authorized human can finally approve merge/release unless repo policy explicitly delegates.

## Output
`.sdd/changes/<id>/review.md` or concise PR comment. Use `references/playbook.md`. If full repo unavailable, state which files or tests were not inspected; do not issue blanket approval.

## Special case: user requested an opinion rather than code review
Review the plan/spec with the same adversarial principles, but label it `SPEC REVIEW`, not `IMPLEMENTATION REVIEW`.

## Exit
A reviewer can clearly see which changes are necessary, what tests prove each claim, and what risks are merely unknown. See `references/common.md`.
