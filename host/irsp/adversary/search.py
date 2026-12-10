"""Automated probing: CMA-ES over declared parameter ranges, shrink to a minimal failure, confirm with replay-checked
runs; a random-search baseline with the same budget is always run next to it (Nemesis's own evaluation found its
language-model attacker no better than random programs, so users must see both)."""
from __future__ import annotations

import numpy as np

from ..scenario import ScenarioRejected
from .common import element_size, evaluate, evaluate_many, scenario_size, with_values

FAIL_RATE = 0.75
CONFIRM_RATE = 0.5      # a finding counts only if it knocks the robot down in >= half of 16 NEW seeds (Nemesis archives at 0.5 on 32)


class CMAES:
    """Minimal CMA-ES (Hansen's (mu/mu_w, lambda) with rank-one + rank-mu updates) on the unit cube via a logit map."""

    def __init__(self, dim: int, popsize: int, seed: int, sigma: float = 0.6):
        self.n, self.lam = dim, popsize
        self.rng = np.random.default_rng(seed)
        self.mean = np.zeros(dim)
        self.sigma = sigma
        self.C = np.eye(dim)
        self.pc = np.zeros(dim)
        self.ps = np.zeros(dim)
        mu = popsize // 2
        w = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1))
        self.w = w / w.sum()
        self.mu, self.mueff = mu, 1 / np.sum(self.w ** 2)
        n = dim
        self.cc = (4 + self.mueff / n) / (n + 4 + 2 * self.mueff / n)
        self.cs = (self.mueff + 2) / (n + self.mueff + 5)
        self.c1 = 2 / ((n + 1.3) ** 2 + self.mueff)
        self.cmu = min(1 - self.c1, 2 * (self.mueff - 2 + 1 / self.mueff) / ((n + 2) ** 2 + self.mueff))
        self.damps = 1 + 2 * max(0, np.sqrt((self.mueff - 1) / (n + 1)) - 1) + self.cs
        self.chiN = np.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))

    def ask(self) -> np.ndarray:
        A = np.linalg.cholesky(self.C + 1e-12 * np.eye(self.n))
        self.z = self.rng.standard_normal((self.lam, self.n))
        self.y = self.z @ A.T
        return self.mean + self.sigma * self.y

    def tell(self, x: np.ndarray, f: np.ndarray) -> None:
        idx = np.argsort(f)[: self.mu]
        y = (x[idx] - self.mean) / self.sigma
        old = self.mean.copy()
        self.mean = self.mean + self.sigma * (self.w @ y)
        Cinvsqrt = np.linalg.inv(np.linalg.cholesky(self.C + 1e-12 * np.eye(self.n)))
        self.ps = (1 - self.cs) * self.ps + np.sqrt(self.cs * (2 - self.cs) * self.mueff) * (Cinvsqrt @ ((self.mean - old) / self.sigma))
        hsig = np.linalg.norm(self.ps) / np.sqrt(1 - (1 - self.cs) ** 2) / self.chiN < 1.4 + 2 / (self.n + 1)
        self.pc = (1 - self.cc) * self.pc + hsig * np.sqrt(self.cc * (2 - self.cc) * self.mueff) * ((self.mean - old) / self.sigma)
        self.C = ((1 - self.c1 - self.cmu) * self.C + self.c1 * np.outer(self.pc, self.pc)
                  + self.cmu * (y.T * self.w) @ y)
        self.sigma *= np.exp((self.cs / self.damps) * (np.linalg.norm(self.ps) / self.chiN - 1))


def _to_values(u: np.ndarray, params: list[dict]) -> list[float]:
    s = 1 / (1 + np.exp(-u))
    return [p["lo"] + float(si) * (p["hi"] - p["lo"]) for si, p in zip(s, params)]


def objective(stats: dict, size: float) -> float:
    """Lower is better: failing candidates rank by smallest disturbance; others by robustness score."""
    if stats["rate"] >= FAIL_RATE:
        return -2.0 + size
    return stats["mean_score"] + 0.3 * size


def orient(base: dict, params: list[dict]) -> list[dict]:
    """Make lo the LEAST disturbing end by our own size measure, whatever the caller (or a model) said."""
    out = []
    for p in params:
        q = dict(p)
        try:
            s_lo = element_size(with_values(base, [p], [p["lo"]]), p["pointer"])
            s_hi = element_size(with_values(base, [p], [p["hi"]]), p["pointer"])
        except ScenarioRejected:
            s_lo = s_hi = None
        if s_lo is not None and s_hi is not None and s_lo > s_hi:
            q["lo"], q["hi"] = p["hi"], p["lo"]
            q["oriented"] = "swapped: the end given as least disturbing was the larger disturbance"
        out.append(q)
    return out


