"""Background jobs (one at a time) with phases and progress. Kinds: eval, compare, margin, and later probe,
audit, challenge, train. Results are also kept as run directories, so they survive restarts (ADR-0008)."""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import threading
import time
import traceback
from dataclasses import dataclass, field
from typing import Callable

from ..evaluation.report import build_report, compare_policies
from ..evaluation.runs import _replay_job, _trial_job
from ..paths import RUNS
from ..sim.runtime import uuid7

_POOL_WORKERS = max(1, (os.cpu_count() or 2) - 2)


def _lower_priority() -> None:
    """Pool initializer for jobs started from the live bench: let the real-time bench loop win the CPU."""
    if hasattr(os, "nice"):          # POSIX; on Windows the worker count alone limits the load
        try:
            os.nice(10)
        except OSError:
            pass


@dataclass
class Job:
    job_id: str
    kind: str
    title: str
    spec: dict | None
    status: str = "queued"           # queued | running | verifying | done | error
    phase: str = ""
    done: int = 0
    total: int = 0
    verified: int = 0
    manifests: list[dict] = field(default_factory=list)
    report: dict | None = None
    result: dict = field(default_factory=dict)
    error: str | None = None
    started: float = field(default_factory=time.time)
    finished: float | None = None
    workers: int | None = None       # None = all but two cores; live-bench tests use a few
    low_priority: bool = False

    def public(self) -> dict:
        out = {"job_id": self.job_id, "kind": self.kind, "status": self.status, "phase": self.phase,
               "total": self.total, "done": self.done, "verified": self.verified, "title": self.title,
               "scenario_id": (self.spec or {}).get("scenario_id"), "spec": self.spec,
               "elapsed_s": round((self.finished or time.time()) - self.started, 2),
               "runs": [{"run_id": m["run_id"], "seed": m["seed"], "policy_id": m["policy"]["policy_id"], "outcome": m["outcome"],
                         "replay_verified": m["artifacts"].get("replay_verified")} for m in
                        sorted(self.manifests, key=lambda m: (m["policy"]["policy_id"], m["seed"]))]}
        if self.report:
            out["report"] = self.report
        if self.result:
            out["result"] = self.result
        if self.error:
            out["error"] = self.error
        return out


def _pool(n: int, job: Job):
    w = min(getattr(job, "workers", None) or _POOL_WORKERS, _POOL_WORKERS, max(1, n))
    return mp.get_context("spawn").Pool(w, initializer=_lower_priority if getattr(job, "low_priority", False) else None)


def run_seeds(job: Job, jobs: list[tuple]) -> list[dict]:
    """Run trial jobs on worker processes, updating job progress. Returns manifests (or light summaries) in job order."""
    out = []
    with _pool(len(jobs), job) as pool:
        for m in pool.imap(_trial_job, jobs):
            out.append(m)
            job.done += 1
    return out


def verify(job: Job, manifests: list[dict]) -> set[str]:
    """Re-execute every run; persist the verdict next to the immutable manifest."""
    job.status, job.phase = "verifying", "Re-executing every run to check it reproduces"
    ok = set()
    if not manifests:
        return ok
    by_id = {m["run_id"]: m for m in manifests}
    with _pool(len(manifests), job) as pool:
        for rid, v in pool.imap_unordered(_replay_job, [(rid, str(RUNS)) for rid in by_id]):
            _record_verdict(job, by_id[rid], v, ok)
    return ok


