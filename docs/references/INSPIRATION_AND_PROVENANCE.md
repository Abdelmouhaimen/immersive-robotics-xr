# Inspiration sources, research links, and provenance rules

The user supplied two Meta AI hackathon projects, videos and their transcripts. Treat as **references for capabilities and engineering patterns**, not as permission to copy branding, assets, prose, UI or code. Source descriptions below are paraphrased; consult actual repositories, license notices and current implementation before technical decisions.

## Nemesis — natural language -> physics scenario -> robot evaluation and training

- Source code: https://github.com/divagr18/nemesis
- Hosted demonstration: https://nemesis.divagr.com/
- Gallery listing (unusually titled "Aurora" while its description refers to Nemesis): https://cerebralvalley.ai/e/meta-ai-developer-hackathon/hackathon/gallery/2723
- User-provided video: https://www.youtube.com/watch?v=JirwnL-4Ed8 (verify pairing to source, if required)
- The owner supplied a detailed transcript in conversation. It describes voice/text attacks, physically meaningful MuJoCo perturbations, PPO retraining, gated checks, SAM-assisted image-to-sim, competitive/adversarial scenario modes, autopilot, readiness reports and a browser physics playground.

### Specific ideas to examine, not blindly copy

1. Natural-language/voice scenario authoring into **validated structured physics** (timed shoves, direction, surfaces, slopes, payloads, sensor error).
2. Browser/live playground and robot stress testing.
3. "Break it" scenario tests; quantitative fall/recovery measurement.
4. Real-to-sim via image segmentation and estimated terrain materials.
5. Original vs candidate policy comparison across seeds.
6. PPO fine-tuning based on found failures, once the stack is viable.
7. Regression gates protecting normal behavior and robustness on held-out cases.
8. Automated/adversarial scenario discovery, "you vs AI" style comparison.
9. Deployment environment evaluation, hazard generation and readiness report.
10. Multi-robot support beyond Microduck, policy lineage and explainable findings.

**Limit:** Nemesis upstream documents Linux/WSL2 requirements for its full local stack and cites a 24 GB GPU for the large local model path; these are not assumed compatible with the user's native Windows / RTX 4070 setup. Its original training claims are not measurements for this project. Model/provider versions may change. See upstream README.

## ControlAnything — real-world object selection -> generated spatial controls/connectors

- Source code: https://github.com/Apolotary/controlanything
- Hackathon project: https://cerebralvalley.ai/e/meta-ai-developer-hackathon/hackathon/gallery/3441
- User-provided video: https://www.youtube.com/watch?v=hIwSHZT-eoQ (verify pairing to source, if required)
- The owner provided the transcript: a Quest 3 wearer uses segmentation/hand tracking to tag real objects, asks an agent to connect them, and receives generated AR controls or gesture-to-action programs. It also demonstrates physical controls for virtual things and head/hand/video export for physical AI.

### Specific ideas to examine, not blindly copy

1. Scene/object selection using passthrough segmentation plus pinch confirmation.
2. Hand/controller gestures as an expressive input; spatial tool surfaces and controls.
3. Natural language to generated action bindings, grounded in supported capabilities and permissions.
4. Demonstrated device connections (e.g. computer application, MIDI, Bluetooth gimbal) as inspiration for **future optional** connector architecture.
5. Physical props controlling virtual objects and generated avatars.
6. Head pose, hand-joint pose and video timeline recording; quality/gap metadata, dataset export.
7. A transparent distinction between **LIVE AI-generated**, **FIXTURE/replay** and **TEMPLATE** execution.
8. Connector validation, permission boundaries, emergency stop and test receipts.
9. Webcam/phone observation fallbacks where useful but not required for core Quest experience.

**Limit:** ControlAnything's documented full hardware path uses a Mac companion, which conflicts with the Windows-native requirement. Do not adopt its macOS-specific dependencies without an alternative. Its recorded actions do not automatically validate all physical outcomes. External device control is potentially safety-sensitive.

## Official first-robot references

- Robot/runtime: https://github.com/pollen-robotics/microduck
- RL/simulation/model assets: https://github.com/pollen-robotics/microduck_rl
- Official MuJoCo Python docs: https://mujoco.readthedocs.io/en/latest/python.html
- Microduck RL repository (as inspected 2026-11-11) describes mjlab / MuJoCo Warp, PPO, ONNX export and CPU MuJoCo inference via `scripts/infer_policy.py`. It shows `uv run` examples and CUDA training. Native Windows success for **every dependency** is not confirmed; test in a compatibility spike.

## Spec-driven development foundations

- Martin Fowler / Birgitta Böckeler, approaches and tradeoffs: https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
- NotarAI intent reconciliation: https://github.com/davidroeca/notarai
- SpecSync module contracts: https://github.com/0xLeif/spec-sync
- SDD practitioner paper: https://arxiv.org/html/2602.00180
- Portable Agent Skills: https://agentskills.io/specification

Spec-first → spec-anchored → spec-as-source are different authority models. Prefer **spec-anchored** for this research system: people approve behavior, specifications persist, AI implements small changes, tests and measurement validate. Use one authoritative representation per spec area.

## Independence / IP / provenance policy

- Independently design **branding, UI, interaction sequences, repository layout, data schemas, product story and implementation**.
- Publicly credit ideas appropriately, but don't advertise affiliation or imply endorsement.
- Study algorithms, documented interfaces, and design principles. Reusing code is only allowed after checking the exact component's license, transitive assets and obligations; retain notices where required. Record copied/modified files in a provenance register.
- Do not promise every feature of either project is already implemented. Retain them in the roadmap; adapt to the original product's science/embodiment value.
- Any future public comparison must be grounded in tests, not invent competitor limitations or achievements.

## What to cite in future docs

Every externally sourced technical claim should link to repository/docs and note whether the fact is checked or a hypothesis. Evidence of implementation requires running code/tests on the owner's actual Windows machine and Quest 3, not just reading a README.


Verbatim transcripts of the demo videos are kept locally in `USER_PROVIDED_DEMO_TRANSCRIPTS.md` and are not published: they are other people's words.
