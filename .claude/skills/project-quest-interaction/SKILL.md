---
name: project-quest-interaction
description: Design and verify embodied Meta Quest 3 interactions—hands, controllers, object creation, pushes and optional mixed reality—while keeping MuJoCo physics authoritative.
---

# /project-quest-interaction — Quest tracking and embodied manipulation

## Mission and bounds

Own hand/controller pose acquisition, frame calibration, physics contact mapping, interaction state machine, latency and future real-object confirmation.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Compare native Quest/Unity/OpenXR and WebXR approaches with concrete device API evidence; do not pick a stack because a competitor used it.
2. Define pose transforms headset/hand/controller -> virtual robot/world, units and handedness; test recenter and play-space boundaries.
3. Model tracked hands/controllers as kinematic input devices, NOT direct Newton force sensors. Specify an explicit virtual proxy collider or bounded impulse estimator and calibration process.
4. Define contact lifecycle: approach, touch, sustained push, release, tracking lost, invalid contact, stop; apply only validated events at the authoritative physics host.
5. Specify both bare-hand and controller interactions and decide feature-by-feature priority based on practical hardware fidelity; no permanent feature exclusion.
6. Plan voice “ball in my hand”, grab/throw and two-hand confirmation as separate interaction capabilities with collision, attachment and mass semantics.
7. For optional MR, define spatial anchors, real obstacles, camera/passthrough permissions, real-object selection and tracking uncertainty; no fabricated object-pose certainty.
8. Measure Quest actual-device frame rate, hitches, tracking gaps, end-to-end latency and comfort; keep a desktop emulator fallback clearly labelled.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
