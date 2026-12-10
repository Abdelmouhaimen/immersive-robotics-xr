# Microduck model + policy + authoritative MuJoCo runtime — review playbook

## Expected outputs

- `robot adapter spec and version manifest`
- `policy observation/action interface`
- `physics validation suite`
- `asset provenance and license register`

## Critical failure patterns

- A visual robot mesh is not a dynamic MuJoCo model.
- A “walk” animation is not policy inference.
- A collision model chosen for locomotion optimization may omit body contacts needed for pushes.
- Respect robot-specific physical scale; Microduck is small.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
