# Evidence — M-18 failure-targeted retraining, 4-part promotion gate, human promotion

```
Commands:    uv run python scripts/fetch_assets.py --training && uv run python scripts/setup_training.py   (training env)
             uv run irsp serve;  POST /api/train {"spec": <side push 5 N x 0.2 s>, "iterations": 40, "num_envs": 128}
             (the job trains, exports ONNX, registers the candidate, then runs the gate)
Environment: Ubuntu 24.04, Intel Core Ultra 5 225U (14 threads), no GPU; host: Python 3.12.3, mujoco 3.10.0, onnxruntime 1.24.4;
             training venv: torch 2.9.1+cpu, mjlab 1.3.0, rsl-rl-lib 5.0.1, mujoco-warp 3.8.1, warp-lang 1.12.0;
             upstream pollen-robotics/microduck_rl @ 3750776761ecfaa5671b36972087cafba45b8527 (Apache-2.0), unmodified
Date:        2026-11-22/23
Label(s):    TESTED_ON_LINUX. Genuine PPO training (not checkpoint swapping or playback), at about 0.1 % of upstream scale.
             Every gate run is P4 (re-executed bit for bit).
```

## What exists

- **Training plane** (`host/irsp/training/`).
  - Upstream's own training stack runs as a subprocess in a separate virtual environment, on the CPU, with no provider keys in its environment.
  - It warm-starts from the public checkpoint `velstand/0045i2si_2749`, whose ONNX export is bit-identical to `velstand_665ae4eb` (the parent).
  - Two small launcher patches handle what upstream needs and we don't have: local teacher checkpoints instead of the wandb API, and CPU `map_location`.
  - Setup is one OS-neutral command, `scripts/setup_training.py`. It is idempotent, checks SHA-256 digests, refuses a modified upstream checkout, and has a `--check` mode.
- **Failure → training randomisation** (`retrain.overrides_for`). Only push and low-friction failures are mapped; other failure families are refused with a reason. Training on any scenario in the held-out suite is refused.
  - **Push mapping (revised during this work).** Upstream's walking push is ±0.3 m/s every 3–6 s. It was cut from ±0.5 because large, frequent kicks "train a permanently nervous fall-recovery gait", and a separate topple push trains falling and getting up.
  - The first mapping also set ±1.6 m/s every 1–2.5 s and overwrote the topple push, which is exactly what upstream warns against.
  - It now widens only the walking push, to the failure's velocity change (impulse ÷ 0.737 kg) capped at 1.2 m/s, upstream's topple maximum. The interval and the topple push are left alone. Test: `test_retrain_push_mapping_respects_upstream_recipe`.
- **Record and registration.** A TrainingJob record (schema-validated) holds the code revision, config digests, parent digest, held-out digest, compute, env steps and checkpoint digest.
  - The ONNX export goes through upstream's script, with an I/O check (61 → 14).
  - Training is refused if the checkpoint did not change.
  - The result is registered as `trained_here` with its lineage.
- **Gate** (`training/gate.py`). The criteria were fixed in code before any candidate existed, and all four use paired seeds:
  - (a) **fixes the failure**: on the target, 16 seeds (500–515), the candidate's knock-down rate is below the parent's and ≤ max(0.5, parent − 0.25). This is the Nemesis rule.
  - (b) **still walks**: 0 knock-downs on the nominal suite, and median progress ≥ 90 % of the parent's.
  - (c) **no regressions**: on the regression suite, the overall rate is ≤ parent + 3 points and not significantly worse (exact McNemar, α 0.05).
  - (d) **held-out not worse**: the held-out suite rate is ≤ parent + 3 points.
- **Reproducibility precondition** (added after this run, from the same evidence): the gate record now counts its re-executed runs, and the gate cannot pass unless all of them match bit for bit. For this run the count was checked afterwards from the run directories: 384/384 `bitwise_match`.
- **Promotion**: only a human click (`confirm=true`) can promote, and only if the gate passed. The live pointer and changelog are updated.

## Observed — candidate `ft-01a2056f`

Training: 40 iterations × 128 envs = 122,880 environment steps in 2,911 s wall time including start-up (≈ 42 env-steps/s). The logged iteration time was ≈ 80 s, against 54 s in the M-17 spike; more falls and contacts under the wider pushes is a plausible reason, not measured. Mean reward went from −1.61 at the first iteration to 11.92 at the last. Checkpoint `sha256:c596a44b…`; policy `sha256:dbea26a3…`. The gate took about 2 min: 384 runs (32 target + 32 nominal + 224 regression + 96 held-out), all re-executed bit-identically.

| Gate check | Candidate | Parent (velstand_665ae4eb) | Verdict |
|---|---|---|---|
| (a) target: 5 N × 0.2 s side push, 16 paired seeds | 88 % knocked down | 81 % | **FAIL** (needs < 81 % and ≤ 56 %); McNemar p = 1.0 |
| (b) nominal 20 s walk, 16 seeds | 0 knock-downs; median progress **1.77 m** | 0.85 m | PASS |
| (c) regression suite, 112 pairs | 58.9 % | 49.1 % | **FAIL**: 18 pairs where only the candidate fell vs 7 where only the parent fell, p = 0.043, **significantly worse** |
| (d) held-out suite, 48 pairs | 41.7 % | 47.9 % | PASS |

**The gate rejected the candidate, and it cannot be made live** (the UI shows "gate failed"; the API refuses promotion).
- Training at this scale did not make the robot resist the push it was trained on, and it made the regression suite significantly worse.
- The candidate walks about twice as far in the nominal test (it tracks the 0.2 m/s command better). That is a measured side effect, not a robustness gain.
- Nothing here supports a claim that CPU retraining improves robustness. Upstream trains for about 98 M environment steps on a GPU; this was 0.12 M.

Earlier candidate `ft-01a203e9` (2 iterations × 16 envs smoke test) also failed (a): 88 % vs 75 %. Its (c)/(d) PASS lines are **invalid**: they were computed before the suite-summary bug was fixed (see M-11 evidence).

Screenshot: `runs/demo/modes/retrain-gate.png` (git-ignored).

## Limits and next steps

- A useful retrain needs GPU-scale training (M-18 at real scale; ADR-0011). The CPU path proves the loop end to end, honestly gated.
- The gate compares the candidate with its **parent** (`velstand_665ae4eb`), not with the current live policy (`velstand`). The policies panel shows both, but a fifth, informational comparison against the live policy would help the human decide.
- Only push and friction failures are mapped to training randomisation.
