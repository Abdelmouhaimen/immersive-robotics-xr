---
name: sdd-bootstrap
description: Initialize or adopt spec-driven development for a new or existing repository. Use when starting an AI software project, onboarding a codebase, establishing repo rules, deciding spec-first vs spec-anchored, or selecting optional SpecSync/NotarAI tooling. Inspect safely and produce a proportional adoption plan; never install or rewrite existing files without approval.
---

# /sdd-bootstrap — establish the delivery operating system

## Goal
Make the repository intelligible to coding agents and create the smallest useful governance structure, respecting existing conventions. This is done **once per project** or when working agreements need revision.

## Procedure
1. **Inventory without modifying.** Read repo tree, READMEs, existing specs, build scripts, test commands, CI, lockfiles, deployment config, migration framework, authorization model, data handling docs, git status, and past change conventions. Prefer targeted searches; never dump secrets or crawl private `.env` values.
2. **Classify project:** greenfield, brownfield, prototype, production, high-assurance, library, infrastructure. Record unknown operational status.
3. **Map authority:** what is already canonical? A README, OpenAPI document, database schema, ADRs, NotarAI YAML, SpecSync specs, acceptance tests? Do not manufacture a second canonical source.
4. **Choose SDD level:** `spec-first` if disposable or narrow, `spec-anchored` for maintained features, `spec-as-source` only if deterministic generation and ownership are credible. Give specific tradeoff reasons.
5. **Choose change gates by risk.** Light bug path (one note + tests); standard feature path (six gates); high-risk path (security/data expert, migration rehearsal, manual acceptance). Do not demand five docs for a typo.
6. **Draft short `AGENTS.md` instructions**: project purpose, entry points, package commands, where specs live, no secret access, approval boundaries, test/review commands, no fabricated evidence, restricted directories. Preserve preexisting agent instruction files; propose edits, do not rewrite wholesale.
7. **Propose skeleton** `.sdd/context/`, `.sdd/changes/`, `specs/` without filling them with fake content. Initialize only after the user authorizes repo modifications.
8. **Optional tooling decision:** if available and appropriate, choose SpecSync for public contract drift or NotarAI for structured intent reconciliation. If no tool selected, Markdown plus tests still qualifies.
9. **Baseline:** run harmless existing lint/typecheck/test commands only when tools and resources permit. Report observed status vs NOT RUN; avoid running migrations, external integrations, expensive integration suites or deployment without authorization.

## Deliverables
`.sdd/context/project.md` draft; `AGENTS.md` candidate; an adoption table (existing mechanism, keep/replace, rationale); command inventory; risks, initial target module(s), and first small feature recommendation. Read `references/playbook.md` for templates and tool integration. Cross-skill rules: `references/common.md`.

## Gate
D0 for repository understanding is passed only if main entry point, testing strategy, owners, spec authority and major operational risks are known or explicitly marked unknown. Existing code behavior is `OBSERVED`, **not** automatically an approved requirement.

## Never
Install arbitrary tools from a repo, replace CI settings, create hundreds of blank spec files, run deployment, or copy environment secrets to documentation. If the user wants immediate coding, propose the minimal bootstrap needed to proceed.
