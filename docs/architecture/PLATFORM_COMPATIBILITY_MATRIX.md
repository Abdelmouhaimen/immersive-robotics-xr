# Platform compatibility matrix

**Status:** planning-time research, 2026-11-11. **Nothing in this table has been run.** It replaces the `WINDOWS_COMPATIBILITY_MATRIX.md` named in the original deliverables list, because the development host is now Linux (DEC-017, ADR-0001); Windows columns are kept.

How to read the evidence column: **[F]** read directly from a file in the upstream repository; **[O]** official documentation or package index read this session; **[S]** read through a page summariser; **[C]** community or secondary report; **[A]** assumption. None of these is a test. The "Test" column names the milestone that will produce one.

## 1. Development host as observed (2026-11-11)

| Item | Value | Consequence |
|---|---|---|
| OS | Ubuntu 24.04.4 LTS, kernel 7.0, x86_64 | Reference platform; evidence label `TESTED_ON_LINUX` |
| CPU | Intel Core Ultra 5 225U, 14 threads | CPU simulation and inference only |
| GPU | Intel Arrow Lake-U integrated; no NVIDIA | No training, no large local models, no GPU simulators |
| RAM | 30 GiB (25 GiB available) | Ample |
| Disk | **5.7 GiB free, 99 % used** | Hard limit on installs; see RISK-001 |
| Python | 3.12.3 (system), 3.13, 3.10 (conda) | 3.12 is the project interpreter |
| Tools | `uv` 0.12.1, Node 24.11.1, `git`, `adb` | Sufficient for M-01 and M-02 |
| Not present | PowerShell, a connected Quest (none listed by `adb devices`), `gh` | PowerShell scripts could not be verified here |

## 2. Subsystem matrix

