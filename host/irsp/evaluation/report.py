"""EvaluationReport from run manifests (REQ-EVL-007/008). Every number is computed from the listed runs."""
from __future__ import annotations

import time
from collections import defaultdict

import numpy as np

from ..contracts import validate
from ..sim.runtime import uuid7

Z95 = 1.959963984540054


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def summary(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "median": 0.0}
    a = np.asarray(values, dtype=float)
    return {"n": int(a.size), "median": round(float(np.median(a)), 4), "q1": round(float(np.percentile(a, 25)), 4),
            "q3": round(float(np.percentile(a, 75)), 4), "min": round(float(a.min()), 4), "max": round(float(a.max()), 4)}


def build_report(manifests: list[dict], title: str, *, suite: dict | None = None, verified: set[str] | None = None) -> dict:
    """verified: run ids whose replay re-execution matched bitwise (needed for proof level P4)."""
    verified = verified or set()
    included, excluded = [], []
    for m in manifests:
        rv = m["artifacts"].get("replay_verified", "not_checked")
        if rv == "mismatch":
            excluded.append({"run_id": m["run_id"], "reason": "replay check reported a mismatch"})
        elif m["outcome"]["status"] == "error":
            excluded.append({"run_id": m["run_id"], "reason": f"run error: {m['outcome'].get('abort_reason', 'unknown')}"})
        else:
            included.append(m)
    if not included:
        raise ValueError("no includable runs")
    groups = defaultdict(list)
    for m in included:
        kind = "scripted" if m["disturbance_sources"]["scripted_count"] else "none"
        groups[(m["policy"]["policy_id"], m["policy"]["digest"], m["scenario"]["scenario_id"], m["scenario"]["spec_digest"], kind)].append(m)
    out_groups, caveats = [], []
    for (pid, pdig, sid, sdig, kind), ms in groups.items():
        n = len(ms)
        k = sum(1 for m in ms if m["outcome"]["fell"])
        up = sum(1 for m in ms if m["outcome"].get("upright_at_end"))
        lo, hi = wilson(k, n)
        ulo, uhi = wilson(up, n)
        worst = max(ms, key=lambda m: (m["outcome"]["fell"], m["outcome"].get("time_down_s", 0), m["outcome"]["max_tilt_rad"]))
        g = {"policy_id": pid, "policy_digest": pdig, "scenario_id": sid, "spec_digest": sdig, "disturbance_kind": kind,
             "n_trials": n, "n_falls": k, "fall_rate": round(k / n, 4),
             "fall_rate_ci": {"method": "wilson", "level": 0.95, "low": round(lo, 4), "high": round(hi, 4)},
             "n_upright_at_end": up, "upright_at_end_rate": round(up / n, 4),
             "upright_at_end_ci": {"method": "wilson", "level": 0.95, "low": round(ulo, 4), "high": round(uhi, 4)},
             "max_tilt_rad": summary([m["outcome"]["max_tilt_rad"] for m in ms]),
             "robustness_score": summary([m["outcome"]["robustness_score"] for m in ms if "robustness_score" in m["outcome"]]),
             "get_up_time_s": summary([m["outcome"]["get_up_time_s"] for m in ms if "get_up_time_s" in m["outcome"]]),
             "time_down_s": summary([m["outcome"].get("time_down_s", 0.0) for m in ms if m["outcome"]["fell"]]),
             "recovery_time_s": summary([m["outcome"]["recovery_time_s"] for m in ms if "recovery_time_s" in m["outcome"]]),
             "worst_run_id": worst["run_id"], "seeds": sorted(m["seed"] for m in ms)}
        if any("route_completed" in m["outcome"] for m in ms):
            g["n_route_completed"] = sum(1 for m in ms if m["outcome"].get("route_completed"))
        prog = [m["outcome"]["progress_m"] for m in ms if "progress_m" in m["outcome"]]
        if prog:
            g["progress_m"] = summary(prog)
        trk = [m["outcome"]["velocity_tracking_rmse_mps"] for m in ms if "velocity_tracking_rmse_mps" in m["outcome"]]
        if trk:
            g["velocity_tracking_rmse_mps"] = summary(trk)
        out_groups.append(g)
        if n < 10:
            caveats.append(f"{sid}/{pid}: only {n} trials - counts and interval shown; no comparative claim is supported.")
    caveats += [
        "'Fall' = knocked down: tilt above the limit or base below the limit for the confirm time. This policy gets back up; see upright-at-end.",
        "Scripted forces are applied exactly as specified at the trunk centre of mass; they are not estimates of a real push.",
        "Simulation only (MuJoCo 3.10.0 with the BAM actuator model). Real-robot behaviour is not assessed.",
    ]
    origins = {m["policy"]["origin_kind"] for m in included}
    if origins == {"upstream_pretrained"}:
        caveats.append("Policies are upstream pre-trained (Pollen Robotics); nothing here was trained by this system. "
                       "Differences between policies are differences between two pre-trained policies.")
    elif "trained_here" in origins:
        caveats.append("Includes a policy trained here: see its TrainingJob record and promotion decision before drawing conclusions.")
    labels = sorted({lab for m in included for lab in m["evidence_labels"]})
    rep = {"schema_version": "1.0.0", "report_id": uuid7(), "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "title": title, "run_ids": [m["run_id"] for m in included], "groups": out_groups, "caveats": caveats,
           "proof_level": "P4_repeatable_evaluation" if all(m["run_id"] in verified or m["artifacts"].get("replay_verified") == "bitwise_match" for m in included)
           else "P3_bounded_disturbance_logged", "evidence_labels": labels}
    if excluded:
        rep["excluded_runs"] = excluded
    if suite:
        rep["suite"] = suite
    validate(rep, "evaluation-report")
    return rep


