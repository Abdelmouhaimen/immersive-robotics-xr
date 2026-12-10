# Required SDD deliverables for Claude — blueprint, not implementation

The owner wants **a complete repo foundation and detailed specs**, while Claude determines milestone boundaries and implementation order. This file defines the documents and their contracts, not their milestone assignments.

## Documentation principles

1. Specs record **behavior to implement**. ADRs record design choices. Plans record sequencing. Tests/evidence record what actually happened. Do not turn an agent-generated suggestion into owner-approved fact.
2. Every normative behavior has a stable ID and acceptance condition. Use `PRD-*` for product-level outcomes, `REQ-<DOMAIN>-NNN` for module behavior, `ADR-NNN` for architecture and `M-XX` for planned milestones once Claude assigns them.
3. Avoid specs that only say "use AI", "realistic", "robust", or "fast". State observable behavior, units, bounds, failure paths and test method. Where no credible threshold exists, mark `TBD - needs measurement` rather than fabricating it.
4. Keep individual specs focused, link instead of duplicating, and distinguish current/approved/inferred/proposed/deferred requirements.
5. One canonical representation per requirement. Start with Markdown and typed schemas; use SpecSync or NotarAI only after checking native Windows and team value.

## Files Claude should author or fill (suggested paths)

```
docs/
  product/
    PRD.md                 # mission, users, scenarios, problem, success
    DIFFERENTIATION.md     # original value, source-inspired feature mapping
  architecture/
    SYSTEM_OVERVIEW.md     # runtime boxes, authority, data flow
    TECHNOLOGY_DECISIONS.md
    adr/ADR-0001-*.md      # consequential decisions
    THREAT_MODEL.md
    WINDOWS_COMPATIBILITY_MATRIX.md
  planning/
    MILESTONES.md          # ordered milestones, dependencies, gates, demo scripts
    BACKLOG_TRACEABILITY.md
    RISK_REGISTER.md
  validation/
    TEST_STRATEGY.md       # desktop/Windows/Quest hardware, sim repeatability
    EVIDENCE_RULES.md     # proof levels; no fake training
specs/
  scenario-engine/
    requirements.md        # NL -> validated physics DSL, examples, rejection cases
    scenario.schema.json
  physics-runtime/
    requirements.md        # sim stepping, collision, units, events, deterministic seeds
  robot-microduck/
    requirements.md        # model version, policy adapter, observation/action, reset
  xr-runtime/
    requirements.md        # rendering, calibration, tracking, recenter, comfort
  xr-interactions/
    requirements.md        # hands/controllers/push/grab/gesture, tracking failures
  evaluation/
    requirements.md        # run metrics, fall detector, seeds, replay, reports
  agent-orchestrator/
    requirements.md        # model tools, permissions, typed plans, fallbacks
  object-authoring/
    requirements.md        # balls, scene objects, collision/inertia/constraints
  mr-and-real-object/
    requirements.md        # opt-in MR, mapping, tracking, confirmation, uncertainty
  perception-realto-sim/
    requirements.md        # image -> estimates, segmentation, calibration
  dataset-recording/
    requirements.md        # head/hand joint capture, timestamp, privacy, export
  rl-training/
    requirements.md        # *future* PPO, policy management, safety/regression gates
  autonomous-evaluation/
    requirements.md        # *future* adversarial search, risk limits, budgets
  connectors/
    requirements.md        # *future* device permissions, safe generated bindings
  windows-devex/
    requirements.md        # PowerShell, dependencies, local setup, CI
  api-contracts/
    requirements.md        # versioned messages, error states, schemas
    *.schema.json
.sdd/
  context/
    owner-brief.md
    decisions.md
    assumptions.md
  changes/
    <change-id>/{discovery,proposal,design,plan,evidence,drift,review,release}.md
```

This is the *target inventory*. Claude can rename modules with documented rationale, merge low-risk ones, or defer deep specifications for remote capabilities, but must maintain **coverage of the full feature inventory** and avoid falsely presenting future features as ready.

## Minimum per-spec record

