# ADR-0006 — Scenarios are declarative data compiled by trusted code; out-of-bounds input is rejected, not clamped

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval.
- **Date:** 2026-11-11
- **Covers:** capabilities SIM-01, SIM-05, SIM-06, SIM-07, SIM-08.

## Decision

1. A scenario is a **`ScenarioSpec` JSON document** (`specs/scenario-engine/scenario.schema.json`). It can express only what the schema allows: a robot and task, ground and gravity, primitive objects, and a list of typed perturbations. It has no field that can hold code, a file path, a URL or an MJCF fragment.
2. **Authors produce data; only the compiler touches the simulator.** People, templates and language models all emit the same document. The scenario compiler — ordinary reviewed code — validates it and builds the MuJoCo model and the perturbation schedule.
3. **Three validation layers, in order:**
   - *Schema:* structure, types, absolute sanity bounds, no unknown fields.
   - *Robot bounds:* limits from the robot's `bounds_profile` (maximum external force, impulse, payload, slope, friction range, command range). These scale with the robot: for a 0.74 kg robot the force ceiling is on the order of newtons, not hundreds.
   - *Semantic:* references resolve (body names, policy channels), perturbations do not overlap in contradictory ways, total duration and counts within limits.
4. **Reject, never silently clamp.** A value outside bounds makes the whole spec `rejected`, with a message naming the path, the value and the limit. The author (human or model) may then propose a corrected spec, which is shown as a new proposal. Rationale: silent clamping makes the user believe a test ran that did not. (This is a deliberate difference from the Nemesis design, which per its source clamps numeric values to an envelope.)
5. **Assumed defaults are visible.** Any value the author filled in that the user did not state is listed in `assumed_defaults` and shown in the review step.
6. **Human confirmation before execution** in interactive use: the user sees the numeric spec and accepts or rejects it. Batch use (suites, search) runs only specs that validated, under a budget.
7. **Identity by digest.** A validated spec has a `spec_digest` over its canonical serialisation. Runs and reports refer to that digest, so "the same scenario" is checkable.
8. **Seeds vary only what `randomization` declares.** The same spec and seed produce the same scripted run.

## Why

- Language models are useful for translating intent and unreliable as executors. Confining them to a small typed vocabulary makes their output checkable by ordinary code and makes prompt injection through scenario text harmless: the worst a hostile request can produce is a rejected document.
- Researchers need to read the numbers. A typed spec is its own explanation (SIM-05).

## Alternatives considered

| Option | Why not |
|---|---|
| Model writes MJCF or Python directly | Arbitrary code execution; unreviewable; unbounded physics. Excluded by the project's hard rules. |
| Clamp to bounds with a warning | Users miss warnings; the logged scenario would differ from the request. |
| A custom text DSL with a parser | More to build and to teach a model; JSON with a schema is already supported by structured-output features of current models and by validators in every language. |
| Free-form scene graph from the start | "Any world" is explicitly not promised. The object vocabulary grows operator by operator, each with tests. |

## Consequences

- New capability = new typed operator + compiler support + bounds + tests. This is slower than free-form generation and is the point.
- The vocabulary in version 1.0 is listed in `specs/scenario-engine/requirements.md`; terrain shapes (steps, ramps, routes) and photo-derived geometry are later operators.

## Verification

Schema and must-reject examples under `specs/scenario-engine/examples/` run in `scripts/validate_contracts.py` today. Compiler behaviour: `REQ-SCN-*`, milestone M-06.