# Pre-registered comparison criterion (REQ-EVL-011): fixed in code before any comparison is run.
COMPARE_ALPHA = 0.05
COMPARE_MIN_PAIRS = 10


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from discordant counts b and c."""
    from math import comb
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def compare_policies(manifests: list[dict], baseline: str, candidate: str, scenario_id: str) -> dict:
    by = {}
    for m in manifests:
        if m["artifacts"].get("replay_verified") == "mismatch" or m["outcome"]["status"] == "error":
            continue
        by.setdefault(m["policy"]["policy_id"], {})[m["seed"]] = m["outcome"]["fell"]
    base, cand = by.get(baseline, {}), by.get(candidate, {})
    seeds = sorted(set(base) & set(cand))
    b = sum(1 for s in seeds if base[s] and not cand[s])
    c = sum(1 for s in seeds if cand[s] and not base[s])
    n = len(seeds)
    delta = (sum(cand[s] for s in seeds) - sum(base[s] for s in seeds)) / n if n else 0.0
    p = mcnemar_exact(b, c)
    if n < COMPARE_MIN_PAIRS:
        claim = "none"
    elif p < COMPARE_ALPHA:
        claim = "candidate_better_on_this_suite" if c < b else "candidate_worse_on_this_suite"
    elif b != c:
        claim = "differs_descriptively"
    else:
        claim = "none"
    out = {"baseline_policy_id": baseline, "candidate_policy_id": candidate, "scenario_id": scenario_id,
           "paired_by_seed": True, "n_pairs": n, "fall_rate_delta": round(delta, 4), "method": "mcnemar_exact",
           "p_value": round(p, 5), "discordant_pairs": {"baseline_only_fell": b, "candidate_only_fell": c},
           "claim_allowed": claim}
    validate({"schema_version": "1.0.0", "report_id": uuid7(), "created_at": "2026-01-01T00:00:00Z", "title": "c",
              "run_ids": ["00000000-0000-7000-8000-000000000000"], "caveats": ["x"], "proof_level": "P4_repeatable_evaluation",
              "groups": [{"policy_id": "x", "policy_digest": "sha256:" + "0" * 64, "scenario_id": "x", "spec_digest": "sha256:" + "0" * 64,
                          "disturbance_kind": "none", "n_trials": 1, "n_falls": 0, "fall_rate": 0,
                          "fall_rate_ci": {"method": "wilson", "level": 0.95, "low": 0, "high": 1}}],
              "comparisons": [out]}, "evaluation-report")
    return out
