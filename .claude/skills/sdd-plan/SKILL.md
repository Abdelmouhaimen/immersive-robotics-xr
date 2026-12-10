---
name: sdd-plan
description: Decompose an approved software design and requirements into small vertical tasks with dependencies, tests, acceptance evidence and rollback. Use when planning implementation, slicing a feature, scheduling agent tasks, or deciding what to delegate. Prevent orphan tasks and giant unreviewable agent diffs.
---

# /sdd-plan — decompose into verifiable vertical slices

## Goal
Create an execution plan where **every slice produces a demonstrable increment** and has a clear test and rollback boundary. Avoid artificial long phase plans that disappear as soon as coding begins.

## Procedure
1. Confirm D1 approval and D2 design approval when required. If pending, draft conditional tasks but mark them `BLOCKED`.
2. Read relevant repo structure; identify reusable code and natural seams. Determine test harness, local run commands and possible migration requirements.
3. Construct a **requirement → slice → test** mapping. Split by user-observable behavior rather than exclusively frontend/backend/database layers.
4. For each slice specify: task ID; scope; REQ IDs; expected behavior; touched interfaces; dependencies; files likely touched (not invented certainty); test additions; risk; allowed agent autonomy; objective acceptance; commit/PR boundary.
5. Order tasks by **risk retirement and dependencies**: prove tricky auth/data contract early, not only easiest UI. Include exploratory spike with an explicit expiration if feasibility unknown.
6. Define **parallelism rules**: independent modules or tests may be delegated in parallel only if interfaces are approved and there is a merge owner. Avoid two agents editing the same critical contract.
7. Create **stop and rollback plan** for each irreversible slice, with feature flags or expand/contract migrations where needed.
8. Reserve separate work for audit, accessibility, observability and release if warranted; do not collapse them into unexplained "QA later".
9. Cap size: a slice should normally fit into one comprehensible review; if multiple unrelated behaviors change, split it. Do not promise estimates based only on model output.
10. Present plan and confirm sequencing and ownership before implementation.

## Output
`.sdd/changes/<id>/plan.md` with ordered tasks and dependency table; explicit blockers and acceptance commands. Link `REQ` IDs; use `references/playbook.md` templates. For a tiny fix, one task card is enough.

## Handoff to implementation
For the next chosen task, provide only relevant requirements, design excerpts, interfaces, limits, failing test or expected test, commands, and acceptance conditions. Avoid dumping every project document into the coding agent's prompt. `/sdd-implement` must confirm active slice and not opportunistically implement future slices.

## Gate
No `READY` task may depend on a missing risk-bearing decision or an unapproved contract. A test-only spike can proceed if clearly designated, reversible, and nonproduction.
