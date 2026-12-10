# Evidence: M-21 more robots (Unitree G1 humanoid, Unitree Go2 quadruped), plug-in contract, observer view

```
Commands:    uv run pytest -q tests/unit/test_robots.py tests/unit/test_multi_robot.py tests/unit/test_observer.py
                                                     (12 + 11 + 1 = 24 passed)
             uv run pytest -q                        (120 passed, whole suite, 2026-12-01)
             uv run python scripts/convert_g1_policy.py   (G1 TorchScript -> ONNX; check run by the script itself)
             walking measurements on this PC          (figures below, from the build session, not re-run for this note)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U, no GPU; Python 3.12; mujoco 3.10.0
Date:        2026-12-01
Decision:    DEC-025 (owner, 2026-12-01): M-21 is no longer deferred.
Labels:      TESTED_ON_LINUX (simulation, policies, host logic, observer socket). NOT RUN on the Quest. NOT RUN on Windows.
             Forces on both new robots ESTIMATED (same method as ADR-0005). No Nemesis weights or code were used (no licence).
```

## What exists

| Piece | Where |
|---|---|
| Generic legged-robot module (spec dataclass + runtime) that G1 and Go2 instantiate | `host/irsp/robots/legged.py` (`LeggedSpec`, `LeggedRobot`) |
| Unitree G1 humanoid, 12 leg joints | `host/irsp/robots/g1.py` |
| Unitree Go2 quadruped | `host/irsp/robots/go2.py` |
| Registry: robot id -> module; robot of a policy from its manifest; `available()` lists robots whose files are fetched | `host/irsp/robots/registry.py` (`microduck`, `unitree_g1`, `unitree_go2`) |
| Per-robot live-bench contact mappings | `floor-push-g1@1.0.0`, `floor-push-go2@1.0.0` (`host/irsp/interaction/floor_push_*.contact-mapping.json`) |
| Floor staging in VR: robot on the real floor, pads on a hand-height console | `client/src/xr.ts` (`viewer.stage.kind === "floor"`) |
| Robot picker in the web lab top bar, filled from `/api/robots`; per-robot desktop camera framing | `client/src/main.ts` |
| Observer view `?observe=1[&session=<id>]`: newest live session, read-only, 10 Hz | `host/irsp/server/sandbox.py` (`observe`), `client/src/observer.ts` |
| Converter: G1 stateful LSTM (TorchScript) -> ONNX with explicit h/c state | `scripts/convert_g1_policy.py` |
| Fetch of all three robots at pinned revisions | `scripts/fetch_assets.py` (`--robots` for G1 and Go2; Microduck is fetched by default) |
| Plug-in guide and candidate survey | `docs/architecture/ROBOT_PLUGIN_GUIDE.md`, `docs/references/ROBOT_POLICY_CANDIDATES.md` |

### Sources and licences (nothing third-party is committed)

| Item | Source | Licence | Archive sha256 |
|---|---|---|---|
| G1 model + pre-trained policy `motion.pt` | unitreerobotics/unitree_rl_gym @ 276801e | BSD-3-Clause | `545ead52777901578fb645be4eba9dbe51b46dedb67f12545f6fa98f4cbf8d1e` |
| Go2 policies (`go2_helpforce_v2` default, `go2_helpforce_v1`, `go2_standard_reward`) | Helpforce-AI/policy-crosscheck @ d871bd3 | Apache-2.0 | `238f25b3cda5f225ebb4a5965fc03cddf0140dcee59694c634d34df878289e9f` (one archive with the model) |
| Go2 model | MuJoCo Menagerie | BSD-3-Clause | (same archive) |
| Microduck model (now fetched, was a local checkout) | pollen-robotics/microduck_rl @ 0daab160d3fb1c2cbaba16a4a19052f36709dd9e | Apache-2.0 code/MJCF; STL meshes CC BY-NC-SA 4.0 | `121e6f36f143fb69323095600f1d23b74bcd36ffca374f6ad9464640dda095ed` |
| G1 `motion.pt` | (inside the G1 archive) | BSD-3-Clause | `cf668f75b90d1abf73d2b87612a6e76bccc61ff7e083b63582d3f6aaa3c1759d` |
| G1 ONNX produced by the converter | derived file, not committed | BSD-3-Clause (derivative) | `1eb3cae318299de84eeaf7b18c634d5dae4e840bb8533b8d2ca63d63d0bd4c93` |

The 118 Microduck model files from the new archive were compared byte for byte with the checkout used since M-01 and are identical. Before this change a fresh clone had no Microduck model.

