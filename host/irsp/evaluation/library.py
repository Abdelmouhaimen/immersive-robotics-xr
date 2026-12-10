"""Failure library (REQ-EVL-013, Nemesis-parity row 'counterexample bank'): every run that was knocked down and
whose replay re-executed bit for bit. Rebuilt by scanning run directories; nothing is stored twice."""
from __future__ import annotations

import json

from ..paths import RUNS


def failures(limit: int = 500) -> list[dict]:
    out = []
    for md in sorted(RUNS.glob("*/manifest.json"), reverse=True):
        try:
            m = json.loads(md.read_text())
        except ValueError:
            continue
        if not m["outcome"].get("fell"):
            continue
        rc = md.parent / "replay_check.json"
        verdict = json.loads(rc.read_text())["verdict"] if rc.is_file() else m["artifacts"].get("replay_verified", "not_checked")
        if verdict != "bitwise_match":
            continue
        spec = json.loads((md.parent / "scenario.json").read_text())
        out.append({"run_id": m["run_id"], "scenario_id": spec["scenario_id"], "title": spec["title"], "spec_digest": m["scenario"]["spec_digest"],
                    "policy_id": m["policy"]["policy_id"], "seed": m["seed"], "fall_cause": m["outcome"].get("fall_cause"),
                    "upright_at_end": m["outcome"].get("upright_at_end"), "author_kind": spec.get("generated_by", {}).get("author_kind"),
                    "created_at": m["created_at"]})
        if len(out) >= limit:
            break
    return out


def distinct_scenarios(items: list[dict]) -> list[dict]:
    seen, out = set(), []
    for f in items:
        if f["spec_digest"] in seen:
            continue
        seen.add(f["spec_digest"])
        out.append(f)
    return out
