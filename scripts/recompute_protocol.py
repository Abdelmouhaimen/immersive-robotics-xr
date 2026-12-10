"""Independent re-computation of a first-demonstration protocol report (M-07 acceptance: "an independent
re-computation of the report matches").

Standard library only, and none of the project's code: it reads the raw files (each run's manifest.json and
replay_check.json, each live-bench session's session.json and pushes.json) and recomputes the headline numbers:
fall counts and 95 % Wilson intervals per scripted condition and for the captured push, embodied registration counts,
replay verdicts. It then compares them with report.json.

    uv run python scripts/recompute_protocol.py runs/protocol/<report_id>/report.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

Z = 1.959963984540054


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def main(path: str) -> int:
    rp = Path(path).resolve()
    rep = json.loads(rp.read_text(encoding="utf-8"))
    runs = rp.parent.parent.parent                      # runs/protocol/<id>/report.json -> runs/
    problems, checked = [], 0

    def check(what: str, mine, theirs, tol: float = 0.0):
        nonlocal checked
        checked += 1
        ok = (abs(mine - theirs) <= tol) if isinstance(mine, float) and isinstance(theirs, (int, float)) else mine == theirs
        if not ok:
            problems.append(f"{what}: recomputed {mine!r}, report says {theirs!r}")

    # scripted conditions and the captured push, from raw manifests
    by_scenario: dict[str, list[dict]] = {}
    verdicts = {}
    for rid in rep["run_ids"]:
        m = json.loads((runs / rid / "manifest.json").read_text(encoding="utf-8"))
        rc = runs / rid / "replay_check.json"
        verdicts[rid] = json.loads(rc.read_text(encoding="utf-8"))["verdict"] if rc.is_file() else "not_checked"
        by_scenario.setdefault(m["scenario"]["scenario_id"], []).append(m)

    def check_row(label: str, row: dict):
        ms = [m for rid in row["run_ids"] for m in by_scenario.get(_scenario_of(rid, by_scenario), []) if m["run_id"] == rid]
        n, k = len(ms), sum(1 for m in ms if m["outcome"]["fell"])
        lo, hi = wilson(k, n)
        check(f"{label} n", n, row["n"])
        check(f"{label} falls", k, row["falls"])
        check(f"{label} ci low", round(lo, 4), row["ci95"][0], 1e-4)
        check(f"{label} ci high", round(hi, 4), row["ci95"][1], 1e-4)

    b = rep["blocks"]
    check_row("A", b["A"])
    for side, s in b["B"].items():
        for row in s["rows"]:
            check_row(f"B {side} {row['magnitude_n']:g} N", row)
    for row in b["C"]["rows"]:
        check_row(f"C {row['magnitude_n']:g} N", row)
    if b.get("F"):
        check_row("F", b["F"])

    # replay integrity
    scripted = [rid for row in [b["A"]] + [r for s in b["B"].values() for r in s["rows"]] + b["C"]["rows"] for rid in row["run_ids"]]
    check("G scripted bitwise", sum(verdicts[r] == "bitwise_match" for r in scripted), b["G"]["scripted_bitwise"])
    if b.get("F"):
        check("G captured bitwise", sum(verdicts[r] == "bitwise_match" for r in b["F"]["run_ids"]), b["G"]["captured_bitwise"])

    # embodied registration, from the raw session files; scored = trials of the last protocol_start of the block
    # that ended in protocol_done (the report's stated rule), re-derived here from the journal
    for blk in ("D", "E"):
        n = reg = 0
        for sid in rep["session_ids"]:
            sd = runs / "sandbox" / sid
            sess = json.loads((sd / "session.json").read_text(encoding="utf-8"))
            starts, window = [], None
            for line in (sd / "journal.jsonl").read_text(encoding="utf-8").splitlines():
                if '"type":"protocol_' in line:
                    e = json.loads(line)
                    if e["type"] == "protocol_start":
                        starts.append([e["block"], e["step"], None, False])
                    elif e["type"] in ("protocol_done", "protocol_aborted") and starts and starts[-1][2] is None:
                        starts[-1][2], starts[-1][3] = e["step"], e["type"] == "protocol_done"
            done = [a for a in starts if a[0] == blk and a[3]]
            if done:
                window = (done[-1][1], done[-1][2])
            for t in sess.get("protocol_trials", []):
                if t["block"] == blk and (window is None and not starts or window and window[0] <= t["start_step"] <= window[1]):
                    n += 1
                    reg += bool(t["registered"])
        check(f"{blk} trials", n, b[blk]["n_trials"])
        check(f"{blk} registered", reg, b[blk]["registered"])
        pushes = {}
        for sid in rep["session_ids"]:
            pf = runs / "sandbox" / sid / "pushes.json"
            if pf.is_file():
                pushes.update({p["push_id"]: p for p in json.loads(pf.read_text(encoding="utf-8"))})
        for t in b[blk]["trials"]:
            if t.get("push_id"):
                p = pushes[t["push_id"]]
                peak = max(math.sqrt(sum(x * x for x in s["force_world_n"])) for s in p["samples"])
                check(f"{blk} trial {t['trial']} peak", round(peak, 3), t["peak_force_est_n"], 1.5e-3)
                check(f"{blk} trial {t['trial']} label", p["label"], "ESTIMATED")

    print(f"report {rep['protocol_report_id']}: {checked} numbers recomputed from raw files, {len(problems)} mismatches")
    for p in problems:
        print("  MISMATCH", p)
    return 1 if problems else 0


def _scenario_of(rid: str, by_scenario: dict) -> str:
    for sid, ms in by_scenario.items():
        if any(m["run_id"] == rid for m in ms):
            return sid
    return ""


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
