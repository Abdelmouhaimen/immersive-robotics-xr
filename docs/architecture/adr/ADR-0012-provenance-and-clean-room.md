# ADR-0012 — Provenance: ideas from the inspiration projects, no code; third-party assets fetched under their own licences

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval. Licence readings below are not legal advice.
- **Date:** 2026-11-11
- **Covers:** DEC-012, DATA-12, the independence policy in `docs/references/INSPIRATION_AND_PROVENANCE.md`.

## Licence facts gathered 2026-11-11

| Source | Finding | How it was read |
|---|---|---|
| Nemesis (`divagr18/nemesis`) | **No licence file**; none declared in its package metadata or README. Without a licence, default copyright applies: no permission to copy, modify or redistribute. | Page summariser; `LICENSE` returned not-found |
| ControlAnything (`Apolotary/controlanything`) | **MIT**, with a third-party notices file covering non-MIT parts (segmentation model terms, fonts, some firmware libraries, data). | Page summariser |
| Microduck RL (`pollen-robotics/microduck_rl`) code and MJCF XML | **Apache-2.0** | Files read directly |
| Microduck **STL meshes** | **CC BY-NC-SA 4.0** — attribution, **non-commercial**, share-alike; adaptations (including converted or simplified meshes) stay under the same licence | `LICENSE-MODELS.md` read directly |
| Microduck policies (Hugging Face `pollen-robotics/microduck-policies`) | Tagged apache-2.0; the model card is empty | Page summariser; files not downloaded |
| `mjlab` | Apache-2.0 (some forked parts BSD-3) | Files read directly |
| Actuator model library used by upstream inference (`Rhoban/bam`) | **Not checked** | — |
| MuJoCo, ONNX Runtime, Three.js | Permissive (Apache-2.0 / MIT) by common knowledge; to be confirmed and recorded in the dependency ledger at M-01 | Not re-read this session |

## Decision

1. **Clean-room rule for both inspiration projects.** No source code, prompts, schemas, assets, text or interface designs are copied from Nemesis or ControlAnything. For Nemesis this is a legal necessity (no licence). For ControlAnything it is a product choice (independence), even though MIT would permit reuse with attribution.
   - Allowed: learning what is feasible, which categories of perturbation and metric are useful, which platform features work.
   - Contributors and agents working on this repository do not paste from those repositories. If a specific technique is adopted because it was seen there, it is noted in the provenance register with a link.
2. **Independent naming.** Mode names, labels and phrases used by those projects are not reused. The list of names to avoid is kept in `docs/product/DIFFERENTIATION.md`.
3. **Third-party assets are fetched at a pinned revision, not committed** (ADR-0010), and each asset class carries its licence in the robot manifest (`asset_licenses`).
4. **The Microduck mesh licence is treated as a first-class constraint:**
   - Research, hackathon and non-commercial demonstration use: permitted with attribution to Pollen Robotics and a link to the source; the attribution is shown in the application's About panel and in any published material.
   - **Commercial use is not permitted by that licence.** Before any commercial offering, one of the following is required: written permission from the rights holder; or replacing the meshes with independently authored visual and collision geometry built on the Apache-2.0 MJCF structure (with the consequence that foot-contact behaviour must be re-validated, because the upstream foot collision shapes are meshes); or a different first robot for the commercial product.
   - This is recorded as `RISK-002` and as an owner decision to make before the startup phase. It does not block the hackathon path.
5. **A provenance register** (`docs/references/PROVENANCE_REGISTER.md`, created at M-01) lists every third-party file or library actually used: source URL, revision, licence, obligations, and where it is used. Evidence of the licence is the licence file at that revision, read directly.
6. **No affiliation is implied.** Public material states that the project is independent of the inspiration projects, Meta, Pollen Robotics and Hugging Face.

## Open items to close in M-01

- Read the policy repository's licence statement and file list directly, and record the revision.
- Read the actuator-model library's licence.
- Confirm which upstream model variant each policy was trained on.
- Decide, with the owner, whether attribution text and the non-commercial notice are acceptable for the hackathon submission rules.

## Alternatives considered

| Option | Why not |
|---|---|
| Fork ControlAnything's WebXR client as a starting point | Faster start, but the product would inherit its structure and look, against DEC-012's independence aim; its server side is macOS-specific. |
| Commit the Microduck assets for a one-command setup | Redistributes non-commercial share-alike material inside the repository and complicates any later licence change. |
| Pick a different, permissively licensed robot now | The owner chose Microduck (DEC-009). The risk is recorded instead; the robot adapter contract (M-21) keeps a second robot possible. |
