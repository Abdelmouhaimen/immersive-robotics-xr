# Repeatable evaluation and replay — review playbook

## Expected outputs

- `evaluation metric dictionary`
- `EvaluationRun/Report schemas`
- `test-bench plan and demo evidence template`
- `repeatability/holdout protocol`

## Critical failure patterns

- Do not assert significance from one dramatic fall.
- Do not claim simulated success proves safety on physical hardware.
- Do not let an AI agent tune test scenarios after viewing holdout outcomes.
- Do not hide failed or invalid tracking trials.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
