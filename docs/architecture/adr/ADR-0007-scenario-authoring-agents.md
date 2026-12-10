# ADR-0007 — Scenario authoring: one interface, an offline default, optional language models

- **Status:** PROPOSED (architect recommendation). The use of any remote service needs explicit owner approval.
- **Date:** 2026-11-11
- **Resolves:** ARCH-005. **Covers:** SIM-01, SIM-02, SIM-04, SIM-09.

## Context

The owner wants natural-language authoring and no required cloud (DEC-008). The current development machine has no GPU and under 6 GiB of free disk, so a capable local language model cannot be installed or run at interactive speed today. That tension is recorded here, not papered over.

## Decision

1. **One interface, `ScenarioAuthor`:** text in (plus the current scenario and the robot's bounds), `ScenarioSpec` proposal out. Authors have no other power: they cannot run the simulator, read files or call tools. Swapping authors never changes the compiler or the runtime.
2. **Three interchangeable tiers:**

| Tier | What it is | Works offline, CPU-only | Status in plan |
|---|---|---|---|
| **A. Template author** | A deterministic phrase-pattern parser over a fixed vocabulary ("push from the right with 3 N after 2 s", "slippery floor", "lower gravity"). No model. | Yes | **Default.** Delivered in M-06. Labelled `author_kind: template`. |
| **B. Local model** | A small open-weights model run on the host with output constrained to the schema. | Yes in principle; speed and quality on this CPU are unmeasured, and model files need disk that is not free today | Optional. Feasibility measured in M-08 if disk allows. |
| **C. Remote model API** | A hosted model called with schema-constrained output. | No | Optional, **off by default, owner approval required**, key supplied by the user at run time and never stored in the repository. M-08. |

3. **The same evidence either way.** Every proposal records `author_kind`, author id, model name when applicable, and a digest of the prompt. Reports can therefore always answer "who wrote this scenario".
4. **Authors receive only what they need:** the user's sentence, the schema, the robot's bounds and the current spec. No tracking data, images or files are sent to a tier C service in milestones before perception work begins, and anything sent is listed in the session log.
5. **Voice** is a transcription step in front of the author, run on the host (ADR-0002 notes that browser speech recognition is not dependable on the headset). A small CPU speech model is the offline option; its accuracy and speed on this machine are `TBD - needs measurement` (M-08). The transcript is always shown to the user before a proposal is made.
6. **Honest unavailability.** If no tier B or C is configured, free-form requests outside the template vocabulary get: "I can't interpret that with the offline author. Supported phrases: …". The system never pretends to have understood.

## Why an offline template author first

- It makes the first demonstration independent of any model, network or GPU.
- It forces the vocabulary and bounds to be designed before a model is asked to target them.
- It provides a deterministic baseline for testing the rest of the pipeline.

## Provider notes

The provider behind tiers B and C is a configuration choice, not an architectural one. Candidates are evaluated in M-08 on: schema-constrained output support, rejection-and-repair behaviour on out-of-bounds requests, latency, cost, licence, and data-handling terms. If the project enters an event that requires a specific vendor's models, the tier C adapter is where that is satisfied.

## Alternatives considered

| Option | Why not |
|---|---|
| Remote model as the only author | Makes a cloud service a required path, contradicting DEC-008. |
| Agent with tools (shell, files, deploy) | The ControlAnything design gives its agent shell and file tools and runs generated code unsandboxed; its own documentation calls its guardrails prototype-level. That power is unnecessary for authoring scenarios and is excluded here. Generated controls are handled declaratively (see `specs/connectors/`). |
| Wait for a GPU before doing any language work | Unnecessary; tier A and the schema work do not need one. |

## Verification

`REQ-AGT-*`. Tests use a fixed corpus of requests with expected outcomes (valid spec, rejection with reason, or "not understood"), run against every configured author; results are reported per author and never merged.

## Amendment 2026-11-22 (DEC-020)

The owner approved **OpenAI** as the model provider and **Deepgram** for speech-to-text and text-to-speech. Tier C (remote model) becomes the **default author** from M-06, using strict structured output against our schema; the template author stays as the offline fallback and the deterministic test baseline. Nothing else in this decision changes: authors produce data only, every proposal is validated and reviewed, provenance is recorded, and a cost ledger with owner-set caps is added (`NEMESIS_PARITY.md` §2 row 16).
