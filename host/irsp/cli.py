"""`irsp` command line - identical on Linux and Windows (ADR-0001).

    uv run irsp assets verify
    uv run irsp scenario check scenarios/examples/side-push.json
    uv run irsp eval run scenarios/examples/side-push.json --seeds 16 --replay-check
    uv run irsp eval replay <run_id>
    uv run irsp eval margin scenarios/examples/side-push.json --path /perturbations/0/magnitude_n --values 1,2,3,4,6 --seeds 16
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path


def _pointer_set(doc: dict, pointer: str, value: float) -> None:
    parts = [p for p in pointer.split("/") if p]
    cur = doc
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value


def _print_report(rep: dict) -> None:
    print(f"\n== {rep['title']}  (proof level: {rep['proof_level']})")
    for g in rep["groups"]:
        ci, uci = g["fall_rate_ci"], g["upright_at_end_ci"]
        print(f"  {g['scenario_id']} | policy {g['policy_id']} | {g['disturbance_kind']} | n={g['n_trials']}")
        print(f"    knocked down : {g['n_falls']}/{g['n_trials']} = {g['fall_rate']:.2f}  (95% CI {ci['low']:.2f}-{ci['high']:.2f})")
        print(f"    upright at end: {g['n_upright_at_end']}/{g['n_trials']} = {g['upright_at_end_rate']:.2f}  (95% CI {uci['low']:.2f}-{uci['high']:.2f})")
        if g["get_up_time_s"]["n"]:
            print(f"    get-up time  : median {g['get_up_time_s']['median']:.2f} s (n={g['get_up_time_s']['n']})")
        print(f"    max tilt     : median {g['max_tilt_rad']['median']*57.2958:.1f} deg, worst run {g['worst_run_id']}")
    for c in rep.get("excluded_runs", []):
        print(f"  excluded {c['run_id']}: {c['reason']}")
    print("  caveats:")
    for c in rep["caveats"]:
        print(f"   - {c}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="irsp", description="Immersive Robotics Simulation Platform (working name) - host")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("assets").add_subparsers(dest="sub", required=True)
    a.add_parser("verify", help="check robot assets and policies against manifests")
    a.add_parser("manifest", help="regenerate manifests from fetched upstream files")
    sc = sub.add_parser("scenario").add_subparsers(dest="sub", required=True)
    c = sc.add_parser("check", help="validate a scenario (schema, robot bounds, semantics)")
    c.add_argument("path")
    ev = sub.add_parser("eval").add_subparsers(dest="sub", required=True)
    r = ev.add_parser("run", help="run a scenario over seeds")
    r.add_argument("path")
    r.add_argument("--seeds", type=int, default=16)
    r.add_argument("--seed-base", type=int, default=0)
    r.add_argument("--workers", type=int, default=None)
    r.add_argument("--replay-check", action="store_true", help="re-execute every run and require a bitwise match")
    r.add_argument("--report", type=str, default=None, help="write the EvaluationReport JSON here")
    rp = ev.add_parser("replay", help="re-execute a run and compare")
    rp.add_argument("run_id")
    mg = ev.add_parser("margin", help="fall rate across values of one parameter (threshold search)")
    mg.add_argument("path")
    mg.add_argument("--param", required=True, help="JSON pointer, e.g. /perturbations/0/magnitude_n")
    mg.add_argument("--values", required=True, help="comma-separated values, ascending")
    mg.add_argument("--seeds", type=int, default=16)
    mg.add_argument("--workers", type=int, default=None)
    bd = sub.add_parser("bundle").add_subparsers(dest="sub", required=True)
    bv = bd.add_parser("verify", help="check a bundle's digests")
    bv.add_argument("path")
    bi = bd.add_parser("import", help="verify, import into runs/imported/<id>/ and re-execute every run")
    bi.add_argument("path")
    cl = sub.add_parser("clip", help="render a run to an MP4 (re-executes it)")
    cl.add_argument("run_id")
    cl.add_argument("--out", default=None)
    pr = sub.add_parser("protocol", help="first-demonstration protocol (M-07 gate, TEST_STRATEGY section 5)").add_subparsers(dest="sub", required=True)
    prr = pr.add_parser("run", help="run blocks A-C, add D-F/H from saved headset sessions, re-execute everything, write the report")
    prr.add_argument("--session", action="append", default=[], help="live-bench session id with guided trials (repeatable)")
    prr.add_argument("--device", default=None, help="device record JSON (e.g. the output of scripts/quest_usb.py info)")
    pr.add_parser("list", help="list protocol reports")
    prs = pr.add_parser("show", help="print a protocol report as Markdown")
    prs.add_argument("report_id")
    sv = sub.add_parser("serve", help="start the host web server (web lab at http://127.0.0.1:8765)")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--lan", action="store_true", help="LAN mode: HTTPS on all interfaces with a self-signed certificate and a pairing code (default: loopback, plain HTTP)")
    args = ap.parse_args(argv)

    if args.cmd == "bundle":
        from .evaluation.bundles import import_bundle, verify
        if args.sub == "verify":
            v = verify(Path(args.path)); print(json.dumps(v, indent=2)); return 0 if v["ok"] else 1
        try:
            r = import_bundle(Path(args.path))
        except ValueError:
            v = verify(Path(args.path))
            print(f"bundle refused, nothing imported: {len(v['digest_mismatch'])} digest mismatches, {len(v['unsafe_paths'])} unsafe paths, "
                  f"{len(v['unlisted_files'])} unlisted files", file=sys.stderr)
            return 1
        from .evaluation.runs import replay
        dest = Path(r["imported_to"])
        results = [replay(d.name, runs_dir=dest, write=False)["replay_verified"] for d in sorted(dest.iterdir()) if (d / "manifest.json").is_file()]
        print(f"imported {len(results)} runs to {dest}; re-execution: " + ", ".join(f"{v} x{results.count(v)}" for v in sorted(set(results))))
        return 0 if all(v in ("bitwise_match", "within_tolerance") for v in results) else 1

    if args.cmd == "protocol":
        from .evaluation import protocol as proto
        if args.sub == "list":
            print(json.dumps(proto.list_reports(), indent=2)); return 0
        if args.sub == "show":
            print(proto.render_markdown(proto.load_report(args.report_id))); return 0
        device = json.loads(Path(args.device).read_text()) if args.device else None
        last = {"label": None}

        def progress(label, done, total):
            if label != last["label"] or done == total or done % 20 == 0:
                print(f"  {label}: {done}/{total}", flush=True)
                last["label"] = label
        r = proto.run_protocol(args.session, device=device, progress=progress)
        for m in r["success_measures"]:
            print(f"{m['status']:>14}  {m['measure']}: {m['value']}")
        print(f"proof level {r['proof_level']}; report runs/protocol/{r['protocol_report_id']}/report.md ({r['wall_time_s']} s)")
        return 0 if all(m["status"] != "FAIL" for m in r["success_measures"]) else 1

    if args.cmd == "clip":
        from .evaluation.clip import render_clip
        r = render_clip(args.run_id, args.out)
        print(f"wrote {r['clip']} ({r['seconds']} s); re-execution identical to recorded run: {r['identical_to_recorded']}")
        return 0

    if args.cmd == "serve":
        import uvicorn
        if not args.lan:
            print(f"web lab: http://127.0.0.1:{args.port}")
            uvicorn.run("irsp.server.app:app", host="127.0.0.1", port=args.port, log_level="warning")
            return 0
        from .server import lan
        from .server.app import app as web_app
        ips = lan.lan_ipv4_addresses()
        code = lan.new_code()
        cert, key = lan.ensure_certificate(lan.LAN_DIR, ips)
        lan.STATE.enabled, lan.STATE.https, lan.STATE.code = True, True, code
        lan.STATE.urls = lan.pairing_urls(ips, args.port, code)
        lan.install_lan_guard(web_app, code)
        print(lan.instructions(args.port, ips, code), flush=True)
        uvicorn.run(web_app, host="0.0.0.0", port=args.port, log_level="warning",
                    ssl_certfile=str(cert), ssl_keyfile=str(key))
        return 0

    from .robots import microduck as robot
    from .scenario import ScenarioRejected, load_scenario

    if args.cmd == "assets":
        from .robots import registry
        rc = 0
        for rid in registry.MODULES:
            R = registry.get(rid)
            try:
                if args.sub == "manifest":
                    for p in R.build_manifests():
                        print("wrote", p)
                    continue
                print(f"{rid}: model digest", R.verify_assets())
                for pid in R.POLICY_IDS:
                    print(f"  policy {pid} digest", R.verify_policy(pid))
            except (RuntimeError, FileNotFoundError, OSError) as e:
                print(f"{rid}: NOT AVAILABLE ({str(e)[:160]})")
                rc = rc or (1 if rid == "microduck" else 0)
        return rc

    if args.cmd == "scenario":
        try:
            spec = load_scenario(args.path)
        except ScenarioRejected as e:
            print("REJECTED")
            for m in e.messages:
                lim = f" (limit {m['limit']}, got {m['value']})" if "limit" in m and "value" in m else ""
                print(f"  {m['path']}: {m['message']}{lim}")
            return 2
        print("VALID", spec["validation"]["spec_digest"])
        return 0

    from .evaluation.report import build_report, wilson
    from .evaluation.runs import replay, run_batch

    if args.sub == "run":
        try:
            spec = load_scenario(args.path)
        except ScenarioRejected as e:
            print("REJECTED:", e)
            return 2
        robot.verify_assets()
        robot.verify_policy(spec["robot"].get("policy_id", "velstand"))
        seeds = list(range(args.seed_base, args.seed_base + args.seeds))
        import time
        t0 = time.perf_counter()
        manifests = run_batch(spec, seeds, workers=args.workers)
        print(f"{len(manifests)} runs in {time.perf_counter() - t0:.1f} s -> runs/")
        verified = set()
        if args.replay_check:
            bad = []
            for m in manifests:
                rr = replay(m["run_id"], write=False)
                (verified.add(m["run_id"]) if rr["replay_verified"] == "bitwise_match" else bad.append(m["run_id"]))
            print(f"replay check: {len(verified)}/{len(manifests)} bitwise match" + (f"; MISMATCH {bad}" if bad else ""))
        rep = build_report(manifests, f"{spec['title']} - {len(seeds)} seeds", verified=verified)
        _print_report(rep)
        if args.report:
            Path(args.report).write_text(json.dumps(rep, indent=2) + "\n")
            print("report written to", args.report)
        return 0

    if args.sub == "replay":
        rr = replay(args.run_id)
        print(rr["replay_verified"], "->", rr["replay_run"].get("run_id", ""))
        return 0 if rr["replay_verified"] in ("bitwise_match", "within_tolerance") else 1

    if args.sub == "margin":
        base = json.loads(Path(args.path).read_text())
        values = [float(v) for v in args.values.split(",")]
        seeds = list(range(args.seeds))
        first = None
        print(f"{'value':>8}  knocked-down  rate   95% CI        upright-at-end")
        for v in values:
            doc = copy.deepcopy(base)
            _pointer_set(doc, args.param, v)
            try:
                spec = load_scenario(doc)
            except ScenarioRejected as e:
                print(f"{v:>8}  REJECTED: {e}")
                break
            res = run_batch(spec, seeds, workers=args.workers, write=False)
            k = sum(1 for r in res if r["outcome"]["fell"])
            up = sum(1 for r in res if r["outcome"]["upright_at_end"])
            lo, hi = wilson(k, len(res))
            print(f"{v:>8}  {k:>4}/{len(res):<4}     {k/len(res):.2f}  [{lo:.2f}, {hi:.2f}]   {up}/{len(res)}")
            if first is None and k / len(res) >= 0.5:
                first = v
        print(f"\nknock-downs reach 50 % at {args.param} = {first}" if first is not None else "\n50 % knock-down not reached in the scanned range")
        print("note: light mode - these trials are not written to runs/ and are not replay-checked")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
