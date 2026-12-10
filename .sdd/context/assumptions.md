# Assumptions — DO NOT PRESENT AS VERIFIED

Updated 2026-11-11 after planning-time research. "Basis" is what is known from reading; none of it is a test. States: `OPEN` (untested), `SUPPORTED_BY_READING` (documentation or source read, still untested), `CONFIRMED` / `REFUTED` (only after an observed test with an evidence file).

| ID | Assumption | Basis so far | Test (milestone) | State |
|---|---|---|---|---|
| A-001 | The official Microduck MJCF loads and steps in CPU MuJoCo on the development host (originally: on Windows) | Upstream files read: plain MJCF + 38 STL meshes; upstream locks MuJoCo 3.10.0 with Linux and Windows wheels | M-01 (Linux); M-10 (Windows) | CONFIRMED (2026-11-22, Linux; M-01 evidence) |
| A-002 | A walking policy is legally available and runs here | Policies published by the robot's authors on Hugging Face, tagged Apache-2.0 (read through a summariser; model card empty) | M-01 | CONFIRMED (2026-11-22; apache-2.0 model card; walks; M-01 evidence) |
| A-003 | The chosen Quest client exposes adequate hand and controller input and a local connection to the host | Meta documentation for WebXR hands, controllers, `adb reverse`; an independent open project uses the same approach | M-02 on a real Quest 3 | SUPPORTED_BY_READING |
| A-004 | An estimated contact force from a tracked push is scientifically useful when bounded, versioned and calibrated | Design argument (ADR-0005) | M-05 calibration; M-07 protocol | OPEN |
| A-005 | The upstream training stack runs natively on Windows with the RTX 4070 | Upstream requires a CUDA GPU; `mjlab` documents Windows via WSL only for evaluation and warns of instability; an unmerged branch concerns Windows CUDA | M-17 | OPEN (signals mixed) |
| A-006 | A fully local language and voice pipeline meets baseline authoring needs | Template author is local by design; a local model and local speech are unmeasured and constrained by no GPU and little disk | M-06, M-08 | OPEN |
| A-007 | Quest 3 provides head pose and hand joints; facial expression is a separate capability not available here | WebXR Hand Input: 25 joints per hand, no confidence value; no face or eye tracking on this headset | M-02 | SUPPORTED_BY_READING |
| A-008 | Reliable tracking of a real held object is feasible | None; browser camera feed reported at about 1280×960 | M-16 | OPEN |
| A-009 | The policy walks acceptably without the upstream actuator model, or that model can be installed standalone under an acceptable licence | Upstream warns that running without it is not what the policy was trained with; library licence unchecked | M-01 | CONFIRMED that the actuator model installs standalone (Apache-2.0) and is used; native actuators change gait speed ≈ 30 % (M-01) |
| A-010 | Adding push-target collision shapes on a dedicated collision bit does not change locomotion | Design argument; upstream walking model has foot collisions only | M-05 identity test | OPEN |
| A-011 | Simulation and policy inference are bitwise repeatable on one machine | MuJoCo is deterministic by design; ONNX Runtime threading behaviour unverified | M-01, M-03 | CONFIRMED same machine, across processes (M-01) |
| A-012 | "For now" in DEC-017 means Windows remains a later target (DEC-018) | Interpretation of the owner's wording | Owner confirmation | OPEN |
| A-013 | The core environment, client dependencies and assets fit the development host's free disk (5.7 GiB) | Estimates only | M-01 | CONFIRMED after owner freed disk (52 GB free 2026-11-22); env 254 MB |
| A-014 | Hand tracking at the browser's rate (about 30 Hz by default) supports slow-to-moderate pushes | Documentation figure; no device measurement | M-02, M-05 | OPEN |
| A-015 | A Quest 3 is available to the owner for device milestones | Stated target (DEC-006); none attached at planning time | Owner | OPEN |
