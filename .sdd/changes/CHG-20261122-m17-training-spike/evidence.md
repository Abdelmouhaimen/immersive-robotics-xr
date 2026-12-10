# CHG-20261122 M-17 feasibility spike: CPU PPO fine-tune of Microduck VelStand

All results: TESTED_ON_LINUX (Ubuntu 24.04, Intel Core Ultra 5 225U, 14 threads, 30 GB RAM, no NVIDIA GPU). Nothing here was tested on Windows or Quest. Work dir: `assets/upstream/train/` (git-ignored). Experiment tracking disabled (`WANDB_MODE=disabled`), no keys used.

## Verdict: GO (as a slow, small-batch CPU path), with caveats
A genuine PPO(+upstream BC-anchor) warm-started continuation of `Mjlab-VelStand-Rough-Backlash-MicroDuck` from `model_2749.pt` runs on this CPU using upstream's own stack, produces new checkpoints, and exports to a valid ONNX `obs[1,61] -> actions[1,14]`. Throughput is ~50-57 env-steps/s (about 1/1800 of an upstream iteration per second), so only small experiments are practical; a full upstream-scale run is not (see extrapolation). Whether a few CPU iterations improve robustness is NOT measured here (no evaluation was done).

## Setup (a, b)
- Code: `git clone --filter=blob:none https://github.com/pollen-robotics/microduck_rl` -> checkout `3750776761ecfaa5671b36972087cafba45b8527`. Bundle `uncommitted.diff` from HF (rev 64d28ce0) contains only headers ("git status: clean", empty diff): nothing to apply. `git apply` reported "No valid patches"; working tree clean. The `feat/cpu-device-support` branch was NOT needed (it diverges from this commit; not used).
- Env: `uv venv --python 3.12 venv`; torch from CPU index; all other packages installed from `uv export --frozen --no-hashes` of upstream uv.lock with `nvidia-*`, `triton`, `torch`, `torchvision` lines removed; project installed `--no-deps -e`.
  - `uv pip install --python venv/bin/python torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cpu`
  - `uv pip install --python venv/bin/python -r reqs_cpu.txt` ; `uv pip install --python venv/bin/python --no-deps -e microduck_rl`
