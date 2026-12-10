# Product requirements

**Status:** PROPOSED (architect draft, 2026-11-11), built on the owner's vision in `docs/project/PRODUCT_VISION.md` and decisions DEC-001…DEC-018. Not owner-approved. **No product exists yet.**
**Working name:** Immersive Robotics Simulation Platform (neutral; a name is proposed in §9 and not used elsewhere until approved).

## 1. Thesis

Robots are usually stress-tested by people who watch a screen and type numbers. But the people who build robots already know, in their hands, how to unbalance one. This product lets a robotics engineer **step up to a physically simulated robot and test it by hand**, inside a test condition they described in a sentence — and it turns what they did into evidence: bounded, logged, replayable, and repeatable across seeds and policies.

One line: **a robot test bench you can stand at, where a push made by hand becomes a reproducible test case.**

## 2. Who it is for, and the jobs they hire it for

| User | Job | What they need from the product |
|---|---|---|
| Researcher | "Find how and when this policy loses balance, and show it rigorously." | Scenarios with explicit numbers, seeds, fall/recovery metrics with intervals, replay, export |
| Robot developer | "Check my new policy against the old one before I put it on hardware." | Same suites, same seeds, paired comparison, honest claim limits |
| Demonstration operator | "Show a live audience something true and striking in four minutes." | A reliable script, clear labels of what is live and what is estimated, a fallback |
| Platform maintainer | "Add a robot or an operator without breaking evidence." | Contracts, adapter tests, provenance records |

Later audiences (educators, creators) are possible and not designed for now.

## 3. Product requirements

Each is traced to milestones in `docs/planning/MILESTONES.md` and to module requirements in `specs/`.

| ID | Requirement | Source | First met at |
|---|---|---|---|
| PRD-001 | A user can describe a physics test in plain language and receive a numeric, bounded, inspectable scenario to accept or reject before it runs. | DEC-003, vision §A | M-06 (typed text, offline), M-08 (models, voice) |
| PRD-002 | The simulated robot is driven by a real policy in a real physics engine; what the user sees is that simulation's state. | DEC-004, DEC-009 | M-01 (proved), M-04 (seen) |
| PRD-003 | A user wearing a Quest 3 can push the simulated robot with a bare hand or a controller, and the robot's response is computed by the physics engine from a bounded simulated contact. | DEC-004, DEC-010 | M-05 |
| PRD-004 | Every force attributed to a human push is labelled as a model-based estimate, with the model and its version; the product never presents it as measured. | Demonstration contract | M-05 |
| PRD-005 | Every run produces evidence sufficient to re-execute it and verify the outcome: scenario, model and policy digests, seed, inputs by step, outcome. | Vision "scientific usefulness" | M-03 |
| PRD-006 | Results are reported as rates over repeated seeded trials with uncertainty, with scripted and embodied disturbances kept separate. | Demonstration contract | M-03, M-07 |
| PRD-007 | A push performed by hand can be saved as a named test case and replayed against any policy and seed. | Architect proposal (differentiator) | M-05 |
| PRD-008 | The product always shows whether the user is looking at a live simulation, a replay or a stand-in, and reports tracking loss and latency instead of hiding them. | Demonstration contract | M-04 |
| PRD-009 | Users can create and handle physics objects by language and by hand — for example a ball that appears in the hand and can be thrown. | DEC-010, vision §B | M-09 |
| PRD-010 | The product runs entirely on the user's own computer and headset; no GPU, account or network service is required for the core experience. | DEC-008, DEC-017 | M-07 |
| PRD-011 | Policies can be compared on locked suites with paired seeds, and the product states the strongest claim the data supports. | Vision, Nemesis inspiration | M-11 |
| PRD-012 | The product can search automatically for the smallest disturbance that makes a policy fail, within stated bounds and budget, and a person can compete with it on equal terms. | DEC-012 | M-12 |
| PRD-013 | With consent, the product records synchronised head pose and hand motion with simulation events and exports them as a documented dataset. | DEC-011 | M-13 |
| PRD-014 | On request, the experience runs in passthrough with the robot anchored in the user's real room. | DEC-003 | M-14 |
| PRD-015 | Test conditions can be proposed from a photograph, with every inferred quantity shown as an estimate with a range. | DEC-012 | M-15 |
| PRD-016 | A real held object can be associated with a virtual counterpart after explicit two-hand confirmation, with pose uncertainty disclosed. | DEC-010 | M-16 (research) |
| PRD-017 | Policies can be genuinely fine-tuned on discovered failures and are promoted only through frozen-suite gates and a human decision. Until that exists, the product says training is unavailable. | DEC-005 | M-18 |
| PRD-018 | Users can get generated control panels and gesture bindings for simulated things, and later for approved external devices, through declarative, permissioned bindings with a global stop. | DEC-012 | M-19, M-20 |
| PRD-019 | Additional robots can be added through a tested adapter contract. | DEC-012 | M-21 |
| PRD-020 | The product and repository state accurately what is implemented, tested on which platform, estimated, or stood in for. | CLAUDE.md evidence vocabulary | M-00 onward |

