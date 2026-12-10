# Natural language -> typed physics scenario contract — review playbook

## Expected outputs

- `ScenarioSpec schema`
- `DSL/operator reference`
- `example scenario fixtures`
- `schema and adversarial validation test plan`

## Critical failure patterns

- No arbitrary LLM-generated scripts in the trusted simulator.
- No fabricated Newtons, friction values or environment guarantees.
- Do not mistake a natural-language description for an executable test case until validated.
- Different scenario versions must be traceable.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
