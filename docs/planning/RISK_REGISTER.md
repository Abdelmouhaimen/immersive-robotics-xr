# Risk register

**Status:** PROPOSED (2026-11-11). Not owner-approved. Likelihood and impact are the architect's judgement (H / M / L), not measurements.
"Tested by" names the milestone whose evidence will confirm or retire the risk.

## Top five (read these first)

1. **RISK-002** — the Microduck meshes are non-commercial. Fine for a hackathon and research; a blocker for a commercial product unless resolved.
2. **RISK-003** — the upstream policy may only walk correctly under the upstream actuator model, whose library and licence are unchecked.
3. **RISK-006** — hand tracking in the headset browser is about 30 Hz with no confidence value; fast hand strikes will be coarse.
4. **RISK-010** — no Quest 3 was attached at planning time; every on-device claim is unverified until M-02.
5. **RISK-001** — the development disk is 99 % full (5.7 GiB free), which constrains every install.

## Register

| ID | Risk | L | I | Signal that it is happening | Mitigation | Fallback | Tested by |
|---|---|---|---|---|---|---|---|
| RISK-001 | **Disk nearly full on the development host** (5.7 GiB free). Environment, client dependencies, assets and run data may not fit; a full disk can corrupt evidence. | H | M | Install failures; write errors in runs | Inference-only environment; no training stack; disk budget requirement; run directories pruned by policy; free space checked before runs | Free space on the host; move `runs/` and caches to another volume | M-01 |
| RISK-002 | **Mesh licence is CC BY-NC-SA 4.0.** Commercial use and relicensing of the robot's meshes (visual and foot-collision) are not permitted. | Certain | H for the startup path, L for the hackathon | — | Fetch, do not commit; attribution in the product; licence recorded per asset class; owner decision recorded before any commercial step | Permission from the rights holder; independently authored geometry on the Apache-2.0 MJCF (with re-validation of foot contact); or a permissively licensed robot via M-21 | M-01 (licence read directly) |
| RISK-003 | **Policy fidelity depends on the upstream actuator model.** Upstream states that running without it is "not the actuator the policy was trained with". The library is a git dependency whose licence and standalone installability are unchecked. | M | H | Robot falls or walks poorly in nominal conditions | M-01 tests with and without; record which matches training | Reimplement the actuator equations from published parameters if licence allows; or use native actuators with behaviour labelled off-nominal and quantified | M-01 |
| RISK-004 | **Observation or action layout mismatch.** A subtle ordering or scaling error yields a robot that moves but not as trained. | M | H | Adapter actions differ from upstream reference | Step-by-step comparison against the unmodified upstream script on Linux | Use upstream script as oracle; bisect by channel | M-01 |
| RISK-005 | **The walking model has collisions only on the feet.** A hand proxy passes through the body; adding body collisions could alter locomotion. | Certain (read from upstream) | M | — | Push-target shapes on a dedicated collision bit; identity test against the unmodified model | Use the upstream variant with body collisions and the policy trained on it | M-05 |
| RISK-006 | **Hand tracking is coarse for fast contact.** About 30 Hz by default, no confidence value in the browser API, a faster mode with no known web control. | H | M | Missed or late contacts; visible lag between hand and proxy | Controllers as the precision instrument; rate limiting with visible feedback; hand pushes specified for slow-to-moderate speed | Native client (Godot or Unity) on a machine that can build it | M-02, M-05 |
| RISK-007 | **Proxy contact on a very light robot is unstable.** A 0.74 kg robot against a spring-driven proxy may oscillate or tunnel. | M | M | Jitter at contact; force spikes; pass-through | Small proxy mass, near-critical damping, larger shapes, calibration tests before device use | Weld-constraint variant; physics sub-stepping; lower stiffness | M-05 |
| RISK-008 | **Users find a 5 N ceiling unsatisfying**, or cannot topple the robot at all, or topple it too easily. | M | M | Rehearsal feedback | Ceiling set from the scripted force sweep so that the fall threshold sits inside the reachable range | Alternative mapping versions ("gentle", "firm") — never unbounded | M-03, M-05 |
| RISK-009 | **Latency or jitter makes pushing feel wrong.** | M | M | Round-trip latency high or variable; overruns | USB tethering as default; measured budgets; proxy and real hand both drawn | Transport upgrade (WebRTC data channel); lower snapshot interpolation delay | M-02, M-04 |
| RISK-010 | **No headset available when needed.** | M | H for device gates | M-02 device steps `NOT RUN` | Everything except device protocols runs headless; emulator for client development | Demonstrate with desktop pointer and emulator, labelled as such | M-02 |
| RISK-011 | **Quest Browser behaviour differs from documentation** or changes with an update (simultaneous hands and controllers, anchors, camera access, microphone). | M | M | Device observations contradict docs | Record browser and OS version with every device result; feature-detect at run time | Reduce scope of the affected feature; native client | M-02 |
| RISK-012 | **Replay is not bitwise** on the same machine (threaded inference, library nondeterminism). | L | H | Digest mismatch | Deterministic single-thread inference; fixed evaluation order; early test | Tolerance-based replay with the reason stated; investigate until fixed | M-01, M-03 |
| RISK-013 | **Cross-platform results differ** between Linux and Windows. | M | L | Trajectory divergence | Outcome-plus-tolerance comparison; tolerance measured | Report platform in every manifest; do not mix platforms within a comparison | M-10 |
| RISK-014 | **Windows port breaks silently** while development is Linux-only. | M | M | Failures at M-10 | OS-neutral commands; no POSIX-only modules (lint); optional hosted Windows CI if approved | Fix at M-10; budget time for it | M-10 |
| RISK-015 | **Baseline policy is fragile in nominal conditions** on this stack, making stress tests meaningless. | L | H | Falls with no disturbance | Nominal sanity suite gates every evaluation | Try the other upstream policy and model variant; resolve RISK-003 | M-01, M-03 |
| RISK-016 | **Training is infeasible locally** (no GPU now; native Windows training unproven upstream). | H | M (does not affect the demonstration path) | — | Training deferred and decoupled; contracts designed now | Linux GPU machine; export-for-external-training; hosted training only with owner approval | M-17 |
| RISK-017 | **No capable local language model** on this machine (no GPU, no disk). | H | L (offline template author is the default) | — | Template author first; optional remote author behind owner approval | Voice plus templates only | M-08 |
| RISK-018 | **Over-claiming.** A demonstration is described beyond its proof level; estimated forces read as measurements; pre-trained policies described as trained. | M | H (credibility with the target audience) | Wording in UI, slides or README | Evidence rules; wording checks; proof level on every report; review pass | Correct publicly | M-07 |
| RISK-019 | **Resemblance to the inspiration projects** in naming, structure or look. | M | M | Reviewer comparison | Clean-room rule; own vocabulary; names-to-avoid list; different interaction model | Rename or redesign the affected part | M-07 |
| RISK-020 | **Scenario text or model output used as an attack path** (prompt injection, oversized or malformed documents). | M | M | Rejections in logs | Authors have no tools; schema with no code or path fields; reject unknown fields; size limits | Disable model-backed authors | M-06, M-08 |
| RISK-021 | **Network exposure of the host** on a shared network (hackathon Wi-Fi). | M | M | Unknown client connections | Loopback by default; pairing token; origin check; USB for demonstrations | USB only | M-04 |
| RISK-022 | **Privacy of captured motion or camera data.** | L now, M later | H | — | Nothing stored without consent; local only; deletion; separate consent for video | Disable capture features | M-13 |
| RISK-023 | **Upstream changes or disappears** (active repositories; a newer `mjlab` branch exists; policies may be retrained). | M | M | Fetch fails; digests differ | Pin revisions and digests; keep local copies outside git for personal use within licence terms | Stay on the pinned revision | M-01 |
| RISK-024 | **MuJoCo 4.0 migration** changes numerical results. | L (not adopted) | M | — | Stay on upstream's locked 3.10.0; upgrade only through the nominal suite | Remain pinned | later |
| RISK-025 | **Motion discomfort or physical hazard** while wearing the headset. | L | M | Operator reports | Stationary bench interaction; no artificial locomotion; boundary reminders; frame-rate budget | Seated mode; shorter sessions | M-04 |
| RISK-026 | **Scope spread.** Sixteen modules and twenty-one milestones invite working on many at once. | M | M | Several milestones open without gates passed | One milestone gate at a time on the demonstration path; later modules stay at specification depth until reached | Cut stretch items, not gates | ongoing |
| RISK-027 | **Rendering cost of 38 meshes in the headset browser.** | L | L | Low frame rate | Measure in M-04; merge or simplify geometry within licence terms | Primitive visual stand-ins, labelled | M-04 |
| RISK-028 | **Event rules require specific vendor models or platforms** that the plan does not assume. | L–M | M | Owner reports the rules | Author adapter slot for a required provider | Adjust M-08 scope | owner input |

