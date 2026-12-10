---
name: project-robot-evaluate
description: Define rigorous robot stress-test metrics, seeds, replays, failure corpora and honest before/after policy comparisons for embodied and language-authored scenarios.
---

# /project-robot-evaluate — Repeatable evaluation and replay

## Mission and bounds

Own EvaluationRun/EvaluationReport, metric definitions, policy comparison methodology and transparent evidence levels.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Define nominal control and perturbation test families for Microduck, plus per-trial seed and policy/model version binding.
2. Write robust fall detection, recovery time, upright and task-completion metrics with coordinate-frame and tolerance notes.
3. Record source of disturbance: scripted scenario vs XR hand/controller; include actual applied simulator force/impulse and estimate provenance.
4. Specify determinism expectations: same state/inputs vs bit-identical replay caveat; define test tolerance, clock synchronization and missing input policy.
5. Build reproducible aggregated reports: number of trials, failure rate, confidence/variance, worst case and per-run links. Display limitations clearly.
6. Distinguish evaluation against original policy vs a later trained candidate. Require locked held-out and regression suites before claiming robustness improvement.
7. Define what a readiness report can assert based on simulations and what real-world deployment risks remain unknown.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
