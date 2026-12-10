"""Set up the optional training environment for retraining (milestones M-17/M-18).

Same command on Linux and Windows (Windows: UNVERIFIED until M-10):

    uv run python scripts/setup_training.py            # set up; finished steps are skipped
    uv run python scripts/setup_training.py --check    # report what is present, change nothing

What it does, in assets/upstream/train/ (git-ignored; nothing here is ever committed):
  1. clones the robot authors' training code (pollen-robotics/microduck_rl, Apache-2.0) at a pinned commit;
  2. creates a separate Python 3.12 virtual environment (the training stack is kept out of the host's environment);
  3. installs the CPU build of PyTorch 2.9.1, then every other package at the versions in upstream's uv.lock
     (CUDA-only packages removed), then the upstream project itself without dependencies;
  4. downloads the two teacher checkpoints the task's behaviour-cloning terms need and places the public
     parent checkpoint (velstand/0045i2si_2749), all SHA-256 verified.

Needs git and uv on PATH, network access to github.com, pypi.org, download.pytorch.org and huggingface.co,
and about 3 GB of free disk (measured 2.4 GB on Linux). No GPU, account or API key is used.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_assets import DEST, TRAINING_ASSETS, TRAINING_REPO, fetch, sha256  # noqa: E402

T = DEST / "train"
REPO_URL = "https://github.com/pollen-robotics/microduck_rl"
COMMIT = "3750776761ecfaa5671b36972087cafba45b8527"
TORCH = ["torch==2.9.1", "torchvision==0.24.1"]
TORCH_INDEX = "https://download.pytorch.org/whl/cpu"
CUDA_ONLY = ("nvidia-", "triton", "torch==", "torchvision==")
NEED_FREE_GB = 3.0
TEACHERS = [  # (file in TRAINING_REPO, sha256)
    ("bundles/microduck_stand/69u48n8l_9750/model_9750.pt", "12bfcfddcdb4270e4cbbfb43554d0b14fbdad01263699cd97424e48e76b302fe"),
    ("bundles/velocity2/441tzs6d_3750/model_3750.pt", "702c01bd02aeda1d7869390342e00298193e7071d475f3776e0a6eedfc5c8209"),
]
PARENT_LOCAL = T / "microduck_rl" / "logs" / "rsl_rl" / "velstand" / "parent_2749" / "model_2749.pt"


def venv_python() -> Path:
    return T / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(cmd: list, cwd: Path | None = None, capture: bool = False) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "DEEPGRAM_API_KEY")}
    print("  $", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, text=True, capture_output=capture)
    if r.returncode != 0:
        raise SystemExit(f"command failed (exit {r.returncode}): {' '.join(str(c) for c in cmd)}\n{(r.stderr or '')[-2000:]}")
    return r.stdout if capture else ""


def head_commit() -> str | None:
    if not (T / "microduck_rl" / ".git").exists():
        return None
    r = subprocess.run(["git", "-C", str(T / "microduck_rl"), "rev-parse", "HEAD"], text=True, capture_output=True)
    return r.stdout.strip() if r.returncode == 0 else None


def torch_version() -> str | None:
    if not venv_python().is_file():
        return None
    r = subprocess.run([str(venv_python()), "-I", "-c", "import torch; print(torch.__version__)"], text=True, capture_output=True)
    return r.stdout.strip() if r.returncode == 0 else None


def stack_versions() -> str | None:
    code = ("import importlib.metadata as m; print(', '.join(f'{p} {m.version(p)}' for p in "
            "('torch', 'mjlab', 'rsl-rl-lib', 'mujoco', 'mujoco-warp', 'warp-lang', 'onnxruntime')))")
    if not venv_python().is_file():
        return None
    r = subprocess.run([str(venv_python()), "-I", "-c", code], text=True, capture_output=True)
    return r.stdout.strip() if r.returncode == 0 else None


def teacher_path(f: str) -> Path:
    return T / "teachers" / f


def status() -> dict:
    return {
        "code at pinned commit": head_commit() == COMMIT,
        "training venv": venv_python().is_file(),
        "torch (CPU build)": (torch_version() or "").startswith("2.9.1"),
        "training stack importable": stack_versions() is not None,
        "teacher checkpoints": all(teacher_path(f).is_file() and sha256(teacher_path(f)) == d for f, d in TEACHERS),
        "parent checkpoint": PARENT_LOCAL.is_file() and sha256(PARENT_LOCAL) == TRAINING_ASSETS[0][4],
    }


def setup() -> None:
    for tool in ("git", "uv"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is not on PATH")
    st = status()
    if not all(st.values()):
        free = shutil.disk_usage(DEST.parent if DEST.exists() else Path.cwd()).free / 2**30
        if not st["training venv"] and free < NEED_FREE_GB:
            raise SystemExit(f"only {free:.1f} GB free; the training environment needs about {NEED_FREE_GB} GB")
    T.mkdir(parents=True, exist_ok=True)

    print("[1/4] upstream training code")
    hc = head_commit()
    if hc is None:
        run(["git", "clone", "--filter=blob:none", REPO_URL, T / "microduck_rl"])
        run(["git", "-C", T / "microduck_rl", "checkout", "--detach", COMMIT])
    elif hc != COMMIT:
        raise SystemExit(f"{T / 'microduck_rl'} is at {hc}, not the pinned {COMMIT}; move it aside and re-run")
    dirty = run(["git", "-C", T / "microduck_rl", "status", "--porcelain", "--untracked-files=no"], capture=True)
    if dirty.strip():
        raise SystemExit("the upstream checkout has local modifications; this project never edits upstream code")

    print("[2/4] training virtual environment")
    if not venv_python().is_file():
        run(["uv", "venv", "--python", "3.12", T / "venv"])
    if not (torch_version() or "").startswith("2.9.1"):
        run(["uv", "pip", "install", "--python", venv_python(), *TORCH, "--index-url", TORCH_INDEX])
    lock = run(["uv", "export", "--frozen", "--no-hashes", "--no-emit-project"], cwd=T / "microduck_rl", capture=True)
    keep = [ln for ln in lock.splitlines() if not ln.strip().startswith(CUDA_ONLY)]
    (T / "reqs_cpu.txt").write_text("\n".join(keep) + "\n")
    run(["uv", "pip", "install", "--python", venv_python(), "-r", T / "reqs_cpu.txt"])
    run(["uv", "pip", "install", "--python", venv_python(), "--no-deps", "-e", T / "microduck_rl"])

    print("[3/4] teacher checkpoints")
    from huggingface_hub import hf_hub_download
    rev = TRAINING_ASSETS[0][1]
    for f, d in TEACHERS:
        dst = teacher_path(f)
        if dst.is_file() and sha256(dst) == d:
            print(f"  ok (cached) {f}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(hf_hub_download(repo_id=TRAINING_REPO, filename=f, revision=rev), dst)
        if sha256(dst) != d:
            dst.unlink()
            raise SystemExit(f"digest mismatch for {f}")
        print(f"  ok          {f}")

    print("[4/4] parent checkpoint")
    if not fetch(*TRAINING_ASSETS[0]):
        raise SystemExit("parent checkpoint could not be fetched and verified")
    PARENT_LOCAL.parent.mkdir(parents=True, exist_ok=True)
    if not (PARENT_LOCAL.is_file() and sha256(PARENT_LOCAL) == TRAINING_ASSETS[0][4]):
        shutil.copyfile(DEST / TRAINING_ASSETS[0][3], PARENT_LOCAL)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    args = ap.parse_args()
    if not args.check:
        setup()
    st = status()
    for k, v in st.items():
        print(f"{'ok ' if v else 'MISSING'}  {k}")
    print("versions:", stack_versions() or "-")
    print("training environment", "ready" if all(st.values()) else "incomplete", "in", T)
    return 0 if all(st.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
