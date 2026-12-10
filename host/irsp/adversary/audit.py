"""Context audit (Nemesis-parity row 12; their 'deployment brief + readiness report', reframed honestly).

Description of where the robot will operate -> the model lists hazards it can express as scenarios (with the phrase
that motivated each) and hazards it CANNOT express -> each expressible hazard runs on replay-checked seeds -> an
evidence report: tested / knocked down / passed / not testable, with a mandatory simulation-only caveat. No
readiness verdict is ever issued.
"""
from __future__ import annotations

import json

from .. import config
from ..authors import DEFAULT_MODEL, DRAFT_SCHEMA, _schema_for, _system_prompt_for, draft_to_spec
from ..scenario import ScenarioRejected, validate_scenario
from .autopilot import SUMMARY_SCHEMA, _chat
from .common import evaluate_many, grounded, scenario_size

AUDIT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["hazards", "not_testable"],
                "properties": {"hazards": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["name", "motivated_by", "draft"],
                               "properties": {"name": {"type": "string"}, "motivated_by": {"type": "string"}, "draft": DRAFT_SCHEMA}}},
                               "not_testable": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                "required": ["hazard", "why"], "properties": {"hazard": {"type": "string"}, "why": {"type": "string"}}}}}}
PASS_MAX_RATE = 0.25
SEEDS = list(range(400, 408))
CAVEAT = ("Simulation only: these results describe the simulated {robot} under these scenarios. They are not a "
          "readiness or safety assessment of any real robot or place; untested and not-testable hazards remain unknown.")


def run_audit(job, description: str, max_hazards: int = 6, policy: str | None = None, robot_id: str = "microduck") -> dict:
    from ..policies import live_policy
    from ..robots import registry
    R = registry.get(robot_id)
    # the audit is about the policy that is live (Microduck) or the robot's default policy, whatever the model drafted
    policy = policy or (live_policy() if robot_id == "microduck" else R.DEFAULT_POLICY)
    job.phase = "Listing hazards for this place"
    schema = json.loads(json.dumps(AUDIT_SCHEMA))
    schema["properties"]["hazards"]["items"]["properties"]["draft"] = _schema_for(robot_id)
    sysmsg = _system_prompt_for(robot_id) + f"""

CONTEXT AUDIT: from the description of where the robot will work, list up to {max_hazards} hazards you CAN express as a
test (pushes/bumps, floor friction, slopes, payload, motor or sensor degradation, latency, small steps/curbs up to
3 cm, ramps up to 15 deg) - each with the exact phrase of the description that motivated it - and list separately the
hazards you CANNOT express (e.g. tall stairs, doors, being picked up, liquids, darkness, crowds) with why."""
    out = _chat([{"role": "system", "content": sysmsg}, {"role": "user", "content": json.dumps({"description": description[:1500]})}],
                schema, "audit", "audit_hazards")
    rows, todo = [], []
    for h in out["hazards"][:max_hazards]:
        row = {"hazard": h["name"][:120], "motivated_by": h["motivated_by"][:200]}
        rows.append(row)
        try:
            todo.append((row, validate_scenario(draft_to_spec(h["draft"], h["name"], "llm", config.get("OPENAI_MODEL", DEFAULT_MODEL), robot_id))))
        except ScenarioRejected as e:
            row.update({"tested": False, "verdict": "not testable", "why": e.messages[0]["message"]})
    job.phase = f"Testing {len(todo)} hazards on {len(SEEDS)} seeds each (policy {policy})"
    stats = evaluate_many(job, [spec for _, spec in todo], SEEDS, write=True, policy=policy) if todo else []
    for (row, spec), st in zip(todo, stats):
        row.update({"tested": True, "scenario_title": spec["title"], "size": scenario_size(spec), "n": st["n"],
                    "knocked_down": st["knocked_down"], "rate": round(st["rate"], 4), "upright_at_end": st["upright_at_end"],
                    "verdict": "passed" if st["rate"] <= PASS_MAX_RATE else "knocked down", "runs": st["runs"]})
    not_testable = [{"hazard": n["hazard"][:120], "why": n["why"][:200]} for n in out["not_testable"][:12]]
    facts = {"tested": [{k: v for k, v in r.items() if k != "runs"} for r in rows], "not_testable": not_testable, "pass_rule": f"knock-down rate <= {PASS_MAX_RATE}"}
    job.phase = "Writing the evidence summary"
    summ = _chat([{"role": "system", "content": "Summarise this simulated hazard audit in 3-4 sentences for an engineer. Cite only numbers present in the data. Never say the robot is ready or safe. Mention the not-testable hazards."},
                  {"role": "user", "content": json.dumps(facts)}], SUMMARY_SCHEMA, "summary", "audit_summary")["summary"]
    ok, bad = grounded(summ, facts)
    return {"description": description, "policy": policy, "hazards": rows, "not_testable": not_testable, "pass_rule": facts["pass_rule"],
            "summary": summ if ok else None, "summary_withheld_reason": None if ok else f"model summary cited numbers not in the data: {bad[:5]}",
            "robot_model_id": robot_id, "caveat": CAVEAT.format(robot=R.robot_manifest().get("display_name", robot_id).split(",")[0]), "counts": {"tested": sum(1 for r in rows if r.get("tested")), "knocked_down": sum(1 for r in rows if r.get("verdict") == "knocked down"),
                                          "passed": sum(1 for r in rows if r.get("verdict") == "passed"), "not_testable": len(not_testable) + sum(1 for r in rows if not r.get("tested"))}}