```
ID: REQ-XR-001
Status: PROPOSED | OWNER-APPROVED | IMPLEMENTED | VERIFIED | DEFERRED
Owner: <team role>
Milestone: M-XX / TBD
Intent: <one sentence>
Actor/Trigger: <who does what>
Preconditions: <what must already be true>
Normative behavior: The system SHALL ...
Error & negative cases: ...
Data contract: <schema + units + timestamp rules>
Acceptance examples: Given/When/Then ...
Verification: <test type, command, environment, evidence location>
Risk & assumption: <bounded, measurable>
Provenance: owner requirement, source inspiration, or architect recommendation
```

## Critical contracts to design early (even if functionality is deferred)

- **ScenarioSpec**: scenario identity, intent, model-specific bounds, environment primitives, perturbation schedule, friction/mass/force and units, generated-by metadata, safe validation results, fixed seed and version.
- **RobotModel**: asset URI and digest, body/joint names, collider set, actuator physics, model frame, reset poses, step rates, capabilities, calibration.
- **PolicyArtifact**: version/hash, source, type (ONNX/checkpoint), observation/action specification, normalizer, parent lineage, supported robot, training provenance.
- **XRInputSample**: monotonic time, headset pose, per-hand joint poses, controllers, tracking status, confidence/gaps, origin calibration, user consent state.
- **InteractionEvent**: source (hand/controller/voice/object), selected object, event, frames, velocities, contact proxy, estimated impulse/force and mapping algorithm/version.
- **EvaluationRun**: scenario+robot+policy digest, seeds, perturbations, simulation steps, traces, errors, outcomes and artifacts.
- **EvaluationReport**: fall rate/recovery time/velocity tracking, confidence/uncertainty, count, coverage, comparison baselines, replay links and methodological caveats.
- **MotionCaptureSession**: video references, synchronized joint poses, coordinate conventions, missing-frame flags, consent, retention, export/license metadata.
- **TrainingJob** (future): training code commit, env/reward versions, seeds, checkpoint lineage, compute platform, validation results, approved promotion.
- **GeneratedConnector** (future): allowed devices, capabilities, permissions, constrained actions, verification receipts, audit log, stop signal.

## Non-functional requirements to put into specs

- Measurable comfort/frame budgets in Quest, simulator stepping frequency, network jitter and recovery from dropout.
- Reproducibility: deterministic scenario/replay where supported; allow explicit tolerance for non-bitwise determinism.
- Privacy/data minimization: opt-in capture, local encrypted or access-controlled storage as justified, export/deletion.
- Security: LLM output schema validation, no free executable commands, device connector least privilege, secret handling.
- Scientific defensibility: locked evaluation sets, no train/eval leakage, confidence intervals or appropriate variance summaries, no cherry-picked claim of robustness.
- Compatibility: native Windows-only setup and documented supported versions, real Quest hardware tests.
- Maintainability: contract tests for robot and XR adapters, ADR traceability, small changes with CI.

## Roadmap deliverable template (Claude to fill)

For each milestone:
- ID, priority, title and outcome.
- Dependency list and why now.
- In scope, out of scope and future feature links.
- User demonstration in 5-10 concrete actions.
- System architecture slice and new contracts.
- Detailed acceptance criteria incl. failure behavior and **actual verification surface**.
- Working deliverables, runnable commands (PowerShell), device tests, CI artifacts.
- Risk register, fallback if a dependency fails, explicit proof level.
- Review gate: can proceed only when evidence exists and owner approves consequential changes.

## Early engineering questions Claude must resolve with evidence

1. Can native Windows MuJoCo load Microduck's official body and step dynamics?
2. Can a known/available Microduck policy run correctly under Windows without recompiling a Linux-only stack?
3. Which Quest 3 runtime can reliably access the required tracking/voice/passthrough capabilities?
4. How is host MuJoCo state streamed to Quest without mixing physics engines or hiding latency?
5. How will the owner apply an **estimated** but reproducible perturbation via hands/controllers?
6. How can we record and replay evaluations with honest metrics?
7. What, if anything, is actually compatible with native Windows RTX4070 for future PPO retraining?

Do not block writing the roadmap while these unknowns remain; include a **feasibility milestone** that resolves them.
