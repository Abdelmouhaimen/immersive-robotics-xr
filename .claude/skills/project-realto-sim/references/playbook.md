# Perception, real-to-sim and virtual/real object association — review playbook

## Expected outputs

- `perception spec`
- `ObjectBinding and uncertainty schema`
- `real-to-sim validation benchmarks`
- `privacy and hardware capability checks`

## Critical failure patterns

- A photograph does not uniquely determine friction or 3D geometry.
- SAM-style segmentation does not automatically solve 6-DoF pose tracking.
- MR alignment drift can invalidate inferred force vectors.
- Avoid overpromising accurate real-to-sim from monocular imagery.

## Verification questions

1. What observable evidence demonstrates step 1 without relying on a README claim? What is the Windows/Quest proof level?
2. What observable evidence demonstrates step 2 without relying on a README claim? What is the Windows/Quest proof level?
3. What observable evidence demonstrates step 3 without relying on a README claim? What is the Windows/Quest proof level?
4. What observable evidence demonstrates step 4 without relying on a README claim? What is the Windows/Quest proof level?
5. What observable evidence demonstrates step 5 without relying on a README claim? What is the Windows/Quest proof level?

## Traceability

Use requirement IDs linked to `docs/project/CAPABILITY_INVENTORY.md`; note status, milestone, version and evidence URL/path. Do not require implementation during planning-only phase.
