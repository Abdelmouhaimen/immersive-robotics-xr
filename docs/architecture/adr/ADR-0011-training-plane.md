# ADR-0011 — Reinforcement learning: deferred, decoupled, and gated on hardware that is not present

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval.
- **Date:** 2026-11-11
- **Resolves:** ARCH-008. **Covers:** ROB-10, ROB-11, ROB-12, ROB-13. **Consistent with:** DEC-005 (training can wait).

## Facts as of 2026-11-11 (read from upstream files; nothing run)

- The Microduck training repository states it **requires a CUDA GPU**; training runs through MuJoCo Warp via `mjlab`. Its only documented no-GPU route is a hosted job service.
- `mjlab` documents: training on Linux + NVIDIA GPU; evaluation on Linux, macOS or "Windows (WSL)"; on Windows "some workflows are not guaranteed to be stable". A CPU device setting exists.
- An unmerged upstream branch describes CPU execution as "a development/debugging path, not a training path". Another unmerged branch concerns Windows CUDA support.
- The training dependency set (PyTorch with CUDA libraries, Warp) is several gigabytes; the development machine has 5.7 GiB free and no NVIDIA GPU.

**Conclusion:** training cannot run on the current machine, and native-Windows training on the RTX 4070 is unproven upstream and here. Neither is assumed.

## Decision

1. **No training before M-17.** Milestones M-01 to M-16 use upstream pre-trained policies, always labelled `upstream_pretrained`. Nothing in the product may say "trained", "learned" or "improved" about them.
2. **Design the contracts now** so that evaluation work done early is usable later: `PolicyArtifact` (with lineage), `TrainingJob`, locked evaluation suites with roles (`target`, `regression`, `held_out`, `nominal_sanity`), and the promotion record. These are specified in `specs/rl-training/` and `specs/evaluation/`.
3. **Training is a separate plane.** It is a separate process, environment and dependency group that consumes scenario digests and a parent policy and produces a new policy file plus a `TrainingJob` record. The interactive host never imports training code.
4. **M-17 is a feasibility spike with three candidate compute paths, tested in this order when the hardware exists:**

| Path | What must be shown | Status |
|---|---|---|
| Native Windows + RTX 4070 | Upstream stack installs without WSL, a short run produces a changing checkpoint, measured throughput and memory use | `UNVERIFIED`; upstream signals mixed |
| Linux + NVIDIA GPU (any machine the owner can use) | Same | `UNVERIFIED`; this is upstream's documented configuration |
| CPU-only on the development machine | Same, with far fewer parallel environments | `UNVERIFIED`; upstream calls it a debugging path; expected to be too slow, to be measured not assumed |

   A hosted training service is a fourth option that conflicts with DEC-008 and is used only if the owner explicitly approves it.
5. **A fallback that keeps the project honest if no path works:** the product stays an evaluation tool, and the "improve" step is offered as an export of the failure set in the format the upstream training tools consume, for the user to run wherever they have a GPU. That is described as export, not as training.
6. **Promotion rule (M-18), fixed now:** a candidate policy is offered for promotion only if, on suites frozen before training began, with seeds paired to the baseline:
   - it is better on the target suite,
   - it is not worse on the regression suite beyond a pre-stated margin,
   - it is not worse on the held-out suite, none of whose scenarios were used in training (checked by digest),
   - nominal walking still passes,
   and a human records the decision. Thresholds and trial counts are set in M-11 from measured variance, not guessed here.

## Why decouple

- GPU contention: interactive rendering, simulation and training on one consumer GPU compete; separating them lets training run when the headset is idle or on another machine.
- Dependency weight and platform risk stay out of the interactive path.
- It makes the claim structure enforceable: "trained here" exists only where a `TrainingJob` record does.

## Consequences

- The hackathon demonstration path does not include retraining. It demonstrates evaluation, embodied testing and evidence. If a GPU becomes available before the event, M-17 can be pulled forward; the plan does not depend on it.
- Comparison of two existing upstream policies (for example a walking and a stand-and-walk policy) is available from M-11 and must be described as comparing two pre-trained policies.

## Verification

M-17 exit evidence: install log, hardware description, measured environment steps per second, a checkpoint whose digest differs from its parent, and a statement of which path worked or that none did.

## Amendment 2026-11-22 (DEC-019)

Two new facts change the order, not the principles: (1) the robot's authors publish the **full training checkpoint** of the walking policy (`pollen-robotics/microduck-training`, bundle `velstand/0045i2si_2749`: actor, critic, normalisers, optimiser, curriculum state; Apache-2.0 code), with a documented warm-start command; (2) `mjlab` documents a CPU device mode. M-17 therefore tries the **CPU path first** on the development machine, warm-starting from that checkpoint, and measures throughput before anything is promised. The rules stand: no training claim without a `TrainingJob` record and a changed checkpoint; promotion through frozen suites and a human decision. Disk is the practical blocker (the training stack is estimated at 1–1.5 GB). The checkpoint matches an **older** `velstand.onnx` (revision `665ae4eb`, `sha256:2fc7f8ee…`), not the current one.