## Observed

- **Contract tests** (`tests/unit/test_robots.py`, parametrised over the three robots): manifest and interface; stands, walks and is deterministic; scenarios run and out-of-bounds values are rejected; the live bench with identity proxies replays bit for bit and the push ceiling holds.
- **Multi-robot behaviour** (`tests/unit/test_multi_robot.py`): the offline author drafts for the chosen robot; disturbance size scales with each robot's own limits; photo reading builds a scenario for the robot; compare, suites and promotion refuse policies of another robot; `robot_info` lists each robot's own policies; control-panel ranges come from each robot's own limits.
- **Observer** (`tests/unit/test_observer.py`): an observer sees state and cannot act; the host refuses every observer message except time sync.
- **G1 policy conversion:** the ONNX model matches the TorchScript within 2.9e-6 over 60 consecutive steps (the script requires below 1e-4).
- **Walking, measured on this PC (MuJoCo 3.10, CPU):**

| Robot | Command | Distance in 10 s | Body height | Speed vs real time |
|---|---|---|---|---|
| G1 (pre-trained `motion.pt`) | 0.5 m/s | 4.58-4.59 m | pelvis about 0.77 m | about 14x |
| Go2 (`go2_helpforce_v2`) | forward | 4.97 m | base about 0.33 m | about 26x |

- **Guards:** compare and suites refuse mixed robots; only Microduck policies can be made live (retraining and promotion stay Microduck-only).
- **Robot-aware tools:** offline and OpenAI author, autopilot, matched challenge, context audit, photo-to-scenario (`authors/places.py`), disturbance sizing (`adversary/common.py`), panel driver ranges (`connectors.drivers_for`), live command range. Policy lists are derived from the robot modules (`policies.upstream_ids`, `POLICY_IDS`).

## Requirements

| Requirement | Status |
|---|---|
| REQ-RBT-015 (second robot through the adapter contract) | IMPLEMENTED for two robots; contract tests TESTED_ON_LINUX |
| DATA-11 observer (REQ-XRR-011) | IMPLEMENTED; TESTED_ON_LINUX (host socket). Phone over the LAN while someone is in the headset: NOT RUN (sheet section 6) |
| M-21 scope: plug-in documentation, extra observer | IMPLEMENTED (`ROBOT_PLUGIN_GUIDE.md`, observer) |
| G1 and Go2 in the headset (floor staging, console pads, pushing by hand) | IMPLEMENTED in the client, emulator not exercised for these robots; device NOT RUN (sheet section 6) |

## Not done, not claimed

- **No device test.** G1 and Go2 have not been seen or pushed in the Quest. Floor staging, console height and push feel are unverified.
- **No Windows test.** The ONNX conversion and the three robots are TESTED_ON_LINUX only.
- **Bounds profiles of G1 and Go2 are placeholders** (for example `max_external_force_n` 300 N for G1 in `g1.py`). They are not derived from margin scans; do not read them as measured limits.
- **Robustness of G1 and Go2 is not characterised.** Walking distance shows the policies run; push thresholds, recovery and failure modes have not been measured.
- **Only Microduck can be retrained or made a live policy.** CPU training for the others is out of scope.
- **Policies are third-party.** Their quality is as published; no claim about them beyond the walking figures above.

## Open findings

1. **G1 conversion needs the optional training environment** (CPU PyTorch): `uv run python scripts/setup_training.py` (about 2.4 GB), then `uv run python scripts/convert_g1_policy.py`. A fresh clone with `fetch_assets.py --robots` alone has no runnable G1 policy; the fetch prints a note.
2. **`irsp assets manifest` rewrites manifest timestamps**, so regenerating manifests changes files even when nothing upstream changed.
3. **`authors/places.py` robot heights and descriptions are hard-coded tables** (`height_m`, `ROBOT_WORDS`). The vision prompt now names the chosen robot (it said "25 cm tall" for every robot until a later fix the same day). Photo readings for the G1 and Go2 have not been run (needs a photo and the OpenAI key).
4. **Replay `within_tolerance` across platforms is weaker than REQ-EVL-005** (pre-existing; `host/irsp/evaluation/runs.py`; CLI exit code accepts it). Belongs to M-10.
5. **Same-day collection errors, explained.** A first run of three test files during the documentation pass hit collection errors because `host/irsp/config.py` briefly had a syntax error while it was being edited (the `utf-8-sig` change for Windows). The whole suite passed afterwards.
