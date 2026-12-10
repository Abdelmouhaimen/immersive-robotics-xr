"""First-demonstration protocol (docs/validation/TEST_STRATEGY.md section 5; the M-07 gate).

Blocks A-C are scripted and run here on worker processes. Blocks D and E come from guided headset trials recorded in
live-bench sessions (`protocol_start` in server/sandbox.py). F replays the strongest non-saturated embodied push as a
`force_profile` test case. G re-executes everything. H summarises the headset session. Every number in the report is
computed from the listed runs and sessions; `scripts/recompute_protocol.py` recomputes the headline numbers
independently from the raw files.

The fixed conditions below were set on 2026-11-28, before the protocol was first run, and are copied into
TEST_STRATEGY section 5.1. Changing any of them is a new protocol version.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import time
from pathlib import Path

import numpy as np

from ..paths import RUNS
from ..robots import microduck as robot
from ..scenario import load_scenario
from ..sim.runtime import uuid7
from .report import Z95, build_report, summary, wilson
from .runs import _replay_job, _trial_job
from .suites import _base, _push, _with

PROTOCOL = {
    "protocol_id": "first-demo",
    "version": "1.1.0",
    "fixed_on": "2026-11-28",
    "amendments": ["1.1.0 (2026-11-28, owner decision DEC-023, made after the first device run in which block E registered 6/10): "
                   "block E (controller) is optional and reported when run; 'embodied input usable' scores block D only."],
    "seeds": list(range(1000, 1020)),                    # not the pilot's seeds (0-59): the outcome is not known in advance
    "policy_id": "velstand",
    "command_forward_mps": 0.2,
    "nominal_duration_s": 20.0,
    "pulse": {"start_s": 2.0, "duration_s": 0.2, "start_jitter_s": 0.25, "trial_duration_s": 8.0, "body": "trunk_base",
              "frame": "robot_heading"},
    "magnitudes_n": {"right": [1.0, 3.0, 4.0, 5.0, 6.0, 8.0], "left": [1.0, 1.5, 2.0, 3.0, 4.0, 6.0]},
    "sides": ["right", "left"],
    "range_basis": ("pilot 2026-11-28, same timing, seeds 0-59 (light mode, not runs): right 1 N 0/40, 1.5 N 0/40, 2 N 1/60, "
                    "3 N 1/60, 4 N 3/20, 5 N 6/20, 6 N 15/20, 8 N 60/60; left 1 N 0/40, 1.5 N 0/60, 2 N 12/20, 3 N 19/20, "
                    "4 N 14/20, 6 N 60/60. Pushes from the left knock the robot down at much lower force at this timing."),
    "low_friction": {"friction_mu": 0.4, "magnitudes_n": [4.0, 5.0, 6.0], "side": "right"},
    "embodied": {"trials_per_block": 10, "registration_threshold": 0.8, "scored_blocks": ["D"], "optional_blocks": ["E"], "sustained_window_s": 0.1,
                 "sustained_ceiling_factor": 1.05},
    "detector": "microduck-default (robot manifest fall_detector)",
}
SUITE_ID = "protocol-first-demo"
OUT = RUNS / "protocol"


# ---------------------------------------------------------------------------------------------------- scripted blocks
def scripted_specs() -> list[tuple[str, dict, dict]]:
    """[(block, meta, validated spec)] for blocks A, B and C."""
    P, pl = PROTOCOL, PROTOCOL["pulse"]
    cmd = (P["command_forward_mps"], 0.0, 0.0)
    out = [("A", {"label": "nominal"}, _base("protocol-a-nominal", "Protocol A: nominal walk 20 s", duration=P["nominal_duration_s"], cmd=cmd))]
    for side in P["sides"]:
        for n in P["magnitudes_n"][side]:
            sid = f"protocol-b-{side}-{n:g}n"
            spec = _with(_base(sid, f"Protocol B: {n:g} N for {pl['duration_s']} s from the {side}", duration=pl["trial_duration_s"], cmd=cmd),
                         _push(side, n, start=pl["start_s"], dur=pl["duration_s"]), jitter=pl["start_jitter_s"])
            out.append(("B", {"side": side, "magnitude_n": n}, spec))
    lf = P["low_friction"]
    for n in lf["magnitudes_n"]:
        sid = f"protocol-c-{lf['side']}-{n:g}n-mu{lf['friction_mu']:g}"
        spec = _with(_base(sid, f"Protocol C: {n:g} N from the {lf['side']} on friction {lf['friction_mu']:g}", duration=pl["trial_duration_s"],
                           mu=lf["friction_mu"], cmd=cmd), _push(lf["side"], n, start=pl["start_s"], dur=pl["duration_s"]), jitter=pl["start_jitter_s"])
        out.append(("C", {"side": lf["side"], "magnitude_n": n, "friction_mu": lf["friction_mu"]}, spec))
    return [(b, m, load_scenario(s)) for b, m, s in out]


def _workers(n: int) -> int:
    return max(1, min(n, (os.cpu_count() or 2) - 2))


def _pool_map(fn, jobs: list, progress=None, label: str = "") -> list:
    out = [None] * len(jobs)
    if not jobs:
        return out
    with mp.get_context("spawn").Pool(_workers(len(jobs))) as pool:
        for i, r in enumerate(pool.imap(fn, jobs, chunksize=1)):
            out[i] = r
            if progress:
                progress(label, i + 1, len(jobs))
    return out


def run_specs(specs: list[dict], seeds: list[int], progress=None, label: str = "running") -> list[list[dict]]:
    """All (spec, seed) trials on one pool; returns manifests grouped per spec, in seed order."""
    jobs = [(spec, s, i, SUITE_ID, str(RUNS), True) for spec in specs for i, s in enumerate(seeds)]
    flat = _pool_map(_trial_job, jobs, progress, label)
    return [flat[k * len(seeds):(k + 1) * len(seeds)] for k in range(len(specs))]


def replay_all(manifests: list[dict], progress=None) -> dict[str, str]:
    """Block G for runs: re-execute each from scenario + seed; persist the verdict next to the (immutable) manifest."""
    jobs = [(m["run_id"], str(RUNS)) for m in manifests]
    verdicts = dict(_pool_map(_replay_job, jobs, progress, "re-executing runs"))
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for m in manifests:
        v = verdicts[m["run_id"]]
        m["artifacts"]["replay_verified"] = v
        (RUNS / m["run_id"] / "replay_check.json").write_text(json.dumps(
            {"verdict": v, "checked_at": now, "method": "re-execution from scenario.json + seed; final-state digest compared"}) + "\n")
    return verdicts


def _rate(ms: list[dict]) -> dict:
    n, k = len(ms), sum(1 for m in ms if m["outcome"]["fell"])
    lo, hi = wilson(k, n)
    rec = [m["outcome"]["recovery_time_s"] for m in ms if "recovery_time_s" in m["outcome"]]
    return {"n": n, "falls": k, "fall_rate": round(k / n, 4) if n else None,
            "ci95": [round(lo, 4), round(hi, 4)], "recovery_time_s": summary(rec),
            "upright_at_end": sum(1 for m in ms if m["outcome"].get("upright_at_end")), "run_ids": [m["run_id"] for m in ms]}


def fit_x50(points: list[tuple[float, int]]) -> dict:
    """Logistic fit P(fall) = 1 / (1 + exp(-(b0 + b1 x))) by maximum likelihood (Newton, tiny ridge so complete
    separation stays finite); x50 = -b0/b1 with a delta-method 95 % interval. Separation is reported, not hidden."""
    x = np.array([p[0] for p in points], dtype=float)
    y = np.array([p[1] for p in points], dtype=float)
    if y.min() == y.max():
        return {"x50_n": None, "note": "all outcomes identical: no 50 % point inside the tested range"}
    X = np.column_stack([np.ones_like(x), x])
    b = np.zeros(2)
    ridge = np.diag([0.0, 1e-4])
    for _ in range(100):
        p = 1 / (1 + np.exp(-(X @ b)))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + ridge
        g = X.T @ (y - p) - ridge @ b
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-10:
            break
    p = 1 / (1 + np.exp(-(X @ b)))
    cov = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]) + ridge)
    x50 = -b[0] / b[1]
    grad = np.array([-1 / b[1], b[0] / b[1] ** 2])
    se = float(np.sqrt(grad @ cov @ grad))
    lo_all = x[y == 0].max() < x[y == 1].min()
    return {"x50_n": round(float(x50), 3), "ci95_n": [round(float(x50 - Z95 * se), 3), round(float(x50 + Z95 * se), 3)],
            "slope_per_n": round(float(b[1]), 4), "method": "logistic MLE (Newton), delta-method interval",
            "complete_separation": bool(lo_all)}


def graded(rows: list[dict]) -> tuple[bool, str]:
    """Block B success measure: 0 at the lowest magnitude, 1 at the highest, non-decreasing within interval overlap."""
    rates = [r["fall_rate"] for r in rows]
    if rates[0] != 0.0 or rates[-1] != 1.0:
        return False, f"lowest {rates[0]:.2f}, highest {rates[-1]:.2f} (needs 0 and 1)"
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if rows[j]["fall_rate"] < rows[i]["fall_rate"] and rows[j]["ci95"][1] < rows[i]["ci95"][0]:
                return False, f"{rows[j]['magnitude_n']:g} N falls less than {rows[i]['magnitude_n']:g} N beyond interval overlap"
    return True, "0 at the lowest, 1 at the highest, non-decreasing within interval overlap"


# ---------------------------------------------------------------------------------------------------- embodied blocks
def load_session(session_id: str) -> dict:
    rd = RUNS / "sandbox" / session_id
    if rd.parent != (RUNS / "sandbox") or not (rd / "session.json").is_file():
        raise FileNotFoundError(f"no saved live-bench session {session_id}")
    rec = json.loads((rd / "session.json").read_text())
    rec["_pushes"] = json.loads((rd / "pushes.json").read_text()) if (rd / "pushes.json").is_file() else []
    lines = (rd / "journal.jsonl").read_text().splitlines()
    rec["_journal_estops"] = [json.loads(line) for line in lines if '"type":"estop"' in line]
    # block attempts (protocol_start ... protocol_done | protocol_aborted | next start | end of session)
    attempts, cur = [], None
    for line in lines:
        if '"type":"protocol_' not in line:
            continue
        e = json.loads(line)
        if e["type"] == "protocol_start":
            if cur:
                cur.update(end_step=e["step"], status="superseded")
                attempts.append(cur)
            cur = {"block": e["block"], "start_step": e["step"], "end_step": None, "status": "open"}
        elif cur and e["type"] in ("protocol_done", "protocol_aborted"):
            cur.update(end_step=e["step"], status="completed" if e["type"] == "protocol_done" else "aborted")
            attempts.append(cur)
            cur = None
    if cur:
        cur.update(end_step=rec["steps"], status="unfinished")
        attempts.append(cur)
    rec["_attempts"] = attempts
    return rec


def _sustained_peak(push: dict) -> float:
    w = max(1, round(PROTOCOL["embodied"]["sustained_window_s"] / (robot.TIMESTEP * robot.DECIMATION)))
    n = np.array([np.linalg.norm(s["force_world_n"]) for s in push["samples"]])
    w = min(w, len(n))
    return float(np.convolve(n, np.ones(w) / w, mode="valid").max()) if len(n) else 0.0


def embodied_block(sessions: list[dict], block: str) -> dict:
    """Blocks D (hand) and E (controller): per trial, the registered push and its measures."""
    trials, pushes, unscored = [], {}, []
    for rec in sessions:
        for p in rec["_pushes"]:
            pushes[p["push_id"]] = (rec["session_id"], p)
        att = [a for a in rec.get("_attempts", []) if a["block"] == block]
        done = [a for a in att if a["status"] == "completed"]
        scored = done[-1] if done else None                     # the last COMPLETED attempt of the block is scored
        for t in rec.get("protocol_trials", []):
            if t["block"] != block:
                continue
            a = next((a for a in att if a["start_step"] <= t["start_step"] <= (a["end_step"] or 10 ** 12)), None)
            if not att or a is scored:
                trials.append((rec["session_id"], t))
            else:
                unscored.append({"session_id": rec["session_id"], "trial": t["trial"], "registered": bool(t["registered"]),
                                 "attempt_status": a["status"] if a else "unknown", "attempt_start_step": a["start_step"] if a else None})
    rows = []
    for sid, t in trials:
        row = {"session_id": sid, "trial": t["trial"], "registered": bool(t["registered"]), "timeout": bool(t.get("timeout")),
               "other_source_pushes": t.get("other_source_pushes", 0), "extra_pushes": t.get("extra_pushes", 0)}
        if t.get("push_id") and t["push_id"] in pushes:
            _, p = pushes[t["push_id"]]
            row.update({k: p.get(k) for k in ("push_id", "proxy_id", "peak_force_est_n", "mean_force_est_n", "impulse_est_n_s", "duration_s",
                                              "outcome", "recovery_time_s", "input_age_ms_mean", "input_age_ms_max", "tracking_gap_steps",
                                              "saturated_steps", "rate_limited_steps", "bodies", "contact_mapping", "label")})
            row["sustained_peak_est_n"] = round(_sustained_peak(p), 3)
        rows.append(row)
    n = len(rows)
    reg = sum(r["registered"] for r in rows)
    lo, hi = wilson(reg, n) if n else (0.0, 1.0)
    return {"block": block, "source": "hand" if block == "D" else "controller", "trials": rows, "unscored_trials": unscored,
            "scoring_rule": "the last completed 10-trial attempt per block is scored; trials of stopped or superseded attempts are listed, not scored "
                            "(rule written 2026-11-28 after the first device run; it changed no pass/fail outcome there)",
            "n_trials": n, "registered": reg,
            "registration_rate": round(reg / n, 4) if n else None, "registration_ci95": [round(lo, 4), round(hi, 4)],
            "knocked_down": sum(1 for r in rows if r.get("outcome") == "knocked_down")}


def pick_captured(blocks: list[dict]) -> tuple[str, dict, str] | None:
    """Block F: the strongest non-saturated registered push from D or E (by estimated peak force)."""
    cand = [(r["session_id"], r) for b in blocks for r in b["trials"] if r.get("push_id")]
    if not cand:
        return None
    clean = [c for c in cand if not c[1]["saturated_steps"]]
    pool, note = (clean, "strongest non-saturated push") if clean else (cand, "every push saturated: strongest push used, flagged")
    sid, row = max(pool, key=lambda c: c[1]["peak_force_est_n"])
    return sid, row, note


def session_quality(sessions: list[dict]) -> dict:
    """Block H from the link statistics the headset reported (and the host stored) during each session."""
    out = []
    for rec in sessions:
        ls = rec.get("link_stats") or {}
        # each immersive entry restarts the client's histogram: sum the last report of every entry
        segs, prev = [], None
        for h in [x["stats"] for x in rec.get("link_stats_history", [])] + ([ls] if ls else []):
            ft = h.get("frames_total")
            if ft is None:
                continue
            if prev is not None and ft < prev.get("frames_total", 0):
                segs.append(prev)
            prev = h
        if prev is not None:
            segs.append(prev)
        hist = [sum(col) for col in zip(*[h["frame_interval_hist_ms"] for h in segs if h.get("frame_interval_hist_ms")])] if segs else []
        fr = {}
        if hist and sum(hist):
            centres = np.arange(len(hist)) + 0.5
            ints = np.repeat(centres, hist)
            fr = {"frames": int(sum(hist)), "median_fps": round(float(1000 / np.median(ints)), 1),
                  "p1_fps": round(float(1000 / np.percentile(ints, 99)), 1),
                  "frames_over_20ms": int(sum(hist[20:])), "immersive_entries": len(segs),
                  "note": "from 1 ms frame-interval bins, summed over every immersive entry of the session"}
        hist_lat = [h["stats"] for h in rec.get("link_stats_history", []) if h.get("stats", {}).get("input_to_ack_ms_median") is not None]
        lat = {}
        if hist_lat:
            lat = {"median_of_window_medians_ms": round(float(np.median([h["input_to_ack_ms_median"] for h in hist_lat])), 1),
                   "worst_window_p95_ms": round(float(max(h["input_to_ack_ms_p95"] for h in hist_lat)), 1),
                   "clock_uncertainty_ms_max": round(float(max(h.get("clock_uncertainty_ms") or 0 for h in hist_lat)), 2),
                   "windows": len(hist_lat), "note": "input-to-ack round trip, 60 s windows reported every 5 s"}
        elif ls.get("input_to_ack_ms_median") is not None:
            lat = {"last_window_median_ms": ls["input_to_ack_ms_median"], "last_window_p95_ms": ls["input_to_ack_ms_p95"],
                   "clock_uncertainty_ms": ls.get("clock_uncertainty_ms"), "note": "last 60 s window only (no history recorded)"}
        out.append({"session_id": rec["session_id"], "source_device": rec["xr_input"].get("source_device"),
                    "user_agent": ls.get("user_agent"), "xr_samples": rec["xr_input"]["received"], "xr_rejected": rec["xr_input"]["rejected"],
                    "schema_checked": rec["xr_input"]["schema_checked"], "schema_failed": rec["xr_input"]["schema_failed"],
                    "frame_rate": fr, "latency": lat,
                    "rates_hz": {k: ls.get(k) for k in ("input_rate_hz", "snapshot_rate_hz", "xr_frame_rate_hz")},
                    "hand_update_rate_hz": ls.get("hand_update_rate_hz"), "tracking_lost_frames": ls.get("tracking_lost_frames"),
                    "stall_episodes": ls.get("stall_episodes"),
                    "disconnects": sum(1 for e in rec["_journal_estops"] if e.get("reason") == "client_disconnect"),
                    "host_overruns": rec.get("overruns"), "steps": rec["steps"],
                    "interaction_events": rec.get("interaction_event_counts", {})})
    return {"sessions": out}


# ---------------------------------------------------------------------------------------------------- the protocol
def run_protocol(session_ids: list[str] | None = None, device: dict | None = None, progress=None) -> dict:
    """Run blocks A-C (+F if a session gives a push), re-execute everything (G), and write the report."""
    from ..server.sandbox import capture_spec, replay_session

    t0 = time.time()
    if device is None and (OUT / "device.json").is_file():          # written by `scripts/quest_usb.py info > runs/protocol/device.json`
        device = json.loads((OUT / "device.json").read_text())
    pid = uuid7()
    out_dir = OUT / pid
    out_dir.mkdir(parents=True, exist_ok=False)
    P = PROTOCOL
    seeds = P["seeds"]
    specs = scripted_specs()
    groups = run_specs([s for _, _, s in specs], seeds, progress, "scripted blocks A-C")
    by_block: dict[str, list] = {"A": [], "B": [], "C": []}
    for (blk, meta, spec), ms in zip(specs, groups):
        by_block[blk].append((meta, spec, ms))

    sessions = [load_session(s) for s in (session_ids or [])]
    D, E = embodied_block(sessions, "D"), embodied_block(sessions, "E")
    F = None
    pick = pick_captured([D, E])
    f_ms: list[dict] = []
    if pick:
        sid, row, note = pick
        rec = next(r for r in sessions if r["session_id"] == sid)
        push = next(p for p in rec["_pushes"] if p["push_id"] == row["push_id"])
        spec = load_scenario(capture_spec(sid, push))
        f_ms = run_specs([spec], seeds, progress, "block F: captured push")[0]
        F = {"from_session": sid, "push_id": row["push_id"], "selection": note, "peak_force_est_n": row["peak_force_est_n"],
             "impulse_est_n_s": row["impulse_est_n_s"], "scenario_id": spec["scenario_id"], **_rate(f_ms),
             "label": "replayed-embodied (open-loop replay of ESTIMATED contact forces)"}

    all_ms = [m for blk in ("A", "B", "C") for _, _, ms in by_block[blk] for m in ms] + f_ms
    verdicts = replay_all(all_ms, progress)
    emb_replay = []
    for i, rec in enumerate(sessions):
        r = replay_session(rec["session_id"])
        emb_replay.append({"session_id": rec["session_id"], "identical": bool(r["identical"]), "steps": r["steps"],
                           "reason": r.get("reason")})
        if progress:
            progress("re-executing headset sessions", i + 1, len(sessions))

    # ---- tables
    A = {"scenario_id": "protocol-a-nominal", **_rate(by_block["A"][0][2])}
    trk = [m["outcome"].get("velocity_tracking_rmse_mps") for m in by_block["A"][0][2] if "velocity_tracking_rmse_mps" in m["outcome"]]
    A["velocity_tracking_rmse_mps"] = summary(trk)
    B = {}
    for side in P["sides"]:
        rows = [{"magnitude_n": meta["magnitude_n"], "impulse_n_s": round(meta["magnitude_n"] * P["pulse"]["duration_s"], 3), **_rate(ms)}
                for meta, _, ms in by_block["B"] if meta["side"] == side]
        pts = [(meta["magnitude_n"], int(m["outcome"]["fell"])) for meta, _, ms in by_block["B"] if meta["side"] == side for m in ms]
        ok, why = graded(rows)
        B[side] = {"rows": rows, "fit": fit_x50(pts), "graded": ok, "graded_note": why}
    C = {"friction_mu": P["low_friction"]["friction_mu"], "side": P["low_friction"]["side"],
         "rows": [{"magnitude_n": meta["magnitude_n"], **_rate(ms)} for meta, _, ms in by_block["C"]],
         "compare_to_block_B": [{"magnitude_n": r["magnitude_n"], "fall_rate": r["fall_rate"], "ci95": r["ci95"]}
                                for r in B[P["low_friction"]["side"]]["rows"] if r["magnitude_n"] in P["low_friction"]["magnitudes_n"]]}
    scripted_ids = [m["run_id"] for blk in ("A", "B", "C") for _, _, ms in by_block[blk] for m in ms]
    G = {"scripted_runs": len(scripted_ids), "scripted_bitwise": sum(verdicts[r] == "bitwise_match" for r in scripted_ids),
         "captured_runs": len(f_ms), "captured_bitwise": sum(verdicts[m["run_id"]] == "bitwise_match" for m in f_ms),
         "sessions": emb_replay, "sessions_identical": sum(e["identical"] for e in emb_replay)}
    H = session_quality(sessions)

    # ---- success measures (TEST_STRATEGY 5.3)
    fmax = float(robot.robot_manifest()["bounds_profile"]["max_external_force_n"])
    from ..interaction.proxies import load_mapping_ref
    measures = []

    def add(mid, name, condition, status, value):
        measures.append({"id": mid, "measure": name, "pass_condition": condition, "status": status, "value": value})

    add("baseline", "Baseline is meaningful", "Block A: 0 falls in 20", "PASS" if A["falls"] == 0 else "FAIL", f"{A['falls']}/{A['n']} falls")
    gr = all(B[s]["graded"] for s in P["sides"])
    add("graded", "Disturbance has a graded effect", "Block B per side: 0 at lowest, 1 at highest, non-decreasing within interval overlap",
        "PASS" if gr else "FAIL", "; ".join(f"{s}: {B[s]['graded_note']}" for s in P["sides"]))
    allg = G["scripted_bitwise"] == G["scripted_runs"]
    add("scripted_repeat", "Scripted repeatability", "Block G: 100 % bitwise matches for scripted runs", "PASS" if allg else "FAIL",
        f"{G['scripted_bitwise']}/{G['scripted_runs']} bitwise")
    if sessions:
        okE = G["sessions_identical"] == len(sessions) and G["captured_bitwise"] == G["captured_runs"]
        add("embodied_reexec", "Embodied re-executability", "Block G: 100 % bitwise matches for embodied sessions and captured-push runs",
            "PASS" if okE else "FAIL", f"sessions {G['sessions_identical']}/{len(sessions)} identical; captured runs {G['captured_bitwise']}/{G['captured_runs']} bitwise")
    else:
        add("embodied_reexec", "Embodied re-executability", "Block G for embodied runs", "NOT_RUN", "no headset session given")
    thr = P["embodied"]["registration_threshold"]
    worst = []
    for b in (D, E):
        for r in b["trials"]:
            if r.get("push_id"):
                mp_ = load_mapping_ref(r["contact_mapping"])
                cpl = mp_["coupling"]["max_force_n"] if mp_ else fmax
                mass = max(p["mass_kg"] for p in mp_["proxies"]) if mp_ else 0.05
                vmax = mp_["safety"]["max_target_speed_mps"] if mp_ else 1.0
                bound = cpl + mass * vmax * 2 / (robot.TIMESTEP * robot.DECIMATION)
                worst.append((r["sustained_peak_est_n"], cpl * P["embodied"]["sustained_ceiling_factor"], r["peak_force_est_n"], bound))
    scored = {"D": D, "E": E}
    need = [scored[k] for k in P["embodied"]["scored_blocks"]]
    if all(b["n_trials"] for b in need):
        reg_ok = all(b["registration_rate"] >= thr for b in need)
        force_ok = all(s <= c and p <= b for s, c, p, b in worst)          # force bounds: every push made, scored block or not
        opt = "; ".join(f"{k} {scored[k]['registered']}/{scored[k]['n_trials']} (optional, not scored)" if scored[k]["n_trials"]
                        else f"{k} not run (optional)" for k in P["embodied"]["optional_blocks"])
        add("embodied_usable", "Embodied input usable",
            f"Block(s) {', '.join(P['embodied']['scored_blocks'])}: registration >= {thr:.0%}; every push: sustained (0.1 s) force <= ceiling + 5 %, "
            f"per-step peak <= ceiling + proxy momentum bound",
            "PASS" if reg_ok and force_ok else "FAIL",
            ", ".join(f"{b['block']} {b['registered']}/{b['n_trials']}" for b in need) + f"; {opt}; max sustained "
            f"{max((w[0] for w in worst), default=0):.2f} N; max peak {max((w[2] for w in worst), default=0):.2f} N")
    else:
        add("embodied_usable", "Embodied input usable", f"Block(s) {', '.join(P['embodied']['scored_blocks'])}: registration >= {thr:.0%}", "NOT_RUN",
            ", ".join(f"{b['block']} trials {b['n_trials']}" for b in need))
    peaks = [r["peak_force_est_n"] for b in (D, E) for r in b["trials"] if r.get("push_id")]
    lo_b = min(min(v) for v in P["magnitudes_n"].values())
    hi_b = max(max(v) for v in P["magnitudes_n"].values())
    plaus = [{"block": b["block"], "trial": r["trial"], "impulse_est_n_s": r["impulse_est_n_s"], "peak_force_est_n": r["peak_force_est_n"],
              "outcome": r["outcome"]} for b in (D, E) for r in b["trials"] if r.get("push_id")]
    add("plausible", "Estimated forces are plausible", f"Embodied peaks inside Block B's range ({lo_b:g}-{hi_b:g} N); outcomes vs Block B, descriptive",
        "DESCRIPTIVE" if peaks else "NOT_RUN",
        f"{sum(lo_b <= p <= hi_b for p in peaks)}/{len(peaks)} embodied peaks inside {lo_b:g}-{hi_b:g} N" if peaks else "no embodied pushes")
    has_quality = bool(H["sessions"]) and all(s["latency"] and s["frame_rate"] for s in H["sessions"])
    add("transparency", "Transparency", "Report has tracking-gap and latency statistics, the estimated label on every embodied force, policy origin, caveats",
        "PASS" if has_quality and all(r.get("label") == "ESTIMATED" for b in (D, E) for r in b["trials"] if r.get("push_id")) else
        ("NOT_RUN" if not sessions else "FAIL"),
        "session quality present" if has_quality else "session quality incomplete (frame histogram or latency history missing)")
    add("honesty", "Honesty check", "A reviewer finds no statement exceeding proof level P5", "NEEDS_REVIEWER", "to be signed by the reviewer")

    on_quest = bool(sessions) and all(s["source_device"] == "quest3" for s in H["sessions"])
    every = all(m["status"] in ("PASS", "DESCRIPTIVE", "NEEDS_REVIEWER") for m in measures)
    proof = ("P5_embodied_on_device" if on_quest and device and every else
             "P4_repeatable_evaluation" if allg else "P3_bounded_disturbance_logged")
    policy = robot.policy_manifest(P["policy_id"])
    caveats = [
        "Embodied forces are model-based estimates from the contact mapping (virtual-coupled proxy), never measurements of a hand.",
        "Scripted blocks walk at 0.2 m/s; embodied blocks push a robot standing on the bench (command 0). Comparisons between them are descriptive.",
        "Block F is an open-loop replay of a recorded contact force history at the trunk; a live contact eases off as the robot yields, the replay does not.",
        "Policies are upstream pre-trained (Pollen Robotics); nothing in this report was trained by this system.",
        "Simulation only (MuJoCo with the BAM actuator model). Fall rates do not transfer to the physical robot.",
        f"20 seeds per condition: the 95 % intervals show how coarse each estimate is; no fine distinctions are supported.",
    ] + [f"Protocol amendment {a}" for a in P.get("amendments", [])]
    if not on_quest:
        caveats.append("No embodied block on a real Quest 3 is included: device items are NOT_RUN and the proof level stays below P5.")
    if device is None:
        caveats.append("No device record (headset OS and browser versions) was given; P5 needs one.")
    report = {
        "schema": "irsp-protocol-report/1", "protocol_report_id": pid, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "protocol": P, "policy": {"policy_id": P["policy_id"], "digest": policy["digest"], "origin_kind": policy["origin"]["kind"]},
        "robot_model_digest": robot.robot_manifest()["model_digest"], "device": device,
        "blocks": {"A": A, "B": B, "C": C, "D": D, "E": E, "F": F, "G": G, "H": H},
        "success_measures": measures, "proof_level": proof, "caveats": caveats,
        "embodied_vs_scripted": plaus, "wall_time_s": round(time.time() - t0, 1),
        "run_ids": [m["run_id"] for m in all_ms], "session_ids": [s["session_id"] for s in sessions],
    }
    (out_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    (out_dir / "report.md").write_text(render_markdown(report))
    ev = build_report(all_ms, "First-demonstration protocol: scripted and captured runs", verified={m["run_id"] for m in all_ms
                                                                                                      if verdicts[m["run_id"]] == "bitwise_match"})
    (out_dir / "evaluation_report.json").write_text(json.dumps(ev, indent=2) + "\n")
    return report


def list_reports() -> list[dict]:
    out = []
    for f in sorted(OUT.glob("*/report.json"), reverse=True):
        r = json.loads(f.read_text())
        out.append({"protocol_report_id": r["protocol_report_id"], "created_at": r["created_at"], "proof_level": r["proof_level"],
                    "sessions": len(r["session_ids"]), "statuses": {m["id"]: m["status"] for m in r["success_measures"]}})
    return out


def load_report(report_id: str) -> dict:
    f = (OUT / report_id / "report.json").resolve()
    if f.parent.parent != OUT.resolve() or not f.is_file():
        raise FileNotFoundError(report_id)
    return json.loads(f.read_text())


def render_markdown(r: dict) -> str:
    P, b = r["protocol"], r["blocks"]
    L = [f"# First-demonstration protocol report", "",
         f"Report `{r['protocol_report_id']}` · {r['created_at']} · protocol {P['protocol_id']}@{P['version']} · proof level **{r['proof_level']}**", "",
         f"Policy `{r['policy']['policy_id']}` ({r['policy']['origin_kind']}, digest {r['policy']['digest'][:12]}…), "
         f"robot model digest {r['robot_model_digest'][:12]}…", "", "## Success measures", "", "| Measure | Status | Value |", "|---|---|---|"]
    L += [f"| {m['measure']} | {m['status']} | {m['value']} |" for m in r["success_measures"]]
    A = b["A"]
    L += ["", "## Scripted blocks (exact forces)", "", f"**A. Nominal sanity:** {A['falls']}/{A['n']} falls "
          f"(95 % CI {A['ci95'][0]:.2f}-{A['ci95'][1]:.2f}).", ""]
    for side, s in b["B"].items():
        L += [f"**B. Force sweep from the {side}** ({P['pulse']['duration_s']} s pulse at {P['pulse']['start_s']} ± {P['pulse']['start_jitter_s']} s):", "",
              "| Force | Impulse | Falls | Fall rate (95 % CI) | Recovery median |", "|---|---|---|---|---|"]
        L += [f"| {row['magnitude_n']:g} N | {row['impulse_n_s']:g} N·s | {row['falls']}/{row['n']} | {row['fall_rate']:.2f} ({row['ci95'][0]:.2f}-{row['ci95'][1]:.2f}) | "
              + (f"{row['recovery_time_s']['median']} s |" if row['recovery_time_s']['n'] else "– |") for row in s["rows"]]
        f = s["fit"]
        L += ["", f"50 %-fall force: {f['x50_n']} N (95 % CI {f.get('ci95_n')}){' — complete separation, interval approximate' if f.get('complete_separation') else ''}." if f.get("x50_n") is not None else f"50 %-fall force: {f['note']}", ""]
    C = b["C"]
    L += [f"**C. Low friction (mu {C['friction_mu']:g}, from the {C['side']}):**", "", "| Force | Falls | Fall rate (95 % CI) | Block B at mu 1.0 |", "|---|---|---|---|"]
    for row, cmp_ in zip(C["rows"], C["compare_to_block_B"]):
        L.append(f"| {row['magnitude_n']:g} N | {row['falls']}/{row['n']} | {row['fall_rate']:.2f} ({row['ci95'][0]:.2f}-{row['ci95'][1]:.2f}) | {cmp_['fall_rate']:.2f} |")
    L += ["", "## Embodied blocks (ESTIMATED contact forces)", ""]
    for key in ("D", "E"):
        blk = b[key]
        L += [f"**{key}. {blk['source'].capitalize()} pushes:** {blk['registered']}/{blk['n_trials']} registered, {blk['knocked_down']} knocked down.", ""]
        if blk["trials"]:
            L += ["| Trial | Registered | Peak (est.) | Sustained (est.) | Impulse (est.) | Outcome | Recovery | Input age | Gaps / sat. / rate-lim. steps |", "|---|---|---|---|---|---|---|---|---|"]
            for t in blk["trials"]:
                if t.get("push_id"):
                    L.append(f"| {t['trial']} | yes | {t['peak_force_est_n']:.2f} N | {t['sustained_peak_est_n']:.2f} N | {t['impulse_est_n_s']:.2f} N·s | "
                             f"{t['outcome']} | {t['recovery_time_s'] if t['recovery_time_s'] is not None else '–'} s | {t['input_age_ms_mean']} ms | "
                             f"{t['tracking_gap_steps']} / {t['saturated_steps']} / {t['rate_limited_steps']} |")
                else:
                    L.append(f"| {t['trial']} | no{' (timeout)' if t['timeout'] else ''} | – | – | – | – | – | – | – |")
            L.append("")
        if blk.get("unscored_trials"):
            L += [f"Not scored ({blk.get('scoring_rule', '')}): " + ", ".join(f"trial {u['trial']} of a {u['attempt_status']} attempt"
                                                                            for u in blk["unscored_trials"]) + ".", ""]
    F = b["F"]
    if F:
        L += [f"**F. Captured push as a test case** ({F['selection']}; peak {F['peak_force_est_n']:.2f} N est.): {F['falls']}/{F['n']} knocked down "
              f"({F['fall_rate']:.2f}, 95 % CI {F['ci95'][0]:.2f}-{F['ci95'][1]:.2f}). Row labelled {F['label']}.", ""]
    G = b["G"]
    L += ["## Replay integrity (G)", "", f"Scripted runs {G['scripted_bitwise']}/{G['scripted_runs']} bitwise; captured-push runs "
          f"{G['captured_bitwise']}/{G['captured_runs']}; headset sessions {G['sessions_identical']}/{len(G['sessions'])} identical.", "",
          "## Headset session quality (H)", ""]
    for s in b["H"]["sessions"]:
        fr, lat = s["frame_rate"], s["latency"]
        L.append(f"- Session `{s['session_id'][:8]}` ({s['source_device']}): {s['xr_samples']} XR samples, {s['xr_rejected']} rejected, "
                 f"schema {s['schema_failed']}/{s['schema_checked']} failed; frames median {fr.get('median_fps', '–')} fps, 1st percentile "
                 f"{fr.get('p1_fps', '–')} fps; latency {lat}; hand data {s['hand_update_rate_hz']}; stalls {s['stall_episodes']}, "
                 f"disconnects {s['disconnects']}, host overruns {s['host_overruns']} in {s['steps']} steps.")
    if r.get("device"):
        L += ["", f"Device record: {json.dumps(r['device'])}"]
    L += ["", "## Caveats", ""] + [f"- {c}" for c in r["caveats"]] + [""]
    return "\n".join(L)
