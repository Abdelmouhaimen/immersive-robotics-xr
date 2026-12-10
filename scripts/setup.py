"""One-command setup: robot assets, web client, and a quick check that everything runs.

Same command on Linux, macOS and Windows (needs uv, Node.js 20+ with npm, and network access):

    uv run python scripts/setup.py                 # Microduck (default robot)
    uv run python scripts/setup.py --robots        # also the Unitree G1 humanoid and Go2 robot dog
    uv run python scripts/setup.py --skip-tests    # do not run the test suite at the end

Steps, each skipped when already done:
  1. fetch the robot model and policies at pinned revisions, SHA-256 checked (scripts/fetch_assets.py);
  2. install and build the web client (client/: npm ci, npm run build);
  3. run the offline test suite (no API keys, no network).
Then start the host with `uv run irsp serve` and open http://127.0.0.1:8765.

The G1 policy needs a one-off conversion that uses the optional training environment (about 2.4 GB):
`uv run python scripts/setup_training.py`, then `uv run python scripts/convert_g1_policy.py`.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "client"


def run(cmd: list[str], cwd: Path = ROOT) -> None:
    print(f"\n$ {' '.join(Path(cmd[0]).name if i == 0 else c for i, c in enumerate(cmd))}", flush=True)
    r = subprocess.run(cmd, cwd=cwd)
    if r.returncode != 0:
        sys.exit(f"setup stopped: the command above failed (exit {r.returncode}).")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--robots", action="store_true", help="also fetch the Unitree G1 and Go2 robots (~67 MB)")
    ap.add_argument("--skip-tests", action="store_true", help="do not run the test suite at the end")
    args = ap.parse_args()

    npm = shutil.which("npm")            # npm.cmd on Windows; the full path works with subprocess everywhere
    if npm is None:
        sys.exit("npm not found on PATH: install Node.js 20 or newer (https://nodejs.org) and run this again.")

    fetch = [sys.executable, str(ROOT / "scripts" / "fetch_assets.py")] + (["--robots"] if args.robots else [])
    run(fetch)

    if not (CLIENT / "node_modules").is_dir():
        run([npm, "ci"], cwd=CLIENT)
    run([npm, "run", "build"], cwd=CLIENT)

    if not args.skip_tests:
        run([sys.executable, "-m", "pytest", "-q"])

    print("\nReady. Start the host:\n"
          "    uv run irsp serve          # desktop: http://127.0.0.1:8765\n"
          "    uv run irsp serve --lan    # Quest 3 over Wi-Fi (see docs/setup/QUEST_SETUP.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
