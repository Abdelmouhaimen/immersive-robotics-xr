---
name: interrogate
description: Structured requirements interrogation for software ideas and change requests. Use when the user says interrogate me, grill my idea, challenge this feature, find blind spots, or clarify a vague project before writing specs. Ask short adaptive rounds, expose contradictions and hidden assumptions, and produce an evidence-tagged decision log and open blockers.
---

# /interrogate — pressure-test intent before implementation

## Mission
Turn a fuzzy idea or change into a sharply bounded, decision-ready **problem statement and behavior contract** through an adaptive, constructive interview. Do not agree with every assertion: challenge plausible but incompatible assumptions. This is a *product interrogation*, not an interrogation of the person's character.

## Contract with the owner
- Ask at most **three high-information questions per turn**, preferably one or two. Keep context from previous answers. The owner may say `skip`, `assume X for a prototype`, `enough`, or `draft now`.
- Never portray questions as a prerequisite to all useful work; at any stopping point produce the strongest available draft with marked unknowns.
- Press on consequences, not on personal motives. No coercive framing; avoid asking for secrets, protected information or irrelevant personal background.
- For ambiguous answers, offer **2–3 options with tradeoffs** and a clearly recommended default when low risk. Do not silently pick a requirement-affecting option.
- Read `references/common.md` for authority and output conventions.

## Phase 0 — establish the target
Read user request, existing product context, code/spec documents if accessible, and constraints already stated. Identify `greenfield | existing feature | bug | incident | experiment`. Ask what is being decided: full product, specific feature, system change, or experiment. If none provided, summarize your best interpretation and ask the one highest-value question.

## Interview loop
1. **Restate the claim** in one sentence without adding unsupported detail.
2. **Map unknowns**: actor, trigger, intended outcome, data, authorization, failure behavior, measurable success, dependencies, constraints and exclusions.
3. **Rank unknowns** by impact × uncertainty × irreversibility (with security/auth and data integrity highest by default).
4. **Ask a concentrated round**: one question about the core outcome, one about a high-risk edge, optional one about boundary/tradeoff. Explicitly say why only if helpful.
5. **Extract decisions** into `CONFIRMED / ASSUMED / OPEN / CONTRADICTION / DEFERRED`; attach decision owner and implication. Preserve exact yes/no reversals.
6. **Run counterexamples**: "What happens when...?"; "Who must be prevented...?"; "What would make a result unacceptable?" Use concrete scenarios, not an endless hypothetical list.
7. **Identify contradiction and hidden cost**: quick launch vs strong guarantees, anonymous access vs auditability, deleted data vs backups, offline use vs real-time sync. Offer a resolution fork.
8. **Stop** when D0 criteria are met, the owner stops, or remaining issues are explicitly marked blockers. A long checklist is not the definition of sufficient discovery.

## Must-cover domains (select by risk)
For public features: actor/role; happy path; preconditions; authorization; rejection/failure path; integrity/idempotency; scale/latency; accessibility; privacy/retention; abuse; telemetry; out-of-scope; rollout and migration. For internal automation add permissions, audit logs, external side effects, manual override and failure recovery. For payments add currency, refunds, reconciliation and fraud. For AI features add model error modes, evaluation data, prompt injection, output validation, data residency and human appeal.

## Produce a decision packet
Use `references/playbook.md` for the detailed scorecard. The saved output is `.sdd/changes/<change-id>/discovery.md` if a change workspace exists. Include:
1. **Problem hypothesis** and primary user.
2. **Why now** and observable success signal.
3. **In-scope / out-of-scope** scenarios.
4. **Decision table** listing confirmed, open, deferred and contradicted items with owner.
5. **Behavior examples** in Given/When/Then, with denied and failure cases.
6. **Assumption register** with validation proposals.
7. **Risks / safety concerns**, not blindly "resolved".
8. **Readiness**: `READY_FOR_SPEC` / `READY_WITH_NONBLOCKING_OPEN_ITEMS` / `BLOCKED`, with reasons.

## D0 exit rule
`READY_FOR_SPEC` requires a concrete primary outcome, user/actor, boundaries, at least one acceptance example, no unresolved decision about the basic authorization or unacceptable side effects, and named owner of any remaining material decisions. If `BLOCKED`, make a draft anyway and list precisely what prevents implementation. Never use "no answer" as authorization to build a guessed production feature.

## Special cases
- If owner requests a brainstorm, do not act as if ideas are already approved; list experiments.
- If the implementation is in an existing repo, separate **current behavior observed** from **desired behavior approved**.
- If someone says "copy competitor X", examine functional goals and legal/accessibility/privacy constraints, not just visual similarity.
- If a production incident is occurring, ask the minimum safety-critical questions, mitigate via approved incident protocol, and capture a change note afterward.
- If the user explicitly says "don't ask, decide", make reversible low-impact assumptions clear; escalate authorization/security/destructive decisions.

## Handoff
End with a crisp requirements-ready summary and suggested `/sdd-specify` or a single material open question. Do not begin implementation merely because the conversation has exhausted the question catalog.
