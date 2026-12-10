# Quest tracking and embodied manipulation — review playbook

## Expected outputs

- `Quest interaction requirements + state machine`
- `coordinate and timing contracts`
- `contact-mapping experiment`
- `device acceptance plan`

## Critical failure patterns

- Pose tracking does not measure contact force.
- Rigid-body contacts must update the host MuJoCo state, not a disconnected VR-only physics engine.
- Quest 3 does not guarantee facial-expression sensing; use head pose unless verified otherwise.
- Moving physically while immersed requires safety guidance.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
