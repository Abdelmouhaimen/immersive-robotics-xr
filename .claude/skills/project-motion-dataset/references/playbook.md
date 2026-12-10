# Embodied motion capture and research dataset quality — review playbook

## Expected outputs

- `MotionCaptureSession schema`
- `privacy/consent data flow`
- `quality validation matrix`
- `export/retargeting research backlog`

## Critical failure patterns

- Headset orientation is not a facial-expression sensor.
- Human hand joints alone do not define robot motor torques.
- No covert passthrough recording or accidental cloud upload.
- Preserve missing data rather than silently interpolating it.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
