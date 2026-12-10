# Native Windows compatibility and dependency triage — review playbook

## Expected outputs

- `WINDOWS_COMPATIBILITY_MATRIX.md`
- `ADR for chosen stack`
- `native PowerShell bootstrap proposal`
- `minimum reproducible smoke-test plan`
- `blocker/fallback ledger`

## Critical failure patterns

- Do not assume `pip install mujoco` proves Microduck end-to-end or CUDA training works.
- Do not prescribe WSL2 as a “simple fix”; it violates owner constraints.
- Do not use cloud jobs as a silent fallback.
- Do not call unseen hardware/runtime outcomes VERIFIED.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