def probe(job, base: dict, params: list[dict], *, popsize: int = 10, generations: int = 5, seeds: int = 4,
          shrink_iters: int = 4, seed: int = 0, baseline: bool = True) -> dict:
    """params: [{pointer, lo, hi, integer?, label?}]; lo is re-checked to be the least disturbing end. Returns findings."""
    params = orient(base, params)
    tested = []

    def run_many(values_list, n_seeds=seeds, phase=""):
        """Evaluate a whole population in one batch. Returns [(spec or None, record)] in input order."""
        if phase:
            job.phase = phase
        out, ok = [], []
        for values in values_list:
            try:
                out.append((with_values(base, params, values), None)); ok.append(len(out) - 1)
            except ScenarioRejected as e:
                out.append((None, {"rejected": e.messages[0]["message"]}))
        stats = evaluate_many(job, [out[i][0] for i in ok], list(range(n_seeds))) if ok else []
        for i, st in zip(ok, stats):
            spec = out[i][0]
            rec = {"values": [round(v, 4) for v in values_list[i]], "rate": round(st["rate"], 4), "mean_score": round(st["mean_score"], 4),
                   "size": scenario_size(spec)}
            tested.append(rec)
            out[i] = (spec, rec)
        return out

    def run(values, n_seeds=seeds, phase=""):
        return run_many([values], n_seeds, phase)[0]

    def search(kind: str):
        best = None
        if kind == "cmaes":
            es = CMAES(len(params), popsize, seed)
            for g in range(generations):
                X = es.ask()
                f = []
                for _, rec in run_many([_to_values(x, params) for x in X], phase=f"CMA-ES generation {g + 1}/{generations}"):
                    f.append(10.0 if "rejected" in rec else objective(rec, rec["size"]))
                    if "rejected" not in rec and rec["rate"] >= FAIL_RATE and (best is None or rec["size"] < best["size"]):
                        best = rec
                es.tell(X, np.array(f))
        else:
            rng = np.random.default_rng(seed + 1000)
            cands = [[p["lo"] + float(rng.random()) * (p["hi"] - p["lo"]) for p in params] for _ in range(popsize * generations)]
            for _, rec in run_many(cands, phase=f"random baseline: {len(cands)} candidates (same budget as CMA-ES)"):
                if "rejected" not in rec and rec["rate"] >= FAIL_RATE and (best is None or rec["size"] < best["size"]):
                    best = rec
        return best

    job.done = 0                     # progress is per probe (autopilot runs several probes in one job)
    job.total = (2 if baseline else 1) * popsize * generations * seeds + shrink_iters * len(params) * 8 + 16
    best = search("cmaes")
    base_best = search("random") if baseline else None
    out = {"params": params, "budget": {"popsize": popsize, "generations": generations, "seeds_per_candidate": seeds},
           "cmaes_best": best, "random_best": base_best, "fail_rate_threshold": FAIL_RATE}
    if best is None:
        out["finding"] = None
        out["tested"] = len(tested)
        return out
    # shrink: per parameter, bisect toward the least-disturbing end while the knock-down rate stays >= threshold (8 seeds)
    vals = list(best["values"])
    for i, p in enumerate(params):
        lo, hi = p["lo"], vals[i]
        for _ in range(shrink_iters):
            mid = (lo + hi) / 2
            trial = list(vals); trial[i] = mid
            _, rec = run(trial, n_seeds=8, phase=f"shrinking {p.get('label', p['pointer'])}")
            if rec and "rejected" not in rec and rec["rate"] >= FAIL_RATE:
                hi = mid; vals = trial
            else:
                lo = mid
    spec, _ = run(vals, n_seeds=8)
    job.phase = "confirming the minimal failure on 16 replay-checked seeds"
    conf = evaluate(job, spec, list(range(100, 116)), write=True)
    out["finding"] = {"values": [round(v, 4) for v in vals], "size": scenario_size(spec), "spec": spec,
                      "confirm": {k: conf[k] for k in ("n", "knocked_down", "rate", "upright_at_end")}, "confirm_runs": conf["runs"],
                      "confirmed": conf["rate"] >= CONFIRM_RATE, "confirm_rule": f"knocked down in >= {CONFIRM_RATE:.0%} of 16 new seeds"}
    out["tested"] = len(tested)
    return out