## Unproven assumptions and how each will be tested

| Assumption (see `.sdd/context/assumptions.md`) | Current basis | Test |
|---|---|---|
| A-001 Microduck model loads in CPU MuJoCo here | Upstream files read; MuJoCo wheels exist for this platform | M-01 A-1 |
| A-002 A licensed policy is available and walks | Policies listed on Hugging Face with an Apache-2.0 tag (read through a summariser) | M-01 A-2, A-6 |
| A-003 Quest Browser gives adequate hand and controller input and a local connection | Meta documentation; an independent project uses the same approach | M-02 |
| A-004 An estimated contact force is scientifically useful | Design argument (ADR-0005) | M-05 calibration; M-07 protocol |
| A-005 Upstream training runs natively on Windows with the RTX 4070 | Upstream signals mixed | M-17 |
| A-006 A fully local language and voice pipeline is adequate | Template author by design; local model unmeasured | M-06, M-08 |
| A-007 Headset provides head pose and hand joints; no facial expression | Platform documentation | M-02 |
| A-008 Real held-object tracking is feasible | None | M-16 |
| A-009 The policy walks without the upstream actuator model, or that model can be used | None | M-01 A-7 |
| A-010 Adding push-target shapes does not change locomotion | Design argument | M-05 identity test |
| A-011 Inference and simulation are bitwise repeatable on one machine | MuJoCo is deterministic by design; inference unverified | M-01 A-4 |
| A-012 Windows remains a target (DEC-018) | Interpretation of "for now" | Owner confirmation |
