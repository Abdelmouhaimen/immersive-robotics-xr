"""Run bundles and share pages (REQ-EVL-014, Nemesis-parity row 18).

A bundle is a zip of run directories (manifest, scenario, journal, trace, replay check) plus the report and a
manifest of SHA-256 digests. Third-party robot assets and policy files are NOT included - only their digests - so a
recipient fetches them under their own licences and can then re-execute every run. Import verifies every digest,
refuses paths that escape the bundle and executes nothing from it.
"""
from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import time
import zipfile
from pathlib import Path

from ..paths import RUNS
from ..sim.runtime import uuid7

RUN_FILES = ("manifest.json", "scenario.json", "journal.jsonl", "trace.npz", "replay_check.json")


def export(run_ids: list[str], report: dict | None, title: str) -> bytes:
    buf = io.BytesIO()
    files = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for rid in run_ids:
            for f in RUN_FILES:
                p = RUNS / rid / f
                if p.is_file():
                    data = p.read_bytes()
                    z.writestr(f"runs/{rid}/{f}", data)
                    files.append({"path": f"runs/{rid}/{f}", "sha256": hashlib.sha256(data).hexdigest()})
        if report:
            data = json.dumps(report, indent=2).encode()
            z.writestr("report.json", data)
            files.append({"path": "report.json", "sha256": hashlib.sha256(data).hexdigest()})
        man = {"schema": "irsp-bundle/1", "bundle_id": uuid7(), "title": title, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "files": files, "excluded": "robot model, meshes and policy files (fetch with scripts/fetch_assets.py; digests are in each manifest)"}
        z.writestr("bundle.json", json.dumps(man, indent=2))
    return buf.getvalue()


def verify(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        man = json.loads(z.read("bundle.json"))
        bad, unsafe = [], []
        for f in man["files"]:
            p = f["path"]
            if p.startswith("/") or ".." in Path(p).parts:
                unsafe.append(p); continue
            if hashlib.sha256(z.read(p)).hexdigest() != f["sha256"]:
                bad.append(p)
        extra = [n for n in z.namelist() if n not in {f["path"] for f in man["files"]} | {"bundle.json"}]
    return {"bundle_id": man["bundle_id"], "title": man["title"], "files": len(man["files"]), "digest_mismatch": bad, "unsafe_paths": unsafe,
            "unlisted_files": extra, "ok": not bad and not unsafe and not extra}


def import_bundle(path: Path) -> dict:
    v = verify(path)
    if not v["ok"]:
        raise ValueError(f"bundle refused: {v}")
    dest = RUNS / "imported" / v["bundle_id"]
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.startswith("runs/"):
                out = dest / Path(n).relative_to("runs")
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(n))
    return {**v, "imported_to": str(dest)}


def share_page(job_public: dict) -> str:
    """Self-contained HTML (no scripts) summarising a job's results, with the clip embedded if one was rendered."""
    rep = job_public.get("report") or {}
    spec = job_public.get("spec") or {}
    e = html.escape
    rows = ""
    for g in rep.get("groups", []):
        ci, uci = g["fall_rate_ci"], g.get("upright_at_end_ci", {"low": 0, "high": 1})
        rows += (f"<tr><td>{e(g['scenario_id'])}</td><td>{e(g['policy_id'])}</td><td>{g['n_falls']}/{g['n_trials']} ({g['fall_rate']:.0%}, CI {ci['low']:.0%}-{ci['high']:.0%})</td>"
                 f"<td>{g.get('n_upright_at_end', '-')}/{g['n_trials']} (CI {uci['low']:.0%}-{uci['high']:.0%})</td></tr>")
    tiles = "".join(f"<span title='seed {r['seed']} {e(r['policy_id'])}' class='t {('ok' if not r['outcome']['fell'] else 'warn' if r['outcome']['upright_at_end'] else 'bad')}'>{r['seed']}</span>"
                    for r in job_public.get("runs", []))
    perts = "".join(f"<li>{e(p['type'].replace('_', ' '))}: " + ", ".join(f"{e(k)} {e(str(v))}" for k, v in p.items() if k not in ('id', 'type', 'body', 'direction_frame')) + "</li>"
                    for p in spec.get("perturbations", []))
    comp = ""
    for c in rep.get("comparisons", []):
        comp += f"<p><b>{e(c['baseline_policy_id'])} vs {e(c['candidate_policy_id'])}</b>, {c['n_pairs']} paired seeds: exact McNemar p = {c['p_value']}; permitted claim: <i>{e(c['claim_allowed'].replace('_', ' '))}</i>.</p>"
    clip = ""
    worst = (rep.get("groups") or [{}])[0].get("worst_run_id")
    if worst and (RUNS / worst / "clip.mp4").is_file():
        clip = f"<video controls src='data:video/mp4;base64,{base64.b64encode((RUNS / worst / 'clip.mp4').read_bytes()).decode()}'></video>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(job_public.get('title', 'Robot test'))}</title><style>
body{{font:15px/1.5 system-ui,sans-serif;background:#f3f0e8;color:#1d1e20;max-width:900px;margin:0 auto;padding:24px 16px}}
h1{{font-size:20px}} table{{border-collapse:collapse;width:100%;background:#fffdf8}} td,th{{border:1px solid #dcd6c8;padding:6px 8px;text-align:left}}
.t{{display:inline-block;width:28px;height:28px;margin:2px;border-radius:4px;color:#fff;font:600 11px monospace;text-align:center;line-height:28px}}
.ok{{background:#2f7d4f}}.warn{{background:#c98a1a}}.bad{{background:#b3261e}} .muted{{color:#6b6a66;font-size:13px}} video{{width:100%;border-radius:8px;margin:12px 0}}
code{{font-size:12px}}</style></head><body>
<h1>{e(job_public.get('title', ''))}</h1><p class="muted">Simulated Pollen Robotics Microduck · MuJoCo · {e(rep.get('proof_level', '').replace('_', ' '))} · {e(', '.join(rep.get('evidence_labels', [])))}</p>
<p>{e(spec.get('intent_text', ''))}</p><ul>{perts}</ul><p class="muted">Ground friction {spec.get('environment', {}).get('ground', {}).get('friction_mu', '-')} · {spec.get('duration_s', '-')} s per run · author: {e(spec.get('generated_by', {}).get('author_kind', '-'))}</p>
{clip}<table><tr><th>scenario</th><th>policy</th><th>knocked down</th><th>upright at end</th></tr>{rows}</table>{comp}
<p>{tiles}</p><p class="muted">green = never knocked down · amber = knocked down, got up · red = down at the end</p>
<h3>Caveats</h3><ul>{''.join(f'<li>{e(c)}</li>' for c in rep.get('caveats', []))}</ul>
<p class="muted">Every number above is computed from the listed runs, which can be re-executed from the accompanying bundle. Job <code>{e(job_public.get('job_id', ''))}</code>.<br>
Microduck 3D model (c) Pollen Robotics, CC BY-NC-SA 4.0 - github.com/pollen-robotics/microduck_rl. Policies (c) Pollen Robotics, Apache-2.0. Independent project, no affiliation.</p></body></html>"""
