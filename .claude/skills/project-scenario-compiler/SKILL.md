---
name: project-scenario-compiler
description: Turn natural-language requests into a typed, bounded, inspectable, replayable physics scenario rather than executing AI-generated arbitrary simulation code.
---

# /project-scenario-compiler — Natural language -> typed physics scenario contract

## Mission and bounds

Own grammar/schema, compiler validation, agent permissions, safe defaults, editable previews and test case coverage.

**Use this skill when** planning, specifying, designing, investigating, verifying or reviewing work in this subsystem. It is not an instruction to implement features during the current handoff stage.

## Required context

Before acting, read `references/common.md` and `references/playbook.md`, then the authority documents named there. Read the relevant downstream spec when it exists. Status/approval separation is mandatory.

## Core procedure

1. Define scenario operators: surface friction, gravity, gravity direction (if supported), slope, mass, payload, timed force/impulse, initial robot state, motor strength and sensor noise as staged capabilities.
2. For each operation define unit, accepted range, robot/scene applicability, default semantics, timebase and validation failure response.
3. Prompt agent to produce JSON adhering to versioned `ScenarioSpec`, never Python source or shell commands. Hard-validate and reject impossible or unsafe values.
4. Show the user an inspectable semantic summary of every generated numeric parameter, including assumed values and uncertainty.
5. Compile scenario to engine-level operations without silently changing intended geometry or force direction. Record a digest for replay and comparison.
6. Test ambiguous language, mixed units, unknown objects, prompt injection and physically inconsistent instructions. Provide a no-model deterministic fixture for tests that is visibly labelled.
7. Future: accept image/real-world inputs as **estimates**, never facts, with calibration provenance and separately testable perception adapters.

## Stop and escalation

Stop before making irreversible product, safety, permission or dependency changes lacking owner approval. For reversible details propose an ADR with assumptions and measurement. A failed compatibility probe is useful evidence; never hide it or replace Windows with prohibited tools.

## Deliverable

Write a compact decision/evidence packet with exact paths, requirement IDs, tested environment, constraints, unverified assumptions, implementation plan (if authorized) and the next independent validation gate. Keep future capabilities in the roadmap without implying they are implemented.