- Versions observed: torch 2.9.1+cpu (cuda available False), warp-lang 1.12.0 (devices: `cpu` only; "CUDA driver not available"), mujoco 3.10.0, mujoco-warp 3.8.1, mjlab 1.3.0, rsl-rl-lib 5.0.1, onnxruntime 1.24.4, better-actuator-models 1.0.1 (bam @ 62bd8ce from lock).
- Deviations from upstream pins: torch is `2.9.1+cpu` (same version, CPU build) instead of the PyPI CUDA wheel; nvidia-*/triton omitted; torchvision 0.24.1+cpu. Everything else per lock.
- Disk: venv 2.0 GB, uv-cache 215 MB, total train/ about 2.4 GB (free disk 49 GB after).
- Teachers (needed by the task's BC config; upstream fetches via wandb API): downloaded via huggingface_hub from pollen-robotics/microduck-training@64d28ce0: `teachers/bundles/microduck_stand/69u48n8l_9750/model_9750.pt` (sha256 12bfcfdd...302fe), `teachers/bundles/velocity2/441tzs6d_3750/model_3750.pt` (sha256 702c01bd...8209). Their sha256 were not compared to bundle.json values (not checked).

## Entry point and the two CPU workarounds (c)
Upstream CLI: `train <TASK> ...` (mjlab's train; `CUDA_VISIBLE_DEVICES=""` => device=cpu, log line `[INFO] Training with: device=cpu`). Needed knobs: `--env.scene.num-envs N`, `--agent.max-iterations N`, `--agent.resume True --agent.load-run <dir> --agent.load-checkpoint model_XXXX.pt` (local resume; path is `logs/rsl_rl/velstand/<dir>/`, relative to cwd), `--agent.run-name`, `MICRODUCK_WARM_START=1` (restarts curricula and iteration counter after load; confirmed by log "Patch 5: WARM START ... common_step_counter -> 0, iteration -> 0").
Two blockers hit on stock code, worked around WITHOUT editing upstream source via a launcher `assets/upstream/train/spike_train.py` (and `spike_export.py` for export):
1. BC teacher checkpoints are resolved through the wandb API (`distill._resolve_checkpoint`) and `bc_cfg` is a dict not reachable from the CLI. Launcher monkeypatches that function to return the local teacher files. (Without it: needs a wandb login/network.)
2. `runner.load()` calls `torch.load` without map_location, so the CUDA-saved checkpoint fails on CPU: `RuntimeError: Attempting to deserialize object on a CUDA device but torch.cuda.is_available() is False` (stock failure, observed). Launcher patches `torch.load` to default `map_location='cpu'`.
Both are small and could be upstreamed; the feat/cpu-device-support branch was not evaluated for them.
- First run pays about 3.5 min one-time Warp CPU kernel compilation (cache in `train/warp-cache`, `WARP_CACHE_PATH`); later runs start in ~15-30 s.

## Training commands (copy-paste; scripts in `assets/upstream/train/`)
`run_env.sh` sets: `WANDB_MODE=disabled CUDA_VISIBLE_DEVICES="" WARP_CACHE_PATH=$T/warp-cache MICRODUCK_WARM_START=1 HF_HOME=$T/hf-cache SPIKE_EXPERT_CKPT=...69u48n8l_9750/model_9750.pt SPIKE_ANCHOR_CKPT=...441tzs6d_3750/model_3750.pt`. Parent checkpoint placed (copy, sha256 verified 2c185f1e...aa6b) at `microduck_rl/logs/rsl_rl/velstand/parent_2749/model_2749.pt`.
```
. assets/upstream/train/run_env.sh; cd $T/microduck_rl
$T/venv/bin/python -I $T/spike_train.py Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --env.scene.num-envs 128 --agent.resume True --agent.load-run parent_2749 --agent.load-checkpoint model_2749.pt \
  --agent.max-iterations 3 --agent.run-name spike_e128 --video False
```
(`run_base.sh` = 16 envs x 2 it; `run_e128.sh` = 128 envs x 3 it; `run_fail.sh` = failure-targeted.) Log shows `[distill] expert BC ON ... walk anchor ON ... coef=1.0`; `expert_bc_anchor_frac = 1.0` (all frames upright, so the walk anchor BC term is active on every frame; fine-tuning is therefore pulled toward the old walk anchor teacher, an upstream design property to keep in mind).

## Measurements (c)
| run | envs | steps/iter (envs x 24) | s/iter | env steps/s | peak RSS |
|---|---|---|---|---|---|
| spike_base | 16 | 384 | 9.17, 7.56 | ~42-51 | 1.47 GB |
| spike_e128 | 128 | 3072 | 54.08, 54.67, 54.27 (collection ~52 s, learning ~2.3 s) | ~56.6 | 1.54 GB |
| spike_failtarget | 32 | 768 | 18.0, 22.2, 46.2 | 43 -> 17 | 1.46 GB |
CPU use ~240% of 1400%: simulation is effectively single-threaded in Warp CPU; throughput does not scale with env count (about 55 steps/s regardless). Failure-targeted iteration slowed as more envs were fallen/in contact (steps/s dropped to 17).
Checkpoints (rsl_rl saves model_0 and the last iteration): parent 2c185f1e...aa6b != spike_e128 model_2 `90c0e57d29b67db3989eca0bba0ed96394631d8a8e1bef2bfbb2ed156f301696` (differs, confirmed).

## Export (d)
```
. assets/upstream/train/run_env.sh; cd $T/microduck_rl
$T/venv/bin/python -I $T/spike_export.py Mjlab-VelStand-Rough-Backlash-MicroDuck \
  --checkpoint-file $T/out/spike_e128_model_2.pt --onnx-file $T/out/spike_e128.onnx --device cpu --num-envs 1
```
(stock `scripts/export.py` fails the same way: it builds the runner, which needs the wandb teacher download; spike_export.py = same `mjlab_microduck.export.main` plus the two patches.) onnxruntime check: input `obs [1,61]`, output `actions [1,14]`, finite outputs. On one random N(0,1) obs the output differs from parent `velstand.onnx` by max 0.56 (e128) / 0.27 (failtarget), i.e. weights changed; this random-input comparison says nothing about quality.
Artifacts in `assets/upstream/train/out/`:
- `spike_e128_model_2.pt` sha256 90c0e57d29b67db3989eca0bba0ed96394631d8a8e1bef2bfbb2ed156f301696
- `spike_e128.onnx` sha256 e7e11eacd3650907090e9c2ada87f9d13c247628309bfa2927a3039d16757151
- `spike_failtarget_model_2.pt` sha256 92f086ec9dbbbc7e3167593e77a1e6c001c6ee267f2acfafb78b57f581898d76
- `spike_failtarget.onnx` sha256 210294f74d018f0162e8ed450f76d2f96f677accd6cfec20fa2252d6e14ef58e
These are 3-iteration spike outputs, not evaluated policies; do not promote.

## Perturbation configuration (e)
Task = `make_microduck_velstand_env_cfg(rough=True)` + backlash. Relevant event terms (microduck_velocity_env_cfg.py / microduck_velstand_env_cfg.py):
- `push_robot`: `mjlab.envs.mdp.push_by_setting_velocity`, mode interval, `interval_range_s=(3.0,6.0)`, `velocity_range` x,y = (-0.3,0.3) m/s (VELOCITY_PUSH_RANGE). Not under a curriculum.
- `topple_push`: same function, interval (4.0,8.0) s, initial velocity_range x,y (-0.3,0.3). It IS curriculum-driven (`topple_push_range` -> `push_curriculum`, stages 0.3/0.6/0.9/1.2 m/s at 0/FELL_OVER_DISABLE_ITER/400/800 iterations x 24 steps) and the curriculum overwrites the event's velocity_range every step, so overriding the event param alone is clobbered. With MICRODUCK_WARM_START the curricula restart at step 0, so a short fine-tune stays in stage 0 (0.3 m/s) unless the stage values are overridden.
- `foot_friction`: startup `dr.geom_friction`, ranges (0.7,1.3) in the velocity cfg (shared across feet, op "abs").
Override syntax that WORKED (verified parsed and applied: env.yaml shows push_robot x=(-0.8,0.8); log shows `Curriculum/topple_push_range: 1.0`). Note tuples must be ONE quoted token `"(a,b)"`; space-separated values fail with "Unrecognized options":
```
--env.events.push-robot.params.velocity-range.x "(-0.8,0.8)" --env.events.push-robot.params.velocity-range.y "(-0.8,0.8)" \
--env.events.push-robot.interval-range-s "(1.0,2.0)" --env.events.topple-push.interval-range-s "(1.0,2.0)" \
--env.curriculum.topple-push-range.params.push-stages.0.velocity-range.x "(-1.0,1.0)" \
--env.curriculum.topple-push-range.params.push-stages.0.velocity-range.y "(-1.0,1.0)" \
--env.events.foot-friction.params.ranges "(0.3,0.6)"
```
Ran 3 iterations at 32 envs with these (full command in `run_fail.sh`). The foot-friction override was accepted by the parser; I did not separately inspect the applied friction values in the produced env.yaml (the grep showed only that the foot_friction term exists), so treat it as parsed, not verified applied. Whether this actually targets the failures seen in evaluation is untested.

## Extrapolation (f), linear from measured rates; no learning-quality claim
| iterations | 128 envs (54.3 s/it) | 16 envs (7.6 s/it; batch of only 384 steps) |
|---|---|---|
| 50 | 45 min | 6.3 min |
| 200 | 3.0 h | 25 min |
| 1000 | 15.1 h | 2.1 h |
Upstream real run = 4096 envs x 24 = 98,304 steps/iter; at ~56 steps/s that is ~29 min/iteration (1000 iterations ~ 20 days). So the CPU path gives about 3% of one upstream iteration's data per 54 s iteration. Curriculum schedules (stages at 400/800 iterations) are not reachable in a short CPU run. Failure-targeted iterations may run slower (17-43 steps/s observed).

## Blockers / needs human
- No hard blocker for a small spike. For anything beyond ~200 iterations a GPU (or HF Jobs, which needs owner approval per DEC rules) is realistic.
- Open decisions: (1) accept the two launcher patches (local teachers, torch.load map_location) or upstream them; (2) whether anchor-BC (coef 1.0 on all upright frames) is acceptable for failure-targeted fine-tuning, since it pulls toward the old walk teacher; (3) an evaluation harness is needed before any claim of improvement (M-17 gate; not part of this spike).
- Unchecked: teacher sha256 vs bundle.json; foot-friction override effect; policy quality of produced ONNX.
