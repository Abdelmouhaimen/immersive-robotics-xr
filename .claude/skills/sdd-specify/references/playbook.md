# Specification quality and schema

## Normative language

Use `SHALL` for approved obligations, `SHALL NOT` for prohibitions, `MAY` for explicitly optional capability, and non-normative explanations elsewhere. In a draft, prefix proposed SHALL with `PROPOSED—NOT APPROVED`; otherwise agents may treat speculative text as authority.

### Example

```markdown
# Invitations — behavior contract
Status: PROPOSED / APPROVED
Canonical location: specs/invitations/requirements.md
Owner: Product owner
Change: CHG-20261110-invitations

## Scope
Allow a workspace admin to invite an email address to their workspace.
Not in scope: bulk invitations or cross-workspace transfer.

### REQ-INV-001 — Admin creates invitation
Status: APPROVED
The system SHALL allow an authenticated workspace administrator to create
one pending invitation for an email address belonging to the selected workspace.
Preconditions: admin is an active member; workspace exists.
Postconditions: invitation is scoped to that workspace; an email delivery job is queued.

**AC-INV-001A (success)**
Given an active workspace admin and a valid email
When the admin submits an invitation
Then one pending invitation is stored for that workspace
And the delivery job is queued

**AC-INV-001B (denied)**
Given a member without invitation permission
When they submit the same request
Then authorization fails and no invitation or email job is created

### REQ-INV-002 — Expiration
Status: NEEDS-DECISION
The invitation TTL is unspecified and must be approved before production rollout.

## Invariants
- An invitation never grants workspace access before successful acceptance.
- Cross-workspace tokens cannot be reused.

## Nonfunctional constraints
- Email provider outages must not create duplicate invitations on safe retry.
- Latency SLO: NEEDS-DECISION (do not invent a number).

## Traceability
| Requirement | Acceptance cases | Planned evidence |
|---|---|---|
| REQ-INV-001 | AC-INV-001A/B | API integration + auth negative test |

## Out of scope
- Bulk invites, group sync, SSO provisioning
```

## Anti-vagueness test

| Weak | Better |
|---|---|
| "Fast enough" | "p95 response time below approved threshold under defined load" |
| "Users can manage things" | "Workspace admins may revoke a pending invitation" |
| "Should handle errors" | "On provider timeout, preserve pending state and support retry without duplicate emails" |
| "Secure login" | Define exact permission checks and required threat review |

## Coverage dimensions

Risk-based rather than exhaustive. Cover at least: authorized and unauthorized actors; valid/invalid input; boundary values; state transitions; duplicate/replayed requests; concurrent action; downstream failure; sensitive data exposure; accessibility if UI; backward compatibility; observability and recovery.

## Contradiction resolution

If the owner says "anyone can invite" but an existing approved policy says "admins only", do **not** quietly edit policy to match the newest statement. Create `Q-...` with options: change permission policy (security review), narrow product requirement, or keep existing rule. Ask an authorized decision maker to approve.

## Definition of done

Requirement IDs persist across revisions, acceptance criteria could fail against a wrong implementation, out-of-scope is explicit, risk-bearing unknowns are flagged, and a human has approved the authoritative version.
