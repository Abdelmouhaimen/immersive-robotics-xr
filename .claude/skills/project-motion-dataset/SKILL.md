---
name: project-motion-dataset
description: Specify opt-in Quest head/hand pose, video, interaction and object state capture with timestamps, coordinate frames, missing-data quality and export for future robot learning.
---

# /project-motion-dataset — Embodied motion capture and research dataset quality

## Mission and bounds

Own sensor semantics, privacy, synchronized capture and downstream retargeting prerequisites; avoid promising that raw head/hand tracking trains a robot by itself.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Define tracked sensor vocabulary for Quest 3: headset position/orientation, controller poses, WebXR/SDK hand joint samples, confidence and frame validity; distinguish true facial tracking from head orientation.
2. Design capture session IDs, clock correlation between Quest and MuJoCo, units, frames, calibration parameters and synchronization with scene/robot state and optional video.
3. Define opt-in record/stop, visible recording indicator, local-first storage, privacy notice, deletion and export controls.
4. Record interaction semantics: object ID, collision proxy, virtual gripper state, estimated contact, phase/intent/action/outcome labels and robotic context.
5. Generate a dataset manifest specifying subject-independent sensor fields, timestamp units, missing-frame masks, quality flags, hashes and supported format.
6. Define playback/review with raw vs resampled timing and a validation fixture for dropped frames, drift and frame mismatch.
7. Future robot learning: plan embodiment retargeting, kinematic calibration, action representation and demonstration quality checks before claiming trainability.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
