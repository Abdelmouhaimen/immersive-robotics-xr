"""Convert Unitree's pre-trained G1 policy (TorchScript LSTM) to ONNX with explicit LSTM state, once, offline (M-21).

Same command on Linux and Windows (needs the training environment, which has a CPU PyTorch build):

    uv run python scripts/convert_g1_policy.py

Reads assets/upstream/unitree_rl_gym@276801e/.../deploy/pre_train/g1/motion.pt (digest checked), writes
assets/upstream/converted/g1_motion@276801e.onnx, then checks the ONNX model against the original over 60 consecutive
steps (both start from zero state; max |diff| must stay below 1e-4) before keeping it.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / "assets" / "upstream"
SRC = UP / "unitree_rl_gym@276801e" / "unitree_rl_gym-276801e46c5d433564f24658bac64f254b7d2d4b" / "deploy" / "pre_train" / "g1" / "motion.pt"
SRC_SHA = "cf668f75b90d1abf73d2b87612a6e76bccc61ff7e083b63582d3f6aaa3c1759d"
DST = UP / "converted" / "g1_motion@276801e.onnx"

INNER = r'''
import sys, hashlib, torch, numpy as np, onnxruntime as ort
src, dst = sys.argv[1], sys.argv[2]
m = torch.jit.load(src, map_location="cpu").eval()

class Stateless(torch.nn.Module):
    def __init__(self, sd):
        super().__init__()
        self.mem = torch.nn.LSTM(47, 64, num_layers=1)
        self.actor = torch.nn.Sequential(torch.nn.Linear(64, 32), torch.nn.ELU(), torch.nn.Linear(32, 12))
        self.mem.load_state_dict({k[len("memory."):]: v for k, v in sd.items() if k.startswith("memory.")})
        self.actor.load_state_dict({k[len("actor."):]: v for k, v in sd.items() if k.startswith("actor.")})
    def forward(self, obs, h, c):
        out, (h2, c2) = self.mem(obs.unsqueeze(0), (h, c))
        return self.actor(out.squeeze(0)), h2, c2

w = Stateless(m.state_dict()).eval()
z = torch.zeros(1, 1, 64)
torch.onnx.export(w, (torch.zeros(1, 47), z, z), dst, input_names=["obs", "h", "c"], output_names=["actions", "h_out", "c_out"], opset_version=17, dynamo=False)
s = ort.InferenceSession(dst, providers=["CPUExecutionProvider"])
m.hidden_state.zero_(); m.cell_state.zero_()
h = c = np.zeros((1, 1, 64), np.float32)
rng = np.random.default_rng(0)
worst = 0.0
for k in range(60):
    x = rng.normal(size=(1, 47)).astype(np.float32)
    with torch.no_grad():
        a = m(torch.from_numpy(x)).numpy()
    b, h, c = s.run(None, {"obs": x, "h": h, "c": c})
    worst = max(worst, float(np.abs(a - b).max()))
print("max |diff| over 60 consecutive steps:", worst)
sys.exit(0 if worst < 1e-4 else 3)
'''


def main() -> int:
    import hashlib
    if not SRC.is_file():
        sys.exit("G1 policy not fetched: uv run python scripts/fetch_assets.py --robots")
    if hashlib.sha256(SRC.read_bytes()).hexdigest() != SRC_SHA:
        sys.exit("motion.pt digest does not match the pinned value; refusing to convert")
    py = UP / "train" / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.is_file():
        sys.exit("needs the training environment (CPU PyTorch): uv run python scripts/setup_training.py")
    DST.parent.mkdir(parents=True, exist_ok=True)
    tmp = DST.with_suffix(".tmp.onnx")
    r = subprocess.run([str(py), "-I", "-c", INNER, str(SRC), str(tmp)], text=True, capture_output=True)
    print(r.stdout.strip())
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        print(r.stderr[-2000:], file=sys.stderr)
        return 1
    tmp.replace(DST)
    print(f"wrote {DST.relative_to(ROOT)}; regenerate manifests with `uv run irsp assets manifest`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
