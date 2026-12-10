---
name: project-windows-compat
description: Investigate and verify a strictly native Windows RTX 4070 development stack for MuJoCo, Microduck policy inference, Quest connectivity and later RL training, without WSL or mandatory cloud.
---

# /project-windows-compat — Native Windows compatibility and dependency triage

## Mission and bounds

Own the compatibility matrix and first engineering spike. Distinguish simulator stepping, policy inference, VR communication, GPU training and model inference as separate capability proofs.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Inventory OS, PowerShell, GPU VRAM, Python versions, NVIDIA driver, CUDA and local network configuration; never request secrets.
2. Check official MuJoCo Windows installation against the intended Python version. Test minimal MJCF stepping and collision under a clean native Windows virtual environment.
3. Locate the official Microduck assets and an actual policy file. Validate model licensing, observation ordering, action units, controller frequency, actuator model and exported ONNX normalizer.
4. Attempt the least-risk CPU MuJoCo + policy inference path on Windows. If upstream scripts are Linux-only, isolate adapters, document exact failure, and propose a Windows-safe alternative.
5. Investigate mjlab/MuJoCo Warp/PPO Windows/CUDA compatibility as a **separate future spike**, not a prerequisite to simulation/evaluation. Estimate VRAM load on RTX 4070 and coexistence with rendering.
6. Test the Quest client network or USB communication using actual device. Record end-to-end latency and reconnect behavior; keep transport decisions in ADRs.
7. Publish exact reproducible **PowerShell** commands and evidence (versions, stdout/stderr, success/failure, warnings) tied to repo revision.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
