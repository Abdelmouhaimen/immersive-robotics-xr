# Bootstrap reference — brownfield mapping, decisions, and templates

## Codebase inventory rubric

| Axis | Look for | Record |
|---|---|---|
| Product | README, routes, domain vocabulary | Current purpose and confidence |
| Runtime | languages, framework, versions, package manager | Commands and constraints |
| Architecture | modules, APIs, DB models, events | High-level map + duplication risks |
| Delivery | CI, release pipeline, environments | Who can merge/deploy |
| Quality | test suites, coverage, lint, typecheck | Baseline with actually run commands |
| Security | auth boundaries, secret handling, data classes | Required approvals and threat areas |
| Existing specs | ADRs, OpenAPI, Gherkin, spec tools | Canonical source and conflicts |

Inspect `git status` before editing. When a repo is dirty, do not reset, stash or overwrite changes without approval. Avoid reading credentials even if present. A failed test baseline should be recorded as existing, not attributed to the proposed SDD adoption.

## When to introduce what

- **Markdown-only** if fewer than a few modules or early prototype. Rely on requirements + code tests.
- **SpecSync** when exported module APIs or schema contracts drift and CI enforcement provides value. Its `*.spec.md` is tool-specific; use its own scaffolding, not a made-up format. Verify `specsync --help` on installed version.
- **NotarAI** when the team benefits from YAML-governed intent and continuous artifact drift checks. Its YAML is not interchangeable with SpecSync Markdown. Run `notarai --help` first.
- **Both** only if teams clearly separate their responsibilities and source-of-truth mapping. Never duplicate SHALL statements in two canonical systems without a tested derivation mechanism.

## Project context template

```markdown
# Project context
Status: DRAFT
Repository / baseline commit: ...
Purpose and users: ... (APPROVED / ASSUMED)
Existing behavior inventory: ... (OBSERVED)
Runtime / build/test commands: ... (OBSERVED / NOT RUN)
Environment boundaries: dev, staging, prod
Spec authority: ...
SDD level: spec-first / spec-anchored / spec-as-source
Adoption rationale: ...
Owner roles and approvals: ...
Data/security classification: ... / UNKNOWN
Conventions to preserve: ...
First pilot feature: ...
Open assumptions and risks: ...
```

## Minimal AGENTS.md example

```markdown
# Working rules
Read the relevant specs and existing code before implementing.
Canonical behavioral requirements live in `specs/<module>/requirements.md`.
For changes, create `.sdd/changes/CHG-YYYYMMDD-name/`.
Human approval is required for behavior changes, data migrations,
security-sensitive choices, paid services and deployment.
Do not invent passing checks. Report exact commands and outcomes.
Favor small vertical diffs, regression tests, and compatibility.
When requirements conflict, stop and ask rather than choosing silently.
```

## Gate failure examples

If the code cannot run locally, do not mark the project "validated"; propose the missing infrastructure as a separate task. If no owner exists for permission changes, block deployment-related tasks. If the repo already has a legitimate spec source, write integration guidance instead of competing files.
