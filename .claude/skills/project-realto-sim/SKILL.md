---
name: project-realto-sim
description: Plan photo/segmentation-driven real-to-sim and Quest MR object association with explicit uncertainty, calibration and future physical-prop tracking.
---

# /project-realto-sim — Perception, real-to-sim and virtual/real object association

## Mission and bounds

Own future photo/room/object perception specs, semantic segmentation contracts, estimated environment properties and two-hand confirmation interaction.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Separate segmentation (what pixels belong to an object) from metric reconstruction (true shape, orientation, mass, friction). Define uncertainty output for every inferred property.
2. Design image/frame permissions, privacy, local processing options and inputs from Quest passthrough where SDK supports them.
3. Describe geometry estimation, scale anchors, scene registration and fallback manual tuning for terrain ramps/steps or a handheld ball.
4. Specify real object selection/confirmation: identify a physical ball, outline/tag it, require user confirmation with other hand, create a virtual twin with metadata, and expose tracking confidence.
5. Do not claim actual real-object pose merely because a Quest hand is moving: track explicit association, grip state, occlusion, drift and reacquisition.
6. Provide a typed `PerceptionObservation`/`ObjectBinding` schema, error states and end-to-end reality-check protocol.
7. For research evaluations, distinguish user-provided physics parameter values from AI estimates and record calibration method.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
