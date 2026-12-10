---
name: project-microduck-physics
description: Specify and integrate a physically accurate simulated Pollen Robotics Microduck and policy interface with native Windows MuJoCo and reproducible simulation tests.
---

# /project-microduck-physics — Microduck model + policy + authoritative MuJoCo runtime

## Mission and bounds

Own robot assets, observation/action/actuator contracts, simulation reset and stepping, and physics evidence. Treat the upstream simulation models as third-party assets with licenses.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Inspect `pollen-robotics/microduck_rl` MJCF model variants (walking vs ground-contact) and choose a collision model suitable for hand/body impacts after validating semantics.
2. Pin robot model hash, joint names/order, coordinate frame, actuator and collision material parameters. Specify reset and safety limits.
3. Document supported policies, expected observation vector, normalization, command channels and controller step rate. Use upstream exporter/ONNX metadata; do not invent a neutral placeholder policy.
4. Define API contract: load_model, load_policy, reset(seed), step(actions or controller), apply_perturbation, get_state, get_contacts, snapshot/replay, fail(error).
5. Validate a standing and walking baseline with measurable expected behavior; compare scripted perturbations and stochastic seeds.
6. Define a body-contact policy for VR interaction so pushes cannot bypass MuJoCo. Write failure tests for stale input, invalid body names, excessive impulses and untrusted scenario settings.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
