# Reconciliation reference — comparison method

## Directionality matrix

| What disagrees | First investigation | Possible resolution |
|---|---|---|
| Approved spec vs code | Code changed? Was change authorized? | Fix code or seek new approval |
| Spec vs test | Is test obsolete or spec incomplete? | Fix test if behavior approved; otherwise decision |
| Code vs API/schema | Is public contract genuinely broken? | Restore compatibility or approved version change |
| Doc vs behavior | Is doc normative or descriptive? | Update descriptive docs; preserve normative owner intent |
| Two specs | Which is canonical? | Resolve ownership first |
| Tool finding vs source | Heuristic false positive? | Confirm manually, adjust mapping not business intent |

## Optional integration caution

- SpecSync's contract checks can detect documented public export/schema mismatches within supported languages; do not claim it exhaustively verifies runtime semantics.
- NotarAI's deterministic `check` reports structural drift, while LLM reconciliation is more interpretive. Neither should autoapprove a spec revision.
- If a project uses both, indicate which is canonical for behavior versus interfaces and prohibit circular "sync" without owner decisions.

## Finding template

```markdown
# Drift analysis — CHG-<id>
Scope/revision: ...
Canonical requirement authority: ...
Tools/checks actually run: ...

### DRIFT-001
Type: CODE_DEFECT / SPEC_STALE / TEST_STALE / DOC_STALE /
      UNAPPROVED_DRIFT / AMBIGUOUS / FALSE_POSITIVE
Requirement: REQ-...
Approved intent: ... (source path or ID)
Observed implementation: ... (path:line, test output)
Impact: ...
Evidence confidence: HIGH / MEDIUM / LOW
Proposed action: ...
Decision owner: ...
Status: OPEN / APPROVED / FIXED / VERIFIED

## Aggregate verdict
Within scope: NO_KNOWN_DRIFT / DRIFT_PRESENT / INCONCLUSIVE
Unresolved blockers: ...
```

## Examples

1. Unauthorized users can invite members while approved policy says admins only → `CODE_DEFECT` and release block.
2. A product owner explicitly approved 14-day expiration but requirements still say 7 days → `SPEC_STALE`; update under existing approval record.
3. New public export with no module contract entry → structural contract drift. Confirm it's truly public and used before editing a contract.
4. No spec says what happens on replay but new code appears idempotent → `AMBIGUOUS`, not spec compliance.
5. AI assessment reports contradictory logic but tests and source inspection show valid two-path handling → `FALSE_POSITIVE` with documented rationale.