## 4. Primary journeys

### Journey A — Describe, step in, challenge, evaluate (first demonstration, M-07)

1. Start the host; the robot walks under its policy on the desktop view.
2. Type "walk forward on a slippery floor and test side pushes"; review the numbers; accept.
3. Put on the headset; the robot stands at true size on a bench at a comfortable height.
4. Push it with a finger, then a palm, then a controller. Each contact shows an estimated force; the robot leans, recovers or falls by physics.
5. Save one push as a test case.
6. Run the typed scripted push and the saved push across twenty seeds; read fall rates with intervals.
7. Replay a run; the system confirms the outcome reproduces.

### Journey B — Generate, handle, capture, reuse (M-09, M-13)

1. Say "put a light ball in my right hand".
2. The ball appears in the tracked palm; throw it at the robot; the impact is logged.
3. Turn on recording with explicit consent; interact; stop with one gesture.
4. Export a dataset with frames, rates, gap masks and a notice that raw human motion is not robot actions.

### Journey C — Compare and probe (M-11, M-12)

1. Choose two policies and a locked suite; run paired seeds.
2. Read the comparison and the claim the data permits.
3. Start an automated probe with a run budget; it reports the smallest failing disturbance it found and a minimal reproducing scenario.
4. Try to beat it by hand under the same bounds.

## 5. Experience principles

1. **Physics decides.** Nothing falls because a script said so.
2. **Numbers are visible.** Every scenario and result can be read as quantities with units.
3. **Estimates are called estimates.** Especially forces from hands.
4. **Limits are shown, not hidden.** When a push is rate-limited or capped, the user sees it.
5. **The bench, not the arena.** The robot is small (about 25 cm, under 1 kg). The interaction is close, at arm's length, at true scale — closer to handling an instrument than fighting a machine.
6. **One sitting, no setup.** Open a local address in the headset browser.

## 6. Non-goals

- Not a general "generate any world" tool. Scenarios are built from a tested vocabulary that grows deliberately.
- Not a force-measurement instrument. Hand tracking gives poses.
- Not a claim of real-world readiness. Simulation results are about the simulation.
- Not instant retraining, and never simulated retraining.
- Not control of real robots or devices in early milestones; later only behind permissions and a safety case.
- Not a multi-user cloud service.
- Not facial-expression or eye-gaze capture; the headset provides head pose.

## 7. Success dimensions and how each will be judged

| Dimension | Judged by | Where defined |
|---|---|---|
| Credible physics | Replay reproduces; adapter matches upstream reference; nominal suite passes | `specs/physics-runtime`, `specs/robot-microduck`, `specs/evaluation` |
| Embodied fidelity | Contact registration rate, input age, tracking gaps, frame rate — measured on device and shown | `specs/xr-runtime`, `specs/xr-interactions` |
| Scientific usefulness | A third party can re-run a shared bundle and get the same result | `specs/evaluation` |
| Authoring reliability | Corpus outcomes; zero out-of-bounds executions | `specs/scenario-engine`, `specs/agent-orchestrator` |
| Delight | Operators complete Journey A unaided in under five minutes after one walkthrough | M-07 rehearsal notes (qualitative) |
| Pragmatism | Core experience installs within the disk budget and runs on CPU | `specs/platform-devex` |

## 8. Constraints that shape the product

- Development on a Linux PC without a GPU for now (DEC-017); Windows is a later verified target (DEC-018, pending confirmation).
- First robot is the simulated Microduck (DEC-009). Its meshes are licensed for non-commercial use only; this must be resolved before any commercial offering (`RISK-002`, ADR-0012).
- Headset client is a web application in the headset browser (ADR-0002), which limits hand-tracking rate and camera resolution compared with a native application.

## 9. Name candidates (for owner decision; ARCH-009)

Trademark and domain availability have **not** been checked.

| Candidate | Idea | For | Against |
|---|---|---|---|
| **Jostle** (recommended) | To push or bump — exactly what the user does to the robot | Short, a verb, memorable, describes the differentiator, friendly enough for a duck-sized robot | Common English word; availability unknown |
| **Handproof** | Proof established by hand; also "proofed against hands" | States the evidence angle | Slightly abstract; sounds like a security product |
| **Bracework** | Robots bracing against disturbance; a workshop for it | Engineering tone, suits a research tool | Less immediate |

Recommendation: **Jostle**, with the descriptive line "a robot test bench you can stand at". Until the owner approves, all files keep the neutral working name.

## 10. Open product questions (non-blocking; reversible defaults chosen)

| Question | Default taken | Decided by |
|---|---|---|
| Is Windows still planned, and when? | Yes, later (DEC-018) | Owner |
| May an optional remote language model be used? | Off; offline author is default | Owner |
| Commercial path for the Microduck meshes | Unresolved; non-commercial use only for now | Owner, before startup phase |
| Does the target event require a specific vendor's models? | Unknown; adapter slot exists | Owner |
| Is a Quest 3 available for M-02? | Assumed yes; plan continues without it up to the device gates | Owner |
