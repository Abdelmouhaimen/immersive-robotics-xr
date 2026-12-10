"""Fetch third-party robot assets at pinned revisions and verify their SHA-256 digests.

Same command on Linux and Windows:

    uv run python scripts/fetch_assets.py                 # policies needed for evaluation
    uv run python scripts/fetch_assets.py --training      # also the full training checkpoint (M-17)
    uv run python scripts/fetch_assets.py --robots        # also the Unitree G1 humanoid and Go2 quadruped (M-21)

Files land in assets/upstream/ (git-ignored; never committed - see ADR-0012). A file whose digest does
not match the pinned value is deleted and the script exits non-zero (REQ-RBT-001).

Pinned values were read from the Hugging Face repositories' git-LFS pointers and from the training
bundle's bundle.json on 2026-11-22.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets" / "upstream"

POLICY_REPO = "pollen-robotics/microduck-policies"        # licence: apache-2.0 (model card)
TRAINING_REPO = "pollen-robotics/microduck-training"      # rsl_rl checkpoints (Apache-2.0 code repo)

# (repo, revision, file in repo, local path under assets/upstream, sha256, size bytes, note)
ASSETS = [
    (POLICY_REPO, "236d1835b03ac7b45d962efbf2fe3a6940206112", "velstand.onnx",
     "policies/236d1835/velstand.onnx",
     "ce894d30b3343036d499bfac1102bdaa58d59a21c1b58401ecb70fb6a2f63e0a", 793705,
     "current default walk policy (manifest: run j4i6yoq2, checkpoint 1250)"),
    (POLICY_REPO, "236d1835b03ac7b45d962efbf2fe3a6940206112", "alpha_walking.onnx",
     "policies/236d1835/alpha_walking.onnx",
     "e36332d383997d51401897734cd3e79cf5038406feddb18b4d57ecfb141daa6c", 793705,
     "earlier walking policy (bundle velocity2/441tzs6d_3750)"),
    (POLICY_REPO, "236d1835b03ac7b45d962efbf2fe3a6940206112", "manifest.json",
     "policies/236d1835/manifest.json", None, None, "policy-set manifest (small text, digest recorded on fetch)"),
    (POLICY_REPO, "665ae4eb20bfe13bca1ef4ea6d4bb6b4a096e448", "velstand.onnx",
     "policies/665ae4eb/velstand.onnx",
     "2fc7f8ee6acd7d0d3f66a99927b5d5a56589aeed02ec714de329b252d5ccf492", None,
     "velstand export verified bit-exact against training bundle velstand/0045i2si_2749"),
]
TRAINING_ASSETS = [
    (TRAINING_REPO, "64d28ce092253c509b51031ec7ccb53790a00d0d", "bundles/velstand/0045i2si_2749/model_2749.pt",
     "training/velstand_0045i2si_2749/model_2749.pt",
     "2c185f1e6982a0a43d41403239bc0c5b0a9d654e4840d25572200c16abe2aa6b", 4843445,
     "full rsl_rl checkpoint (actor, critic, normalisers, optimiser) for warm-start fine-tuning"),
    (TRAINING_REPO, "64d28ce092253c509b51031ec7ccb53790a00d0d", "bundles/velstand/0045i2si_2749/bundle.json",
     "training/velstand_0045i2si_2749/bundle.json", None, None, "bundle provenance"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(repo, revision, filename, local, digest, size, note) -> bool:
    from huggingface_hub import hf_hub_download

    target = DEST / local
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and digest and sha256(target) == digest:
        print(f"ok (cached)  {local}")
        return True
    cached = Path(hf_hub_download(repo_id=repo, filename=filename, revision=revision))
    shutil.copyfile(cached, target)
    got = sha256(target)
    if digest and got != digest:
        target.unlink()
        print(f"FAIL digest  {local}: expected {digest[:16]}..., got {got[:16]}...", file=sys.stderr)
        return False
    if size and target.stat().st_size != size:
        target.unlink()
        print(f"FAIL size    {local}: expected {size}, got {target.stat().st_size}", file=sys.stderr)
        return False
    print(f"ok           {local}  sha256:{got[:16]}...  ({note})")
    return True


# The Microduck model (MJCF + meshes) at the M-01 revision, always fetched. Until 2026-12-01 it came from a manual
# git checkout; the archive's 118 model files were checked byte-identical to that checkout. Meshes CC BY-NC-SA 4.0.
MODEL_ARCHIVES = [
    ("pollen-robotics/microduck_rl", "0daab160d3fb1c2cbaba16a4a19052f36709dd9e", "microduck_rl",
     "121e6f36f143fb69323095600f1d23b74bcd36ffca374f6ad9464640dda095ed", "Microduck model: MJCF Apache-2.0, meshes CC BY-NC-SA 4.0", True),
]

# M-21 robots: whole repository archives at pinned commits (sha256 of the archive recorded on 2026-12-01)
ROBOT_ARCHIVES = [
    ("unitreerobotics/unitree_rl_gym", "276801e46c5d433564f24658bac64f254b7d2d4b", "unitree_rl_gym@276801e",
     "545ead52777901578fb645be4eba9dbe51b46dedb67f12545f6fa98f4cbf8d1e", "Unitree G1 model + pre-trained policy, BSD-3-Clause"),
    ("Helpforce-AI/policy-crosscheck", "d871bd3f11ef87ac963a8e4c51afa36c1d635d16", "policy-crosscheck@d871bd3",
     "238f25b3cda5f225ebb4a5965fc03cddf0140dcee59694c634d34df878289e9f", "Go2 policies Apache-2.0; Go2 model BSD-3-Clause (Menagerie)"),
]


def fetch_archive(repo, revision, folder, digest, note, strip_top=False) -> bool:
    """strip_top: drop the archive's top folder (repo-revision/) so files land directly in assets/upstream/<folder>."""
    import copy
    import tarfile
    import urllib.request
    dest = DEST / folder
    if dest.is_dir() and any(dest.iterdir()):
        print(f"ok (cached)  {folder}")
        return True
    DEST.mkdir(parents=True, exist_ok=True)          # a fresh clone has no assets/upstream/ yet
    tgz = DEST / f"{folder}.tar.gz"
    if not (tgz.is_file() and sha256(tgz) == digest):
        url = f"https://codeload.github.com/{repo}/tar.gz/{revision}"
        req = urllib.request.Request(url, headers={"User-Agent": "irsp-fetch-assets"})
        with urllib.request.urlopen(req, timeout=300) as r:
            tgz.write_bytes(r.read())
    got = sha256(tgz)
    if got != digest:
        tgz.unlink()
        print(f"FAIL digest  {folder}: expected {digest[:16]}..., got {got[:16]}...", file=sys.stderr)
        return False
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tgz) as t:
        for m in t.getmembers():
            if m.issym() or m.islnk() or m.name.startswith("/") or ".." in Path(m.name).parts:
                print(f"FAIL unsafe  {folder}: {m.name}", file=sys.stderr)
                return False
        if strip_top:
            members = []
            for m in t.getmembers():
                parts = Path(m.name).parts
                if len(parts) < 2:
                    continue
                m2 = copy.copy(m)
                m2.name = str(Path(*parts[1:]))
                members.append(m2)
            t.extractall(dest, members=members, filter="data")
        else:
            t.extractall(dest, filter="data")
    print(f"ok           {folder}  sha256:{got[:16]}...  ({note})")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--training", action="store_true", help="also fetch the training checkpoint (~4.8 MB)")
    ap.add_argument("--robots", action="store_true", help="also fetch the Unitree G1 and Go2 robots and policies (~67 MB)")
    args = ap.parse_args()
    items = ASSETS + (TRAINING_ASSETS if args.training else [])
    results = [fetch_archive(*a) for a in MODEL_ARCHIVES] + [fetch(*a) for a in items]
    if args.robots:
        results += [fetch_archive(*a) for a in ROBOT_ARCHIVES]
        g1 = DEST / "converted" / "g1_motion@276801e.onnx"
        if not g1.is_file():
            print("note         the G1 policy is TorchScript: convert it once with "
                  "`uv run python scripts/convert_g1_policy.py` (needs the training environment: scripts/setup_training.py)")
    print(f"{sum(results)}/{len(results)} assets present and verified in {DEST}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
