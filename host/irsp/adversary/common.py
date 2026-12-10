"""Shared pieces: disturbance size (published), batch evaluation, number grounding for model-written text."""
from __future__ import annotations

import copy
import json
import re

from ..paths import RUNS
from ..scenario import load_scenario

# Disturbance size in [0, 1]: each perturbation's magnitude as a fraction of its limit; the scenario's size is the
# largest. Published so challenge scores and search objectives are reproducible (REQ-AEV).
# The limits are the scenario robot's own bounds profile (M-21); for the Microduck they are 3 N*s and 0.3 kg, as before.
def robot_bounds(spec: dict) -> dict:
    from ..robots import registry
    try:
        return registry.get(spec["robot"]["robot_model_id"]).robot_manifest()["bounds_profile"]
    except (KeyError, FileNotFoundError, OSError):
        return {}


def perturbation_size(p: dict, bounds: dict | None = None) -> float:
    t = p["type"]
    b = bounds or {}
    if t == "force_pulse":
        return min(1.0, p["magnitude_n"] * p["duration_s"] / float(b.get("max_impulse_n_s", 3.0)))
    if t == "friction_change" or t == "ice_patch":
        return min(1.0, max(0.0, (1.0 - p["friction_mu"]) / 0.95))
    if t == "payload":
        return min(1.0, p["mass_kg"] / float(b.get("max_payload_kg", 0.3)))
    if t == "actuator_scale":
        return min(1.0, (1.0 - p["strength_scale"]) / 0.7)
    if t == "action_delay":
        return min(1.0, p["delay_control_steps"] / 2)
    if t == "imu_bias":
        return min(1.0, max(abs(p["roll_rad"]), abs(p["pitch_rad"])) / 0.08)
    if t == "encoder_offset":
        return min(1.0, abs(p["offset_rad"]) / 0.05)
    if t == "joint_friction":
        return min(1.0, (p["scale"] - 1.0) / 3.0)
    if t == "sensor_noise":
        return min(1.0, p["std"] / 0.3)
    return 0.0


def scenario_size(spec: dict) -> float:
    b = robot_bounds(spec)
    s = [perturbation_size(p, b) for p in spec.get("perturbations", [])]
    g = spec["environment"]["ground"]
    s.append(min(1.0, max(0.0, (1.0 - g["friction_mu"]) / 0.95)))
    s.append(min(1.0, max(abs(g.get("slope_pitch_rad", 0.0)), abs(g.get("slope_roll_rad", 0.0))) / 0.3))
    return round(max(s), 4)


def element_size(spec: dict, pointer: str) -> float | None:
    """Size of the single disturbance a pointer controls (same scale as scenario_size), or None if it has no size."""
    parts = [p for p in pointer.split("/") if p]
    if parts[0] == "perturbations":
        return perturbation_size(spec["perturbations"][int(parts[1])], robot_bounds(spec))
    g = spec["environment"]["ground"]
    if parts[-1] == "friction_mu":
        return min(1.0, max(0.0, (1.0 - g["friction_mu"]) / 0.95))
    if parts[-1] in ("slope_pitch_rad", "slope_roll_rad"):
        return min(1.0, abs(g.get(parts[-1], 0.0)) / 0.3)
    return None


def set_pointer(doc: dict, pointer: str, value) -> None:
    parts = [p for p in pointer.split("/") if p]
    cur = doc
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value


def get_pointer(doc: dict, pointer: str):
    cur = doc
    for p in [p for p in pointer.split("/") if p]:
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    return cur


def with_values(base: dict, params: list[dict], values: list[float]) -> dict:
    """Copy of base with each param pointer set (integers rounded for integer fields); validated."""
    doc = copy.deepcopy(base)
    doc.pop("validation", None)
    for p, v in zip(params, values):
        set_pointer(doc, p["pointer"], int(round(v)) if p.get("integer") else round(float(v), 4))
    return load_scenario(doc)


def evaluate(job, spec: dict, seeds: list[int], write: bool = False, policy: str | None = None) -> dict:
    return evaluate_many(job, [spec], seeds, write, policy)[0]


def evaluate_many(job, specs: list[dict], seeds: list[int], write: bool = False, policy: str | None = None) -> list[dict]:
    """Evaluate several candidate scenarios on the same seeds in ONE worker-pool batch (one pool start-up, all cores busy)."""
    from ..server.jobs import run_seeds
    bound = []
    for spec in specs:
        s = spec
        if policy and spec["robot"].get("policy_id") != policy:
            s = copy.deepcopy(spec); s["robot"]["policy_id"] = policy; s.pop("validation", None); s = load_scenario(s)
        bound.append(s)
    res = run_seeds(job, [(s, seed, i, None, str(RUNS), write) for s in bound for i, seed in enumerate(seeds)])   # results in job order
    n = len(seeds)
    return [_stats(res[j * n:(j + 1) * n]) for j in range(len(bound))]


def _stats(res: list[dict]) -> dict:
    k = sum(1 for r in res if r["outcome"]["fell"])
    return {"n": len(res), "knocked_down": k, "rate": k / max(len(res), 1),
            "upright_at_end": sum(1 for r in res if r["outcome"]["upright_at_end"]),
            "mean_score": sum(r["outcome"].get("robustness_score", 0.0) for r in res) / max(len(res), 1),
            "runs": [r["run_id"] for r in res if "run_id" in r]}


NUM = re.compile(r"-?\d+(?:\.\d+)?")


def grounded(text: str, facts: object) -> tuple[bool, list[str]]:
    """True if every number in `text` appears in `facts` (any JSON), allowing percent<->fraction and rounding."""
    blob = json.dumps(facts)
    known = {float(x) for x in NUM.findall(blob)}
    bad = []
    for tok in NUM.findall(text):
        v = float(tok)
        if v in (0, 1, 2, 3) and "." not in tok:
            continue                     # small counting words ("two policies", "1 of")
        ok = any(abs(v - k) <= max(0.051 * abs(k), 0.006) or abs(v - 100 * k) <= 0.6 or abs(v / 100 - k) <= 0.006 for k in known)
        if not ok:
            bad.append(tok)
    return (not bad), bad
