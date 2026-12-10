"""Failure-targeted fine-tuning job + promotion gate (Nemesis-parity rows 7-8, milestone M-18)."""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

from .. import config
from ..contracts import digest_doc, digest_file, validate
from ..paths import RUNS, UPSTREAM
from ..robots import microduck as robot

TASK = "Mjlab-VelStand-Rough-Backlash-MicroDuck"
PARENT = "velstand_665ae4eb"          # bit-exact export of the public checkpoint velstand/0045i2si_2749
UPSTREAM_COMMIT = "3750776761ecfaa5671b36972087cafba45b8527"
MASS_KG = 0.737
PUSH_DR_BASE = 0.3        # upstream VELOCITY_PUSH_RANGE (microduck_velocity_env_cfg.py @ 3750776)
PUSH_DR_CAP = 1.2         # upstream TOPPLE_PUSH_STAGES final range (microduck_velstand_env_cfg.py @ 3750776)
STEPS_PER_ENV = 24


def train_dir() -> Path:
    return Path(config.get("IRSP_TRAIN_DIR", str(UPSTREAM / "train")))


def venv_python(t: Path) -> Path:
    return t / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def available() -> tuple[bool, str]:
    t = train_dir()
    need = [venv_python(t), t / "microduck_rl", t / "microduck_rl" / "logs" / "rsl_rl" / "velstand" / "parent_2749" / "model_2749.pt",
            t / "teachers" / "bundles" / "microduck_stand" / "69u48n8l_9750" / "model_9750.pt",
            t / "teachers" / "bundles" / "velocity2" / "441tzs6d_3750" / "model_3750.pt"]
    missing = [str(p.relative_to(t)) for p in need if not p.exists()]
    return (not missing, "ready" if not missing else f"training environment incomplete: {missing}; run: uv run python scripts/setup_training.py")


def overrides_for(spec: dict) -> tuple[list[str], dict]:
    """Map a failure scenario onto upstream's own training randomisation. Unsupported families are refused."""
    ov, why = [], {}
    pushes = [p for p in spec.get("perturbations", []) if p["type"] == "force_pulse"]
    # a captured headset push (force_profile, ESTIMATED forces) counts as a pulse of the same net horizontal impulse
    for p in spec.get("perturbations", []):
        if p["type"] == "force_profile":
            ix = sum(s_["force_n"][0] for s_ in p["samples"]) * p["sample_period_s"]
            iy = sum(s_["force_n"][1] for s_ in p["samples"]) * p["sample_period_s"]
            dur = len(p["samples"]) * p["sample_period_s"]
            pushes.append({"magnitude_n": (ix * ix + iy * iy) ** 0.5 / dur, "duration_s": dur})
    if pushes:
        # Upstream's walking push is +-0.3 m/s every 3-6 s; it was cut from +-0.5 because large, frequent kicks "train a
        # permanently nervous fall-recovery gait". Its separate topple push (up to +-1.2 m/s) already trains falling and
        # getting up. So: widen ONLY the walking push to the failure's velocity change (capped at the topple maximum),
        # keep upstream's interval, and leave the fall-recovery push untouched.
        dv = max(p["magnitude_n"] * p["duration_s"] for p in pushes) / MASS_KG          # impulse -> velocity change
        v = round(min(max(dv, PUSH_DR_BASE), PUSH_DR_CAP), 3)
        ov += ["--env.events.push-robot.params.velocity-range.x", f"(-{v},{v})", "--env.events.push-robot.params.velocity-range.y", f"(-{v},{v})"]
        why["pushes"] = (f"scripted push impulse up to {dv * MASS_KG:.2f} N*s on 0.737 kg = {dv:.2f} m/s -> walking push randomisation widened from "
                         f"upstream's +-{PUSH_DR_BASE} to +-{v} m/s (cap {PUSH_DR_CAP} m/s = upstream's topple-push maximum); push interval (3-6 s) "
                         f"and the fall-recovery topple push unchanged")
    mus = [spec["environment"]["ground"]["friction_mu"]] + [p["friction_mu"] for p in spec.get("perturbations", []) if p["type"] in ("friction_change", "ice_patch")]
    if min(mus) < 0.7:
        lo = round(max(0.05, min(mus) * 0.8), 3)
        ov += ["--env.events.foot-friction.params.ranges", f"({lo},1.0)"]
        why["friction"] = f"lowest friction in the failure {min(mus):.2f} -> foot-friction randomisation ({lo}, 1.0) (upstream default 0.7-1.3)"
    if not ov:
        raise ValueError("retraining is supported for push and low-friction failures; this failure family is not mapped to training yet")
    return ov, why


