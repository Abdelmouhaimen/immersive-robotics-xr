"""Run inside the TRAINING environment (not the host's). Calls upstream `train` unchanged, with two CPU-only
adaptations found in spike M-17: BC teacher checkpoints from local files (instead of the experiment-tracking API),
and torch.load defaulting to CPU for CUDA-saved checkpoints. Env: IRSP_EXPERT_CKPT, IRSP_ANCHOR_CKPT."""
import os
import sys
from pathlib import Path

import torch

_orig = torch.load


def _cpu_load(*a, **k):
    k["map_location"] = k.get("map_location") or "cpu"
    return _orig(*a, **k)


torch.load = _cpu_load
import mjlab_microduck  # noqa: E402,F401
from mjlab_microduck.tasks import distill  # noqa: E402

_MAP = {"": Path(os.environ["IRSP_EXPERT_CKPT"]), "anchor_": Path(os.environ["IRSP_ANCHOR_CKPT"])}
distill._resolve_checkpoint = lambda bc_cfg, prefix="": _MAP[prefix]

if sys.argv[1:2] == ["--export"]:
    sys.argv.pop(1)
    from mjlab_microduck.export import main
else:
    from mjlab.scripts.train import main
sys.exit(main())
