# Technical constraints and feasibility validation

**Authoritative host:** Windows desktop or laptop with NVIDIA RTX 4070 GPU. **XR client:** Meta Quest 3. **Initial robot:** Microduck simulation only. **Explicit prohibition:** no WSL, no Linux-required host environment, no required cloud compute. Do not change these without owner approval.

## Capability layers that must not be conflated

| Layer | What would demonstrate it | What does **not** prove it |
|---|---|---|
| Native Windows simulator | Python MuJoCo installation and stepping an official MJCF model on Windows | A Linux/WSL README; successful `pip install` alone |
| Microduck control | Real policy checkpoint/ONNX loaded, observations correct, actions applied to MuJoCo | Animated mesh or a standing default pose |
| RTX 4070 GPU acceleration | Measured supported GPU workload on host | Having an NVIDIA GPU or CUDA toolkit installed |
| Quest live interaction | Verified Quest 3 input + host sim state updates + measured latency | Browser emulator recording or a prerecorded rendered clip |
| Force application | A documented contact/impulse/force profile applied at a MuJoCo body and logged | Triggering a fall animation on a pinch event |
| Natural-language authoring | Agent returns valid typed spec, rejects out-of-bounds output and shows choices | Prompt-response text without physics execution |
| RL learning | Checkpoint changes from an actual tracked training run; repeatable before/after evaluation | Switching from one existing pre-trained policy to another |
| Embodied dataset | Timestamped pose/hand/video + coordinate frames/confidence/export and consent | An unaligned video file |

## MuJoCo and Microduck

- MuJoCo's official Python package supports native Windows installation via pip (`mujoco`) with bundled runtime according to official docs. Confirm exact version and Python ABI on user's machine.
- `pollen-robotics/microduck_rl` documents MuJoCo Warp (`mjlab`), PPO, policy export to ONNX, a CPU-based MuJoCo policy inference script and robot MJCF assets. **Dependency compatibility and licensing must be assessed individually**. Do not assume its training stack runs on native Windows; it may have Linux/CUDA-specific assumptions.
- Favor a **vertical compatibility spike**: create a clean Windows venv, install a supported Python version, load official Microduck MJCF, step in CPU MuJoCo; then obtain a legally usable policy with clear provenance, run verified inference, measure speed; then evaluate XR bridge; only afterward revisit local GPU training.
- If the official upstream inference script isn't Windows-native, design a thin and documented adapter rather than rewriting the whole upstream stack. Keep actuator/observation semantics accurate; a visually moving mesh is not equivalent to policy control.
- Preserve metadata: robot model asset digest, simulation library version, controller frequency, policy version/hash, observation/action schema, actuator and collision model, units.

## XR runtime decision (not preselected)

Investigate viable native Windows development approaches that actually build for Quest 3:

- **Unity + OpenXR + Meta Quest SDK** (Quest Android app; simulator on Windows) — strong native XR tooling, external Python/IPC integration effort, build/version maintenance.
- **WebXR + Three.js/Quest Browser** (Quest browser; Windows sim server) — browser deployment and shared JS code, but API passthrough, hand, physics/latency and browser permission support must be proven on actual firmware.
- Other mainstream options only when evidence suggests better fit.

Claude must compare: hand/controller tracking, passthrough/MR support, usable camera frames for future segmentation, speech input, network messaging, launch friction, data access, shader/render performance, offline Windows LAN behavior, plugin license/support and reproducibility of builds.

## Authoritative physics and synchronization

- One authoritative MuJoCo state running on Windows. XR rendering should **consume sim state** rather than run an incompatible independent physics world and pretend the outcomes are identical.
- Define frames: world, robot root, robot body, left/right hand, controller, real-object anchor (if available). Document left/right-handedness, meters, radians, quaternions and gravity axis.
- Define timing: simulation step, controller step, XR sample timestamp, local monotonic clock, network time mapping, interpolation/prediction and stale-packet policy.
- Inbound XR input becomes a typed, bounded event/interaction signal; host translates into simulator contact or perturbation; host emits state/ack for view and run journal.
- Decide how physical push maps to simulated perturbation. Direct tracked-hand pose does not provide measured contact force. Determine proxy rigid body, collision solver coupling, or velocity-derived impulse with physically explicit assumptions and guardrails.
- Keep authoritative object state separate from rendering-only cosmetics. Log gaps and quality degradations.

## GPU/compute and memory

- An RTX 4070 is **not** evidence a 24 GB open-weights LLM or massive batched RL setup will fit. Check exact card VRAM, compute capability and current driver. Avoid suggesting Muse Glimmer 30B 24 GB path as the required local solution.
- Separate GPU-accelerated rendering, LLM inference, and RL. Concurrent VR rendering and local training may compete for compute; plan workload staggering or performance budgets.
- Model provider choice is open. Remote model API calls for speech/agent inference would conflict with a strict interpretation of “everything on Windows”; plan an explicit fully local baseline, and label remote APIs as optional proposals requiring user approval. No cloud as a hidden requirement.

## Safety, trust, consent

- No arbitrary LLM-generated Python/PowerShell executed as part of scenario creation. A typed scenario compiler should restrict supported operations/units/limits and require explicit review for destructive/hardware actions.
- No real robot actuation in earliest iterations. Later connectors must have permission boundaries, arm/disarm, rate/force limits, watchdog, logs and stop controls.
- Capture of headset video, hands and head pose needs informed consent, opt-in recording, accessible stop and dataset deletion/export controls. Data may reveal sensitive environment details; keep local by default unless owner approves transfer.
- For an MR experience, designate safe physical play area; avoid encouraging user to run into actual obstacles while wearing headset.

## Windows-native feasibility checklist (Claude to turn into an engineering spike)

1. Confirm Windows OS, PowerShell version, GPU driver, NVIDIA toolkit (if needed), Python toolchain and free disk.
2. Create isolated project environment using native PowerShell commands. Document required environment variables without committing secrets.
3. Install official MuJoCo and load/step a minimal scene; then official Microduck model.
4. Verify dynamic state/collision + visualization using Windows-native viewer.
5. Verify a documented Microduck policy file, inference dependency, action/observation ordering and policy-driven movement; log test evidence.
6. Evaluate native Windows `microduck_rl`/`mjlab`/Warp dependencies separately and record pass/fail, exact versions, blockers. Do NOT assume successful GPU PPO.
7. Establish local host/headset communication over same LAN or tested USB network approach; record protocol and failure recovery.
8. Validate chosen Quest interaction stack on actual Quest 3, not only PC editor/emulator.
9. Log sample input, applied perturbation and resulting simulated state with synchronized clocks; prove repeatability using synthetic tests.
10. Measure performance and comfort, including GPU contention and controller/hands dropout.

## Required feasibility decision table

For each subsystem report: Candidate | Native Windows supported? (source plus actual test) | Quest support? | Maturity | Integration cost | License | Failure mode | Recommended path | Fallback | Test evidence path.
