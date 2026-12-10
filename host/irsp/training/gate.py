"""Promotion gate (Nemesis-parity row 8), paired seeds, criteria fixed in code before any candidate exists:
  (a) target  : candidate knock-down rate < parent's AND <= max(0.5, parent - 0.25)       [Nemesis rule]
  (b) nominal : candidate 0 knock-downs on the nominal suite AND median progress >= 90 % of parent's
  (c) regression suite: candidate overall rate <= parent + 0.03 AND not significantly worse (exact McNemar, alpha 0.05)
  (d) held-out suite  : candidate overall rate <= parent + 0.03
Precondition: every gate run must re-execute bit for bit; otherwise the gate cannot pass.
Passing makes promotion POSSIBLE; a human still decides."""
from __future__ import annotations

import json

from ..evaluation.report import compare_policies, mcnemar_exact
from ..evaluation.suites import load, summarize
from ..paths import RUNS
from ..scenario import load_scenario


def _with_policy(spec: dict, pid: str) -> dict:
    s = json.loads(json.dumps(spec)); s["robot"]["policy_id"] = pid; s.pop("validation", None)
    return load_scenario(s)


def run_gate(job, parent: str, candidate: str, target: dict) -> dict:
    from ..server.jobs import run_seeds, verify
    checks = []
    replay = {"checked": 0, "identical": 0}

    def run_and_verify(jobs):
        ms = run_seeds(job, jobs)
        ok = verify(job, ms)
        replay["checked"] += len(ms); replay["identical"] += len(ok)
        return ms

    job.phase = "Gate (a): target scenario, 16 paired seeds"
    jobs = [(_with_policy(target, p), s, i, "gate-target", str(RUNS), True) for p in (parent, candidate) for i, s in enumerate(range(500, 516))]
    job.total, job.done = len(jobs), 0
    ms = run_and_verify(jobs)
    c = compare_policies(ms, parent, candidate, target["scenario_id"])
    rp = sum(m["outcome"]["fell"] for m in ms if m["policy"]["policy_id"] == parent) / 16
    rc = sum(m["outcome"]["fell"] for m in ms if m["policy"]["policy_id"] == candidate) / 16
    checks.append({"name": "fixes the failure", "passed": rc < rp and rc <= max(0.5, rp - 0.25),
                   "detail": f"knocked down {rc:.0%} vs parent {rp:.0%} (needs < parent and <= {max(0.5, rp - 0.25):.0%}); exact McNemar p = {c['p_value']}", "comparison": c})
    suites = {}
    for sid in ("nominal", "regression", "held_out"):
        doc = load(sid)
        jobs = [(_with_policy(sc, p), s, i, sid, str(RUNS), True) for p in (parent, candidate) for sc in doc["scenarios"] for i, s in enumerate(doc["seeds"])]
        job.phase = f"Gate: {doc['title']}"
        job.total, job.done = len(jobs), 0
        ms = run_and_verify(jobs)
        suites[sid] = (summarize(ms, doc, [parent, candidate]), ms)
    nom, nom_ms = suites["nominal"]
    import numpy as np
    prog = lambda p: float(np.median([m["outcome"].get("progress_m", 0) for m in nom_ms if m["policy"]["policy_id"] == p]))
    kd = nom["overall"][candidate]["knocked_down"]
    checks.append({"name": "still walks", "passed": kd == 0 and prog(candidate) >= 0.9 * prog(parent),
                   "detail": f"nominal: {kd} knock-downs; median progress {prog(candidate):.2f} m vs parent {prog(parent):.2f} m (needs 0 and >= 90 %)"})
    reg = suites["regression"][0]
    oc = reg["overall_comparison"]
    worse_sig = oc["candidate_only_fell"] > oc["baseline_only_fell"] and oc["p_value"] < 0.05
    checks.append({"name": "no regressions", "passed": reg["overall"][candidate]["rate"] <= reg["overall"][parent]["rate"] + 0.03 and not worse_sig,
                   "detail": f"regression suite: {reg['overall'][candidate]['rate']:.1%} vs parent {reg['overall'][parent]['rate']:.1%} (needs <= +3 pts); only-candidate-fell {oc['candidate_only_fell']} vs only-parent {oc['baseline_only_fell']}, p = {oc['p_value']}"})
    ho = suites["held_out"][0]
    checks.append({"name": "held-out not worse", "passed": ho["overall"][candidate]["rate"] <= ho["overall"][parent]["rate"] + 0.03,
                   "detail": f"held-out suite: {ho['overall'][candidate]['rate']:.1%} vs parent {ho['overall'][parent]['rate']:.1%} (needs <= +3 pts)"})
    reproducible = replay["identical"] == replay["checked"]
    return {"passed": reproducible and all(c["passed"] for c in checks), "checks": checks, "replay": replay, "parent": parent, "candidate": candidate,
            "suite_digests": {k: load(k)["digest"] for k in suites}, "rule": __doc__.strip().splitlines()[1:7]}