def _record_verdict(job: Job, m: dict, v: str, ok: set) -> None:
    m["artifacts"]["replay_verified"] = v
    (RUNS / m["run_id"] / "replay_check.json").write_text(json.dumps(
        {"verdict": v, "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "method": "re-execution from scenario.json + seed; final-state digest compared"}) + "\n")
    if v == "bitwise_match":
        ok.add(m["run_id"])
    job.verified += 1


class JobManager:
    def __init__(self):
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()

    def start(self, kind: str, title: str, spec: dict | None, total: int, fn: Callable[[Job], None],
              workers: int | None = None, low_priority: bool = False) -> Job:
        job = Job(uuid7(), kind, title, spec, total=total, workers=workers, low_priority=low_priority)
        self.jobs[job.job_id] = job

        def runner():
            with self.lock:
                try:
                    job.status = "running"
                    fn(job)
                    job.status = "done"
                except Exception as e:  # surfaced to the UI, never swallowed
                    job.status, job.error = "error", f"{type(e).__name__}: {e}"
                    traceback.print_exc()
                finally:
                    job.finished = time.time()

        threading.Thread(target=runner, daemon=True).start()
        return job

    # ---------------------------------------------------------------- job kinds
    def submit(self, spec: dict, seeds: list[int], replay_check: bool = True, workers: int | None = None, low_priority: bool = False) -> Job:
        def fn(job: Job):
            job.phase = f"Simulating {len(seeds)} seeds"
            job.manifests = run_seeds(job, [(spec, s, i, None, str(RUNS), True) for i, s in enumerate(seeds)])
            ok = verify(job, job.manifests) if replay_check else set()
            job.report = build_report(job.manifests, f"{spec['title']} - {len(seeds)} seeds", verified=ok)
        return self.start("eval", spec["title"], spec, len(seeds), fn, workers, low_priority)

    def compare(self, spec: dict, seeds: list[int], baseline: str, candidate: str) -> Job:
        """Same scenario, same seeds, two policies; paired comparison (REQ-EVL-011)."""
        def fn(job: Job):
            jobs = []
            for pid in (baseline, candidate):
                s2 = json.loads(json.dumps(spec))
                s2["robot"]["policy_id"] = pid
                jobs += [(s2, s, i, None, str(RUNS), True) for i, s in enumerate(seeds)]
            job.phase = f"Simulating {len(seeds)} seeds x 2 policies"
            job.manifests = run_seeds(job, jobs)
            ok = verify(job, job.manifests)
            rep = build_report(job.manifests, f"{spec['title']} - {baseline} vs {candidate}, {len(seeds)} paired seeds", verified=ok)
            rep["comparisons"] = [compare_policies(job.manifests, baseline, candidate, spec["scenario_id"])]
            job.report = rep
        return self.start("compare", f"{spec['title']} ({baseline} vs {candidate})", spec, 2 * len(seeds), fn)

    def margin(self, spec_base: dict, pointer: str, values: list[float], seeds: list[int]) -> Job:
        """Threshold search (Nemesis 'margin'): knock-down rate across values of one parameter (light mode)."""
        from ..cli import _pointer_set
        from ..evaluation.report import wilson
        from ..scenario import ScenarioRejected, load_scenario

        def fn(job: Job):
            rows = []
            for v in values:
                doc = json.loads(json.dumps(spec_base))
                doc.pop("validation", None)
                _pointer_set(doc, pointer, v)
                try:
                    spec = load_scenario(doc)
                except ScenarioRejected as e:
                    rows.append({"value": v, "refused": e.messages[0]["message"]})
                    job.done += len(seeds)
                    continue
                job.phase = f"{pointer} = {v}"
                res = run_seeds(job, [(spec, s, i, None, str(RUNS), False) for i, s in enumerate(seeds)])
                k = sum(1 for r in res if r["outcome"]["fell"])
                up = sum(1 for r in res if r["outcome"]["upright_at_end"])
                lo, hi = wilson(k, len(res))
                rows.append({"value": v, "n": len(res), "knocked_down": k, "rate": round(k / len(res), 4),
                             "ci": [round(lo, 4), round(hi, 4)], "upright_at_end": up})
                job.result = {"pointer": pointer, "rows": rows}
            first = next((r["value"] for r in rows if r.get("rate", 0) >= 0.5), None)
            job.result = {"pointer": pointer, "rows": rows, "first_value_at_or_above_50pct": first,
                          "note": "Light mode: trials are not written as runs and are not replay-checked."}
        return self.start("margin", f"Threshold search on {pointer}", spec_base, len(values) * len(seeds), fn)


def _suite_fn(suite_id: str, policies: list[str]):
    from ..evaluation.suites import load, summarize

    def fn(job: Job):
        doc = load(suite_id)
        jobs = []
        for p in policies:
            for sc in doc["scenarios"]:
                s2 = json.loads(json.dumps(sc))
                s2["robot"]["policy_id"] = p
                s2.pop("validation", None)
                from ..scenario import load_scenario
                s2 = load_scenario(s2)
                jobs += [(s2, seed, i, suite_id, str(RUNS), True) for i, seed in enumerate(doc["seeds"])]
        job.total = len(jobs)
        job.phase = f"Suite {suite_id}: {len(doc['scenarios'])} scenarios x {len(doc['seeds'])} seeds x {len(policies)} polic{'y' if len(policies) == 1 else 'ies'}"
        job.manifests = run_seeds(job, jobs)
        ok = verify(job, job.manifests)
        job.result = summarize(job.manifests, doc, policies)
        job.result["replay_identical"] = len(ok)
        job.report = build_report(job.manifests, f"{doc['title']} - {', '.join(policies)}", verified=ok,
                                  suite={"suite_id": suite_id, "suite_digest": doc["digest"], "role": doc["role"]})
    return fn


def run_suite(manager: "JobManager", suite_id: str, policies: list[str]) -> Job:
    return manager.start("suite", f"Suite {suite_id} ({' vs '.join(policies)})", None, 0, _suite_fn(suite_id, policies))


def verify_ids(job: Job, run_ids: list[str]) -> int:
    ms = [json.loads((RUNS / r / "manifest.json").read_text()) for r in run_ids if (RUNS / r / "manifest.json").is_file()]
    return len(verify(job, ms)) if ms else 0


def _collect_runs(obj) -> list[str]:
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("runs", "confirm_runs") and isinstance(v, list):
                out += [x for x in v if isinstance(x, str)]
            else:
                out += _collect_runs(v)
    elif isinstance(obj, list):
        for v in obj:
            out += _collect_runs(v)
    return out


def adversary_job(manager: "JobManager", kind: str, title: str, spec: dict | None, fn_inner) -> Job:
    def fn(job: Job):
        job.result = fn_inner(job)
        ids = _collect_runs(job.result)
        if ids:
            job.total, job.done = len(ids), len(ids)
            job.result["replay_identical"] = verify_ids(job, ids)
            job.result["replay_checked"] = len(ids)
    return manager.start(kind, title, spec, 0, fn)


def train_job(manager: "JobManager", spec: dict, iterations: int, num_envs: int) -> Job:
    from ..policies import set_gate
    from ..training.gate import run_gate
    from ..training.retrain import PARENT, train

    def fn(job: Job):
        res = train(job, spec, iterations, num_envs)
        job.result = {"training": res}
        g = run_gate(job, PARENT, res["policy_id"], spec)
        set_gate(res["policy_id"], g)
        job.result["gate"] = g
        job.phase = "Gate passed - a human may promote it" if g["passed"] else "Gate failed - the candidate will not be offered for promotion"
    return manager.start("train", f"Retrain on: {spec['title'][:60]}", spec, iterations, fn)
