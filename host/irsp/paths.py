"""Repository locations. All paths are pathlib-based (ADR-0001: OS-neutral)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / "specs"
ASSETS = ROOT / "assets"
UPSTREAM = ASSETS / "upstream"
MANIFESTS = ASSETS / "manifests"
RUNS = ROOT / "runs"
SCENARIOS = ROOT / "scenarios"
