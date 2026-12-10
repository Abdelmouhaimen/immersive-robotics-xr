---
name: sdd-implement
description: Implement one approved spec-driven development slice in an existing repository. Use when asked to code an approved task, implement a requirements ID, fix a scoped defect or continue an execution plan. Read code before editing, preserve interfaces, add behavioral tests, run available checks, and report exact evidence without claiming unrun results.
---

# /sdd-implement — constrained coding against approved intent

## Mission
Implement the **current, authorized vertical slice** and provide concrete evidence. Do not invent product behavior. The output is working code + regression tests where tools permit, not a self-congratulatory explanation.

## Before editing
1. Read `AGENTS.md`, `.sdd/context/project.md`, active change proposal, specific `REQ-*` criteria, approved design, task plan and existing code/tests. Do not blindly load unrelated documents.
2. Inspect `git status` / diff (if available). Protect pre-existing changes; never reset or overwrite work the agent doesn't own.
3. Confirm slice identity, boundaries, reusable interfaces, testing commands and relevant deployment constraints. If requirement authority or a critical permission rule conflicts, stop and ask.
4. State a compact coding intent: files likely affected, behavior to add, negative cases, constraints and proof planned. This can be 3–5 sentences.

## Implementation loop
1. Locate the narrowest existing extension point. Prefer reuse over new abstraction; explain nontrivial dependency additions.
2. Write or update focused tests capturing approved behavior, including authorization denial and failure/boundary paths. For bug fixes, reproduce behavior before patching if possible.
3. Implement only enough to make the slice pass. Keep system conventions, formatting, schema practices and public compatibility.
4. Validate every edit against invariants and backwards compatibility. For asynchronous effects: reason about retries, idempotency and partial failure.
5. Run the minimal relevant tests after each meaningful change; then build/typecheck/lint and broader integration checks as appropriate and available. Capture exactly what ran.
6. Inspect diff for opportunistic changes, accidental secrets, debug code, duplicated logic, broken imports, mismatched generated artifacts and unexpected lockfile drift.
7. If implementation reveals a requirement ambiguity, **do not rewrite the spec to fit the code**; open a decision and pause that affected behavior. Other authorized slices can continue.
8. Update task status, traceability and module context as needed. Proposed changes to canonical requirements need owner approval; descriptive documentation can match actually observed code.

## Proof requirements
Link implemented `REQ-*` IDs to actual tests. Record commands, outcomes and revision or working tree state; use `NOT RUN` for missing test capability. A green unit suite does not prove E2E, accessibility, security or operational readiness. If no filesystem/tools available, produce a patch plan or code sample honestly marked `NOT APPLIED`.

## Extra cautions
- Never run destructive migrations, delete user data, rotate secrets, deploy, call paid/external APIs or alter infrastructure without explicit authorization.
- Use mock/fake data for demos and tests. Don't fetch production personal data for convenience.
- Test generated code as thoroughly as hand-written code. Do not assume a framework handles every security concern.
- If your agent cannot inspect a repo, do not fabricate file paths as already present.

## Completion handoff
Provide changed files; requirement mapping; decisions encountered; tests passed/failed/not run; residual risks; diff summary; next action `/sdd-verify`. For an unverified implementation say `IMPLEMENTED, NOT VERIFIED`, not `DONE`.

Read `references/playbook.md` for slice execution examples and `references/common.md` for gates.
