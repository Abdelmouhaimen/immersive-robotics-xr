# Real PPO pipeline and rigorous policy improvement — review playbook

## Expected outputs

- `future TrainingJob schema`
- `native Windows training feasibility plan`
- `policy registry and promotion gate`
- `evaluation/comparison protocol`

## Critical failure patterns

- No fake speed-up that silently switches pretrained checkpoints.
- RTX 4070 does not imply a 24 GB model fits, or mjlab Warp works on Windows.
- No training-test leakage; report seeds and repetitions.
- Record provenance of downloaded pretrained policies and use appropriate licenses.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