def _held_out_digests() -> set[str]:
    from ..evaluation.suites import load
    return {s["validation"]["spec_digest"] for s in load("held_out")["scenarios"]}


def train(job, spec: dict, iterations: int, num_envs: int) -> dict:
    ok, why_not = available()
    if not ok:
        raise RuntimeError(why_not)
    if spec["validation"]["spec_digest"] in _held_out_digests():
        raise ValueError("this scenario is in the held-out suite; training on it would leak the evaluation")
    ov, mapping = overrides_for(spec)
    t = train_dir()
    jdir = RUNS / "training" / job.job_id
    jdir.mkdir(parents=True, exist_ok=True)
    run_name = f"irsp_{job.job_id[:8]}"
    env = dict(os.environ, WANDB_MODE="disabled", CUDA_VISIBLE_DEVICES="", WARP_CACHE_PATH=str(t / "warp-cache"), MICRODUCK_WARM_START="1",
               HF_HOME=str(t / "hf-cache"), IRSP_EXPERT_CKPT=str(t / "teachers/bundles/microduck_stand/69u48n8l_9750/model_9750.pt"),
               IRSP_ANCHOR_CKPT=str(t / "teachers/bundles/velocity2/441tzs6d_3750/model_3750.pt"))
    for k in ("OPENAI_API_KEY", "DEEPGRAM_API_KEY"):
        env.pop(k, None)                                       # the training process gets no provider keys
    launcher = Path(__file__).parent / "launchers" / "train.py"
    cmd = [str(venv_python(t)), "-I", str(launcher), TASK, "--env.scene.num-envs", str(num_envs), "--agent.resume", "True",
           "--agent.load-run", "parent_2749", "--agent.load-checkpoint", "model_2749.pt", "--agent.max-iterations", str(iterations),
           "--agent.run-name", run_name, "--video", "False", *ov]
    (jdir / "command.json").write_text(json.dumps({"cwd": str(t / "microduck_rl"), "argv": cmd[2:], "overrides": ov, "mapping": mapping}, indent=2))
    job.phase, job.total, job.done = "Training: warm start + Warp kernel compilation (first run can take minutes)", iterations, 0
    t0 = time.time()
    rewards = []
    with (jdir / "train.log").open("w") as log:
        p = subprocess.Popen(cmd, cwd=t / "microduck_rl", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            log.write(line)
            m = re.search(r"Learning iteration (\d+)/(\d+)", line)
            if m:
                job.done = int(m.group(1))
                job.phase = f"Training (CPU, {num_envs} envs): iteration {int(m.group(1)) + 1}/{m.group(2)}"
            m = re.search(r"Mean reward:\s*(-?[\d.]+)", line)
            if m:
                rewards.append(float(m.group(1)))
        rc = p.wait()
    if rc != 0:
        raise RuntimeError(f"training process failed (exit {rc}); see {jdir / 'train.log'}")
    job.done = iterations
    wall = time.time() - t0
    runs = sorted((t / "microduck_rl/logs/rsl_rl/velstand").glob(f"*_{run_name}"))
    ckpts = sorted(runs[-1].glob("model_*.pt"), key=lambda q: int(q.stem.split("_")[1]))
    ckpt = jdir / "model.pt"
    shutil.copyfile(ckpts[-1], ckpt)
    parent_ckpt = t / "microduck_rl/logs/rsl_rl/velstand/parent_2749/model_2749.pt"
    if digest_file(ckpt) == digest_file(parent_ckpt):
        raise RuntimeError("the checkpoint did not change - refusing to call this training")
    job.phase = "Exporting ONNX with the upstream export script"
    onnx = jdir / "policy.onnx"
    ex = subprocess.run([str(venv_python(t)), "-I", str(launcher), "--export", TASK, "--checkpoint-file", str(ckpt), "--onnx-file", str(onnx),
                         "--device", "cpu", "--num-envs", "1"], cwd=t / "microduck_rl", env=env, capture_output=True, text=True)
    (jdir / "export.log").write_text(ex.stdout + ex.stderr)
    if ex.returncode != 0 or not onnx.is_file():
        raise RuntimeError("ONNX export failed; see export.log")
    import onnxruntime as ort
    s = ort.InferenceSession(str(onnx), providers=["CPUExecutionProvider"])
    ins, outs = s.get_inputs()[0].shape, s.get_outputs()[0].shape
    if list(ins)[-1] != 61 or list(outs)[-1] != 14:
        raise RuntimeError(f"exported policy has the wrong I/O {ins} -> {outs}")
    from ..evaluation.suites import load
    parent_man = robot.policy_manifest(PARENT)
    record = {"schema_version": "1.0.0", "training_job_id": job.job_id, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
              "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "status": "completed", "algorithm": "ppo",
              "code": {"git_revision": UPSTREAM_COMMIT, "git_dirty": False, "framework": "mjlab 1.3.0 + rsl_rl 5.0.1 + mujoco-warp 3.8.1, torch 2.9.1+cpu (CPU device)",
                       "upstream": {"url": "https://github.com/pollen-robotics/microduck_rl", "revision": UPSTREAM_COMMIT, "license_spdx": "Apache-2.0",
                                    "retrieved_at": "2026-11-22T00:00:00Z", "notes": "run through host/irsp/training/launchers/train.py (local teachers, CPU load)"}},
              "environment": {"robot_model_id": "microduck", "model_digest": robot.robot_manifest()["model_digest"],
                              "reward_config_digest": digest_doc({"task": TASK, "commit": UPSTREAM_COMMIT}),
                              "perturbation_distribution_digest": digest_doc(ov)},
              "compute": {"location": "local", "os": platform.platform(), "device": "CPU (" + (platform.processor() or platform.machine()) + ")", "num_envs": num_envs, "wall_time_s": round(wall, 1)},
              "inputs": {"parent_policy_id": PARENT, "parent_policy_digest": parent_man["digest"], "training_scenario_digests": [spec["validation"]["spec_digest"]],
                         "held_out_suite_digest": load("held_out")["digest"]},
              "seeds": [42], "progress": {"env_steps": iterations * num_envs * STEPS_PER_ENV,
                                           "checkpoints": [{"env_steps": iterations * num_envs * STEPS_PER_ENV, "digest": digest_file(ckpt)}], "log": "train.log"}}
    pid = f"ft-{job.job_id[:8]}"
    record["output"] = {"policy_id": pid, "policy_digest": digest_file(onnx)}
    validate(record, "training-job")
    (jdir / "training_job.json").write_text(json.dumps(record, indent=2) + "\n")
    from ..policies import register_trained
    register_trained(pid, onnx, PARENT, job.job_id, f"Fine-tuned on '{spec['title'][:60]}' ({iterations} it x {num_envs} envs, CPU)")
    return {"policy_id": pid, "parent_policy_id": PARENT, "iterations": iterations, "num_envs": num_envs, "env_steps": record["progress"]["env_steps"],
            "wall_time_s": round(wall, 1), "mean_reward_first_last": [rewards[0], rewards[-1]] if rewards else None, "mapping": mapping,
            "checkpoint_digest": digest_file(ckpt), "onnx_digest": digest_file(onnx), "training_job": str(jdir / "training_job.json"),
            "scale_note": f"{record['progress']['env_steps']:,} environment steps on CPU; upstream trains with 4096 envs x 24 steps x 1000 iterations (~98M steps) on a GPU."}
