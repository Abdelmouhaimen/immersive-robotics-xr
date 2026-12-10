# /interrogate — adversarial discovery reference

## Scoring unknowns

A simple qualitative rubric: `Impact` (1 cosmetic, 2 local, 3 broad, 4 security/money/data integrity); `Uncertainty` (1 already observed, 2 plausible, 3 unknown); `Irreversibility` (1 cheap rollback, 2 migration, 3 destructive/contract change). Prioritize questions by impact first, then uncertainty/irreversibility. This is a conversation aid, not an algorithm that replaces judgment.

## Question bank (do not send as a single questionnaire)

### Why and value
- What user action should become possible after this feature?
- What would users do if we never build it?
- What failure would cause you to abandon the idea?
- What metric can we observe in a small first release without adding surveillance?

### Users, roles, access
- Which roles may initiate, see, edit, revoke and administer this action?
- Who must be explicitly denied, including suspended or invited-but-not-accepted users?
- Can access be delegated? Does revoking access affect existing records?
- What happens if an account is deleted mid-workflow?

### Data and domain invariants
- What must always remain true, even across crashes and retries?
- What is the source of truth if two systems disagree?
- Do operations need exactly-once effects, or idempotency keys and safe retries?
- Are there retention, export or erasure obligations?

### Edge/failure cases
- What happens when two people do the same action concurrently?
- What happens if a request is replayed or arrives out of order?
- What user-facing message appears when an external service fails?
- What if the operation succeeds but the confirmation doesn't reach the user?

### Delivery and operation
- Can the feature be hidden behind a flag? Who will turn it on?
- Which legacy clients, versions or APIs must continue working?
- What telemetry will demonstrate safety and success?
- What recovery path exists after rollback or partial migration?

### AI features
- What input should the model never see? What output must be validated?
- What is the fallback when the model is wrong, unavailable or slow?
- Can a user challenge or undo an AI action? Are decisions explainable/auditable?
- How will adversarial prompts, leaked instructions and data contamination be tested?

## Example: workspace invitation feature

Round 1: "Who is allowed to invite members, and what happens after the recipient clicks the link?" The owner says admins only, recipient joins immediately.
Round 2 (counterexample): "Can an invited email be reused to join another workspace? What if the invite is already accepted or expired?"
Round 3 (risk): "What data can a not-yet-accepted recipient see? Is there a cap on invitations to avoid abuse?"

Possible discovery table:

| ID | Statement | Class | Owner / action |
|---|---|---|---|
| DEC-001 | Only workspace admins can create invitations | CONFIRMED | Owner |
| Q-001 | Expiration period | OPEN | Owner decides before production |
| ASS-001 | Sending email is asynchronous | ASSUMED | Validate with engineering |
| Q-002 | Invitation resend behavior | DEFERRED | Later feature |

## Artifact skeleton

```markdown
# Discovery — CHG-<id>
Status: DRAFT / READY_FOR_SPEC / BLOCKED
Goal: ...
User / triggering event: ...
Observed current system: ... or UNKNOWN
Approved desired outcome: ... or NOT APPROVED
Success signals: ...

## Scope boundaries
In: ...
Out: ...
## Decisions
| ID | Statement | CONFIRMED/OPEN/ASSUMED/DEFERRED/CONTRADICTION | Owner | Evidence |
## Acceptance examples
Given ..., when ..., then ...
Given unauthorized actor ..., when ..., then deny without side effects
## Risks and unresolved questions
- Q-001 ... (impact, blocking Y/N)
## Handoff
D0 readiness and reason: ...
```

## Anti-patterns

- Surface-level "great idea" acceptance with no edge questions.
- Unbounded rapid-fire list of 40 questions.
- Agent-generated assumptions disguised as the owner's decisions.
- Technical implementation choices before the domain behavior is known.
- Security-critical defaults chosen solely to maintain interview momentum.
- Repeating prior answers because a template says the question is mandatory.
- Using a final readiness score as false proof of actual market fit.
