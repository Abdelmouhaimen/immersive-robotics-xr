"""Run directories, batch execution on worker processes, and replay by re-execution (ADR-0008, REQ-EVL-003..006)."""
from __future__ import annotations

import functools
import json
import multiprocessing as mp
import os
import platform
import subprocess
import time
from importlib import metadata
from pathlib import Path

import mujoco
import numpy as np

from .. import __version__
from ..contracts import validate
from ..paths import ROOT, RUNS
from ..robots import microduck as robot
from ..scenario import compile_plan
from ..sim.runtime import TrialResult, run_trial, uuid7


@functools.lru_cache(maxsize=1)
def gpu_info() -> str:
    """Recorded, never required (M-10): the simulation and policies run on the CPU whatever this says."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, timeout=3)
        names = [x.strip() for x in r.stdout.splitlines() if x.strip()] if r.returncode == 0 else []
        return ("NVIDIA " + ", ".join(names) + " (present, not used)") if names else "none detected"
    except (OSError, subprocess.SubprocessError):
        return "none detected"


def runtime_info() -> dict:
    try:
        rev = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        git_rev = rev.stdout.strip() if rev.returncode == 0 else "not-a-git-repository"
        git_dirty = bool(dirty.stdout.strip()) if rev.returncode == 0 else True
    except (OSError, subprocess.SubprocessError):
        git_rev, git_dirty = "unknown", True
    return {"app_version": __version__, "git_revision": git_rev, "git_dirty": git_dirty,
            "os": platform.platform(), "cpu": platform.processor() or platform.machine(), "gpu": gpu_info(),
            "python": platform.python_version(), "mujoco": mujoco.__version__,
            "onnxruntime": metadata.version("onnxruntime")}


def platform_label() -> str:
    return {"Linux": "TESTED_ON_LINUX", "Windows": "TESTED_ON_WINDOWS"}.get(platform.system(), "UNVERIFIED")


def write_run(spec: dict, seed: int, res: TrialResult, *, kind: str = "scripted", suite_id: str | None = None,
              trial_index: int | None = None, parent_run_id: str | None = None,
              replay_verified: str = "not_checked", runs_dir: Path = RUNS, run_id: str | None = None) -> dict:
    run_id = run_id or uuid7()
    rd = runs_dir / run_id
    rd.mkdir(parents=True, exist_ok=False)
    (rd / "scenario.json").write_text(json.dumps(spec, indent=2) + "\n")
    with (rd / "journal.jsonl").open("w") as f:
        for line in res.journal:
            f.write(json.dumps(line, separators=(",", ":")) + "\n")
    if res.trace:
        np.savez_compressed(rd / "trace.npz", body_names=np.array(res.body_names), **res.trace)
    from ..robots import registry
    robot = registry.get(spec["robot"]["robot_model_id"])
    man = robot.robot_manifest()
    pid = spec["robot"].get("policy_id", robot.DEFAULT_POLICY)
    pol = robot.policy_manifest(pid)
    labels = [platform_label()] + (["REPLAY"] if kind == "replay" else [])
    manifest = {
        "schema_version": "1.0.0", "run_id": run_id, "kind": kind,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "scenario": {"scenario_id": spec["scenario_id"], "spec_digest": spec["validation"]["spec_digest"]},
        "robot_model": {"robot_model_id": man["robot_model_id"], "model_digest": man["model_digest"]},
        "policy": {"policy_id": pid, "digest": pol["digest"], "origin_kind": pol["origin"]["kind"]},
        "seed": int(seed), "runtime": runtime_info(),
        "timing": {"physics_timestep_s": robot.TIMESTEP, "control_decimation": robot.DECIMATION,
                   "steps_executed": res.steps_executed, "pacing": "as_fast_as_possible",
                   "real_time_factor_mean": round(res.steps_executed * robot.TIMESTEP / max(res.wall_s, 1e-9), 2)},
        "disturbance_sources": {"scripted_count": res.scripted_count, "embodied_interaction_count": 0},
        "outcome": res.outcome,
        "artifacts": {"journal": "journal.jsonl", "final_state_digest": res.final_state_digest,
                      "replay_verified": replay_verified},
        "evidence_labels": labels,
    }
    if res.trace:
        manifest["artifacts"]["trace"] = "trace.npz"
    if suite_id:
        manifest["suite_id"] = suite_id
    if trial_index is not None:
        manifest["trial_index"] = trial_index
    if parent_run_id:
        manifest["parent_run_id"] = parent_run_id
    validate(manifest, "evaluation-run")
    (rd / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def _trial_job(args) -> dict:
    spec, seed, idx, suite_id, runs_dir, write = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    res = run_trial(compile_plan(spec, seed), record_trace=write)
    if write:
        return write_run(spec, seed, res, suite_id=suite_id, trial_index=idx, runs_dir=Path(runs_dir))
    return {"seed": seed, "trial_index": idx, "outcome": res.outcome, "final_state_digest": res.final_state_digest}


def _replay_job(args) -> tuple[str, str]:
    run_id, runs_dir = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    return run_id, replay(run_id, runs_dir=Path(runs_dir), write=False)["replay_verified"]


def run_batch(spec: dict, seeds: list[int], *, workers: int | None = None, suite_id: str | None = None,
              runs_dir: Path = RUNS, write: bool = True) -> list[dict]:
    """One trial per seed on worker processes. Returns run manifests (or light summaries if write=False)."""
    if len(set(seeds)) != len(seeds):
        raise ValueError("duplicate seeds")
    workers = workers or max(1, min(len(seeds), (os.cpu_count() or 2) - 2))
    jobs = [(spec, s, i, suite_id, str(runs_dir), write) for i, s in enumerate(seeds)]
    if workers == 1:
        return [_trial_job(j) for j in jobs]
    with mp.get_context("spawn").Pool(workers) as pool:
        return pool.map(_trial_job, jobs, chunksize=1)


def replay(run_id: str, runs_dir: Path = RUNS, write: bool = True) -> dict:
    """Re-execute a run from its scenario and seed; compare final-state digests (REQ-EVL-005)."""
    rd = runs_dir / run_id
    parent = json.loads((rd / "manifest.json").read_text())
    spec = json.loads((rd / "scenario.json").read_text())
    pid = parent["policy"]["policy_id"]
    from ..robots import registry
    robot = registry.get(parent["robot_model"]["robot_model_id"])
    if robot.verify_policy(pid) != parent["policy"]["digest"]:
        raise RuntimeError("policy file changed since the run; replay refused")
    if robot.robot_manifest()["model_digest"] != parent["robot_model"]["model_digest"]:
        raise RuntimeError("robot model changed since the run; replay refused")
    res = run_trial(compile_plan(spec, parent["seed"]), record_trace=write)
    same_platform = parent["runtime"]["os"] == platform.platform() and parent["runtime"]["mujoco"] == mujoco.__version__
    if res.final_state_digest == parent["artifacts"]["final_state_digest"]:
        verdict = "bitwise_match"
    elif not same_platform and res.outcome["fell"] == parent["outcome"]["fell"]:
        verdict = "within_tolerance"
    else:
        verdict = "mismatch"
    if write:
        m = write_run(spec, parent["seed"], res, kind="replay", parent_run_id=run_id, replay_verified=verdict, runs_dir=runs_dir)
    else:
        m = {"artifacts": {"replay_verified": verdict}}
    return {"parent_run_id": run_id, "replay_verified": verdict, "replay_run": m}
