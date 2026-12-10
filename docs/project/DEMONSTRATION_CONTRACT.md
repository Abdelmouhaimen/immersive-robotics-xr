# First meaningful demo — interaction acceptance hypothesis

**Status:** Proposed acceptance envelope reflecting confirmed goal. Not user-approved thresholds. Claude must propose measurable values after feasibility experiments.

## Essential truth

A person wearing a Meta Quest 3 can use a natural-language-defined stress-test scenario to challenge a **physics-simulated** Microduck using a spatially tracked hand or controller. The challenge changes the simulated state through a reproducible perturbation; the system reports what happened with metrics and replay evidence. All required components run on **native Windows** and the Quest; the simulated Microduck is not a remote physical robot.

## Minimum observable flow

1. Launch the known-good model and a runnable baseline policy on Windows. Verify the simulated robot moves under that policy; fail visibly if no policy can be loaded.
2. Create or select a scenario, including text input like "test sideways pushes while it walks on low-friction ground". Agent converts to a validated, inspectable, bounded configuration.
3. Enter a VR view and observe an accurate live or explicitly time-synchronized replay of Microduck's state; distinguish live simulation from prerecorded animation.
4. Physically reach toward the virtual robot or use a controller-based implement. Detect interactions; translate input into a documented simulated disturbance with force/impulse limits and a visible debug overlay. Log tracking confidence.
5. Robot reacts via physics solver and policy; detect recovery/fall, log pose, velocity, contacts, state, perturbation, timing and model/policy version.
6. Repeat same scripted attack and run a small comparison across several seeds/trials; report success/failure rate, not just one dramatic fall.
7. Save a replay and machine-readable test report. Separate scenario-created pushes and embodied push-derived disturbances.

## Non-negotiable honesty rules

- **Hand poses are not measured forces.** Compute an explicit virtual contact/impulse from tracked kinematics, collision geometry and a chosen proxy; label as a model-based estimate and show the mapping parameters. Do not display "110 N measured by user's hand" if only inferred.
- **Real-time** must be defined by measured latency, simulation/visual sampling, packet drops, update rates and jitter. No implied zero latency.
- For comparing policies, same scenario definitions and comparable trial conditions. Record randomized seeds. Evaluate at least a locked nominal sanity suite.
- A video of a falling robot without dynamics evidence does not satisfy the demo contract.
- Do not say “learned” or “trained” if only a fixed checkpoint was swapped or replayed. Explicit training/retraining is later milestone functionality.
- The project can demonstrate features in a desktop emulator, but **Quest hardware acceptance** is separately reported.

## Proposed telemetry fields

`session_id`, `run_id`, `robot_model_hash`, `policy_id/hash`, `scenario_spec_version`, `scenario_seed`, `runtime_version`, `coordinate_frame`, `time_source`, `sim_step`, `sim_time_seconds`, `xr_timestamp`, `tracking_confidence`, `interaction_source`, `hand/controller_pose`, `virtual_contact_point`, `perturbation_type`, `force/impulse_units`, `force_calibration_version`, `robot_root_pose`, `robot_velocity`, `contacts`, `upright_state`, `fall_state`, `recovery_time_seconds`, `fall_count`, `completion`, `reason_for_abort`.

## Suggested test families for Claude to flesh out

- Unit: schema validation of scenario and force bounds; coordinate transforms; impulse mapping; fall detector; deterministic serialization.
- Integration: same scripted perturbation reproduced at a given seed; policy inference; authoritative simulator update; synchronized network messages; logging and replay.
- XR functional: tracking while walking around robot; controlled hand proximity; contact vs no-contact; high-speed movement; disconnection; controller fallback; world-scale calibration.
- Performance: headset fps and motion-to-photon comfort, simulator step frequency, end-to-end state visibility latency, dropped frames, GPU/CPU usage on RTX 4070 Windows.
- Regression: nominal robot movement, no unexpected falls, scenario seed replay, no unapproved generated executable code.

## Explicitly outside earliest demo requirements

Genuine PPO policy updates, arbitrary scanned worlds, fully interactive MR real-object recognition, arbitrary device connectors, robot hardware deployment, competitive agent opponent, fully autonomous adversarial search, pretrained multi-robot generality. All remain in long-horizon inventory.
