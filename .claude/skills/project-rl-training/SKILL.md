---
name: project-rl-training
description: Plan and later implement genuine Microduck reinforcement learning/fine-tuning, policy lineage and regression-gated promotion, with native Windows feasibility first.
---

# /project-rl-training — Real PPO pipeline and rigorous policy improvement

## Mission and bounds

Own future training requirements and integration contracts while ensuring early VR testing is not blocked by unverified local PPO tooling.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Document existing Microduck training environments, PPO framework, checkpoint export, ONNX observation normalizers, and published Windows/CUDA compatibility caveats.
2. Define TrainingJob, reward config, perturbation corpus, seeds, learning curves, checkpoints, normalization and artifact lineage even before running training.
3. Design a Windows-native local training feasibility experiment separately from policy evaluation. Capture VRAM and CPU/GPU contention budgets.
4. When viable, start from a known baseline, train on a bounded subset of previously seen failures, and reserve holdouts protected from training/tuning.
5. Compare baseline and candidate on matched scenario distributions, nominal walking, target failures, and locked regression tests, retaining all failed trials.
6. Only promote a candidate policy when gates are met and a responsible human authorizes the change; otherwise retain baseline and report failure.
7. Ensure "Train it" UI is unavailable or clearly “planned” until a real training backend is integrated; demo replay and checkpoint switching must be labelled truthfully.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