| Subsystem | Candidate | Linux x86_64, CPU-only | Native Windows x86_64 (no WSL) | Quest 3 | Maturity | Licence | Main failure mode | Recommended | Fallback | Test |
|---|---|---|---|---|---|---|---|---|---|---|
| Physics engine | MuJoCo 3.10.0 (Python) — the version the robot's upstream lock file pins | Wheel exists [F: upstream lock lists it] | `win_amd64` wheel listed in upstream lock [F] | n/a | High | Apache-2.0 [A, confirm at M-01] | Version differences change numerics | **Yes**, pinned | — | M-01 (Linux), M-10 (Windows) |
| Physics engine, newer | MuJoCo 4.0.0 (released 2026-11-06), Python ≥ 3.11, wheels for Linux and Windows [O] | Available | Available | n/a | New | Apache-2.0 [A] | Changelog notes numerical changes for some integrators [O] | Not yet | Stay pinned | After M-07, via nominal suite |
| Policy inference | ONNX Runtime 1.24.4 CPU (upstream lock) | Wheel [F] | `win_amd64` wheel [F] | n/a | High | MIT [A, confirm] | Thread nondeterminism | **Yes**, single-thread deterministic mode | — | M-01, M-10 |
| Robot model | Microduck MJCF from `pollen-robotics/microduck_rl` @ `0daab16` | Plain XML + STL; no platform dependence expected [A] | Same [A] | n/a | Active upstream (commits on 2026-11-10) [F] | Code and MJCF Apache-2.0; **meshes CC BY-NC-SA 4.0** [F] | Non-commercial meshes; model variants differ in collisions | **Yes** for research and hackathon | Own geometry or another robot for commercial use | M-01 |
| Policies | `pollen-robotics/microduck-policies` on Hugging Face (`velstand.onnx` etc.), 61-D observation, 14-D action, 50 Hz [S] | Download + ONNX Runtime | Same | n/a | Published by robot authors | Tagged apache-2.0; empty model card [S] | Provenance thin; trained on a specific model variant | **Yes** | Train later (M-18) | M-01 |
| Upstream inference script | `scripts/infer_policy.py` | Runs on Linux as written [A]; imports `termios`, `tty` [F] | **Will not import on native Windows** (Unix-only modules) — inferred from the imports [F] | n/a | Reference only | Apache-2.0 [F] | Not portable | Use as **reference oracle on Linux**; do not ship | Own thin adapter (planned) | M-01 |
| Actuator model | "BAM" library (git dependency, `Rhoban/bam`), used by upstream training and default inference [F] | Unknown whether it installs without the training stack [A] | Unknown | n/a | Research library | **Not checked** | Without it the policy runs on actuators it was not trained with (upstream's own warning) [F] | Test in M-01 | Native actuators with behaviour labelled and quantified; or reimplementation if licence allows | M-01 |
| Training stack | `mjlab` 1.3.0 + MuJoCo Warp + PyTorch 2.9.1 (upstream pins) [F] | Needs NVIDIA GPU for training per upstream [F]; CPU mode described upstream as debugging only [F, unmerged branch] | `mjlab` docs: Windows via WSL for evaluation; "some workflows are not guaranteed to be stable" [F]; an unmerged upstream branch addresses Windows CUDA [F] | n/a | Active | Apache-2.0 (+ BSD-3 parts) [F] | No GPU here; multi-gigabyte install; native Windows unproven | **Deferred** (ADR-0011) | Linux GPU machine; export for external training | M-17 |
| XR client | WebXR + Three.js in Quest Browser | Develops in any desktop browser | Same | `immersive-vr`, hands (25 joints), controllers, `immersive-ar` documented [O] | Browser at v154 [O] | Three.js MIT [A] | Hand rate ~30 Hz, no confidence value [O] | **Yes** (ADR-0002) | Native client | M-02 |
| XR emulation | IWER (Meta's WebXR emulation runtime), Quest 3 preset, hands and controllers [O] | Runs in desktop browser | Same | n/a | v2.8 [O] | MIT [O] | Emulated input is not device behaviour | Yes, for development only, labelled | Plain desktop viewer | M-02 |
| Native XR client | Unity + Meta XR SDK | Editor lists NVIDIA/AMD GPUs only [O]; Meta lists Windows/macOS hosts only [O]; simulator and Link not on Linux [O]; ~14 GiB [C] | Supported | Full device API | High | Proprietary terms | **Cannot be built on this machine** | No (now) | — | — |
| Native XR client, lighter | Godot + OpenXR vendors plugin | Deploys to Quest with Android SDK + JDK [O]; Linux editor [A] | Supported [A] | Hand tracking and passthrough settings exist [C] | Medium | MIT [A] | APK loop; less tooling | Preferred native fallback to evaluate if WebXR proves inadequate | Unity on another machine | only if triggered |
| Host ↔ headset link | WebSocket over `adb reverse` (USB) | `adb` present; workflow documented by Meta [O] | `adb` available for Windows [A] | Quest Browser | High | — | Cable; developer mode required | **Yes** (default) | Wi-Fi TLS | M-02 |
| Host ↔ headset link | WebSocket over Wi-Fi with self-signed TLS | OK [A] | Needs firewall rule [A] | Certificate warning accepted once; documented by Meta [O] | Medium | — | Jitter; certificate friction | Optional | USB | M-02 |
| Speech recognition | Browser Web Speech API | — | — | Reported not working in Quest Browser [C] | — | — | Unavailable | **No** | Host-side | — |
| Speech recognition | Host-side, small CPU model fed by headset microphone audio | Feasibility and accuracy on this CPU unmeasured [A]; model files need disk | Same | Microphone via `getUserMedia` [A] | Medium | Model-dependent | Slow or inaccurate on CPU | Planned for M-08 | Typed input | M-08 |
| Language model, local | Small open-weights model on CPU | No GPU; little disk; unmeasured [A] | RTX 4070 would help; VRAM limits unmeasured [A] | n/a | — | Model-dependent | Too slow or too weak | Optional (ADR-0007) | Template author (default) | M-08 |
| Language model, remote | Hosted API with schema-constrained output | Works wherever there is network | Same | n/a | High | Provider terms | Conflicts with "no required cloud" if made mandatory | **Optional, off by default, owner approval** | Template author | M-08 |
| Passthrough camera frames | `getUserMedia` headset-camera permission, about 1280×960 [C]; WebXR raw camera access rejected [C] | n/a | n/a | Lower resolution than native API (up to 1728×1728 at 60 Hz [O]) | Changing | — | May be inadequate for object tracking | Research in M-16 | Native client | M-16 |
| Image segmentation | Local model | No GPU; infeasible or very slow here [A] | Possible on RTX 4070 [A] | n/a | — | Model terms vary | Compute | Deferred to M-15 | Owner-approved remote service | M-15 |
| Spec tooling | Markdown + JSON Schema + in-repo validators | Runs (validators exist) | Standard library + `jsonschema`; expected to run [A] | n/a | — | — | — | **Yes** (ADR-0009) | — | M-00, M-10 |
| Spec tooling | NotarAI / SpecSync | Rust binaries [S] | NotarAI lists a Windows binary; SpecSync statements conflict [S] | n/a | Small projects | Apache-2.0 / MIT [S] | Second source of truth | Not now | — | after M-07 |

## 3. Python version window

| Package | Requires | Source |
|---|---|---|
| Upstream Microduck project | Python ≥ 3.12, < 3.13 | Upstream `pyproject.toml` [F] |
| MuJoCo 4.0.0 | ≥ 3.11 | Package index [O] |
| ONNX Runtime 1.31.1 | ≥ 3.11 | Package index [O] |

**Chosen: Python 3.12**, present on the development host.

## 4. Disk budget for the current host (estimates, to be measured in M-01)

| Item | Expected size | Basis |
|---|---|---|
| Python environment: mujoco + onnxruntime + numpy + test tools | Hundreds of megabytes | [A] |
| Upstream model directory (38 STL meshes + XML) | Tens of megabytes (a partial clone during research took 14 MB without meshes) | [A] |
| Policies (about 10 files × 0.8 MB) | About 8 MB | [S] |
| Client `node_modules` | Hundreds of megabytes | [A] |
| Run data | Grows; pruned by policy | — |
| **Not installed:** upstream training stack (PyTorch + CUDA libraries; one library alone is 594 MB [F]) | Multi-gigabyte | [F] |

If M-01 measures a total that leaves less than a safe margin, freeing disk space becomes a prerequisite for M-02 onward.

## 5. Windows verification plan (M-10; replaces "Windows compatibility validation plan")

Performed on the real Windows machine, in PowerShell, without WSL, when that machine is available. Each step records the exact command, output and versions in an evidence file.

1. Record Windows version, PowerShell version, CPU, GPU and driver, free disk.
2. Install `uv`; create the environment from the committed lock file with the same command used on Linux.
3. Run both repository validators.
4. Fetch assets with the same command; confirm digests equal the manifests.
5. Run the deterministic test suite.
6. Run the nominal-sanity and force-sweep suites; compare outcomes and trajectories with the Linux runs; **measure the cross-platform tolerance** and write it into `specs/evaluation` (NFR-EVL-05).
7. Start the server; connect the headset over USB (`adb`) and over Wi-Fi (firewall rule, local certificate); repeat the device record sheet.
8. Confirm no step required WSL, a Linux container or a cloud service.
9. Separately and optionally (M-17): attempt the upstream training stack natively with the RTX 4070 and record the result, whatever it is.

Until these steps are done, every Windows statement in this repository is `UNVERIFIED`.

## 6. Facts still to be read directly (not through a summariser) in M-01

- Licence text and file list of the policy repository.
- Licence of the actuator-model library.
- Licence files of MuJoCo, ONNX Runtime, Three.js and any emulator library at the pinned versions.
- Which model variant each policy was trained on.
