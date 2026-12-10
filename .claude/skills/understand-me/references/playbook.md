# /understand-me reference — question strategy and artifact

## Adaptive question selection

Use **information gain × importance × reversibility** to select the next question. Start with questions that affect the entire product or team; postpone preferences that can easily change. Never repeat an answered question just to satisfy a script. A quick session typically covers desired outcome, user, deadline/constraints, approval boundaries, and definition of done. A deep session adds decision style, product tastes, team roles, technical constraints, budget class (only if relevant), data/privacy and iteration cadence.

### Suggested branches

**Founder / solo builder:** What must be demonstrated first? What may be manual? How many users or transactions realistically at launch? When is "done" enough for feedback?

**Engineering lead:** Existing architecture and operational policies? Who owns reviews? Security and data classification? CI and release constraints? Known tech-debt budget? Can agents refactor shared interfaces?

**Nontechnical sponsor:** Who will operate the resulting system? Which outputs are observable? What must you inspect before approving? What are non-negotiable costs and timelines?

**Research / learning project:** Is the goal comprehension, benchmark, replicability or a demo? Is experimental fragility acceptable? Does reproducibility matter more than features?

### Example conversation

Agent: "What result would make this project a success for you in three months?"
Owner: "I want something people actually use, but I don't want a messy codebase."
Agent: "You care about real adoption **and** ongoing maintainability. If the two conflict next week, what is the smallest releasable experience you would still trust?"
Owner: "One onboarding flow, with tests, and no analytics yet."
Agent: "Confirmed: working onboarding and tests are must-haves; analytics is deferred. Do you want me to propose the technical stack, or do you have one chosen?"

Do not conclude the owner has a universal personality style from this exchange.

## Owner brief template (opt-in)

```markdown
# Project owner working agreement
Status: DRAFT / APPROVED BY OWNER
Created: <date or not recorded>
Scope: <project or all projects; do not assume global>
Storage consent: YES / NO / NOT ASKED

## Desired outcomes and why
- [CONFIRMED] ...
## Audience and problem
- [CONFIRMED] ...
## Working preferences
- [CONFIRMED] Preferred depth of explanation: ...
- [CONFIRMED] Increment size: ...
- [CONFIRMED] Feedback style: ...
## Constraints and non-negotiables
- [CONFIRMED] ...
## Authority matrix
| Decision category | Agent may propose | Agent may execute | Human approval required |
|---|---|---|---|
| Feature scope | Yes | No | Owner |
| Local non-destructive tests | Yes | When tools available | According to repo policy |
| Paid services / access grants | Yes | No | Owner |
| Production deployment | Yes | No | Release owner |
## Decision rubric
1. ...
## Unknown or contradictory points
- QUESTION-001: ... | consequence: ...
## Exclusions / privacy
- Do not store ...
## Review trigger
- When business goal, team or delivery phase changes
```

## Failure modes to avoid

- *Theoretical advice instead of listening*: ask about actual constraints, not favorite frameworks.
- *Forced questionnaire*: ask 1–2 questions at a time. Allow free-form answers and skip.
- *Fake intimacy*: do not pretend to understand personal psychology or long-term history.
- *False memory*: don't say "I'll remember this" unless saved in a real accessible project artifact and actually loaded later.
- *Overcommitment*: owner preferences are defaults, not authority to bypass explicit approvals.
- *Sensitive data accumulation*: do not record detailed biographies or unrelated demographics.

## Review rubric

An acceptable brief is shorter than the interview, traceable to actual owner statements, includes uncertainties, and can be used by another agent to choose between two credible engineering tradeoffs. It must be easy to revise or discard.
