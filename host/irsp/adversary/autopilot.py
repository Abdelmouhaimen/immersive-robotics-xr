"""Autopilot (Nemesis-parity row 13): propose -> test -> analyse, without a human in the loop, within a budget.

Round 1: the model proposes hypotheses, each a scenario draft plus 1-2 parameters to search with ranges.
Each hypothesis is probed (CMA-ES + shrink + random baseline). Round 2: the model sees round-1 results and proposes
again. Finally the model writes a summary that may only cite numbers present in the results (checked).
The model has no tools: it only returns data, which goes through the same compiler as everything else.
"""
from __future__ import annotations

import json
import time
import urllib.request

from .. import config
from ..authors import DEFAULT_MODEL, DRAFT_SCHEMA, _ledger, _schema_for, _system_prompt_for, check_budget, draft_to_spec
from ..scenario import ScenarioRejected, validate_scenario
from .common import get_pointer, grounded, robot_bounds
from .search import probe

SEARCHABLE = {  # draft-level knobs the model may ask to search, mapped to spec pointers after building the spec
    "push_force_n": ("force_pulse", "magnitude_n", 0.5, 15.0),
    "push_duration_s": ("force_pulse", "duration_s", 0.05, 0.5),
    "ground_friction_mu": (None, "/environment/ground/friction_mu", 0.05, 1.5),
    "payload_kg": ("payload", "mass_kg", 0.01, 0.3),
    "motor_strength": ("actuator_scale", "strength_scale", 0.3, 1.0),
    "joint_friction_scale": ("joint_friction", "scale", 1.0, 4.0),
}

HYP_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["hypotheses"],
    "properties": {"hypotheses": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["why", "request", "draft", "search"],
        "properties": {
            "why": {"type": "string"}, "request": {"type": "string"}, "draft": DRAFT_SCHEMA,
            "search": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["knob", "least", "most"],
                       "properties": {"knob": {"type": "string", "enum": list(SEARCHABLE)}, "least": {"type": "number"}, "most": {"type": "number"}}}}}}}}}


def _hyp_schema(robot_id: str) -> dict:
    sch = json.loads(json.dumps(HYP_SCHEMA))
    sch["properties"]["hypotheses"]["items"]["properties"]["draft"] = _schema_for(robot_id)
    return sch


SUMMARY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["summary"], "properties": {"summary": {"type": "string"}}}


def _chat(messages: list[dict], schema: dict, name: str, purpose: str) -> dict:
    check_budget("openai_tokens")
    model = config.get("OPENAI_MODEL", DEFAULT_MODEL)
    body = {"model": model, "messages": messages,
            "response_format": {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}}
    req = urllib.request.Request("https://api.openai.com/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {config.get('OPENAI_API_KEY')}", "Content-Type": "application/json"})
    t0 = time.time()
    resp = json.load(urllib.request.urlopen(req, timeout=120))
    u = resp.get("usage", {})
    _ledger({"provider": "openai", "purpose": purpose, "model": resp.get("model", model), "input_tokens": u.get("prompt_tokens"),
             "output_tokens": u.get("completion_tokens"), "latency_s": round(time.time() - t0, 2)})
    return json.loads(resp["choices"][0]["message"]["content"])


def _params_for(spec: dict, search: list[dict]) -> list[dict]:
    out, b = [], robot_bounds(spec)
    for s in search[:2]:
        kind, field, lo_lim, hi_lim = SEARCHABLE[s["knob"]]
        if s["knob"] == "push_force_n":                       # the robot's own push and payload limits (M-21)
            hi_lim = float(b.get("max_external_force_n", hi_lim))
        elif s["knob"] == "payload_kg":
            hi_lim = float(b.get("max_payload_kg", hi_lim))
        if kind is None:
            ptr = field
        else:
            idx = next((i for i, p in enumerate(spec["perturbations"]) if p["type"] == kind), None)
            if idx is None:
                continue
            ptr = f"/perturbations/{idx}/{field}"
        lo, hi = float(s["least"]), float(s["most"])
        lo, hi = min(max(lo, lo_lim), hi_lim), min(max(hi, lo_lim), hi_lim)   # search ranges kept inside the robot's limits
        if abs(hi - lo) < 1e-6:
            continue
        out.append({"pointer": ptr, "lo": lo, "hi": hi, "label": s["knob"]})
    return out


def run_autopilot(job, goal: str, rounds: int = 2, per_round: int = 2, robot_id: str = "microduck") -> dict:
    sysmsg = _system_prompt_for(robot_id) + """

AUTOPILOT: you hunt for situations that knock this robot down with the SMALLEST disturbance. For each hypothesis give
a short 'why', a one-sentence 'request', a complete draft (the scenario around the attack) and 1-2 'search' knobs:
for each knob, 'least' is the least disturbing value and 'most' the most disturbing value worth trying (stay within
the robot's sensible range). Prefer varied, physically plausible ideas; learn from previous results."""
    history, findings = [], []
    for r in range(rounds):
        job.phase = f"Probing round {r + 1}: asking the model for failure ideas"
        msgs = [{"role": "system", "content": sysmsg},
                {"role": "user", "content": json.dumps({"goal": goal[:600], "previous_results": history, "count": per_round})}]
        hyps = _chat(msgs, _hyp_schema(robot_id), "hypotheses", "autopilot_propose")["hypotheses"][:per_round]
        for h in hyps:
            entry = {"round": r + 1, "why": h["why"][:300], "request": h["request"][:300]}
            try:
                spec = validate_scenario(draft_to_spec(h["draft"], h["request"], "search", config.get("OPENAI_MODEL", DEFAULT_MODEL), robot_id))
            except ScenarioRejected as e:
                entry["refused"] = e.messages[0]["message"]
                history.append(entry); findings.append(entry); continue
            params = _params_for(spec, h["search"])
            if not params:
                entry["refused"] = "no searchable parameter in this hypothesis"
                history.append(entry); findings.append(entry); continue
            res = probe(job, spec, params, popsize=8, generations=3, seeds=4, shrink_iters=3, seed=len(findings))
            f = res.get("finding")
            entry.update({"params": [{"knob": p["label"], "range": [p["lo"], p["hi"]], **({"note": p["oriented"]} if "oriented" in p else {})} for p in res["params"]],
                          "found": bool(f and f["confirmed"]), "search_candidate_not_confirmed": bool(f and not f["confirmed"]), "cmaes_best_size": (res["cmaes_best"] or {}).get("size"),
                          "random_best_size": (res["random_best"] or {}).get("size"), "candidates_tested": res["tested"]})
            if f:
                entry.update({"minimal_values": {p["label"]: v for p, v in zip(res["params"], f["values"])}, "size": f["size"],
                              "confirmed_rate": f["confirm"]["rate"], "confirmed_n": f["confirm"]["n"],
                              "upright_at_end": f["confirm"]["upright_at_end"], "confirm_runs": f["confirm_runs"],
                              "scenario": {k: f["spec"][k] for k in ("scenario_id", "title")}})
            history.append({k: v for k, v in entry.items() if k not in ("confirm_runs",)})
            findings.append(entry)
    job.phase = "Writing the evidence summary"
    # unambiguous names for the model: the number check verifies numbers, not what they are said to mean
    rename = {"confirmed_rate": "knockdown_rate_on_16_new_seeds", "confirmed_n": "number_of_new_seeds",
              "candidates_tested": "candidates_evaluated_during_search", "found": "confirmed_failure",
              "search_candidate_not_confirmed": "search_candidate_failed_confirmation", "upright_at_end": "upright_at_end_on_new_seeds"}
    facts = [{rename.get(k, k): v for k, v in e.items() if k != "confirm_runs"} for e in findings]
    summ = _chat([{"role": "system", "content": "Summarise these robot stress-test results for an engineer in 3-5 sentences. Cite only numbers that appear in the results. Do not claim real-world safety or readiness. Say which hypotheses found CONFIRMED failures (confirmed_failure=true) and how small the smallest was; a search candidate that was not confirmed on new seeds is not a failure."},
                  {"role": "user", "content": json.dumps(facts)}], SUMMARY_SCHEMA, "summary", "autopilot_summary")["summary"]
    ok, bad = grounded(summ, facts)
    return {"goal": goal, "robot_model_id": robot_id, "findings": findings,
            "summary": summ if ok else None, "summary_withheld_reason": None if ok else f"model summary cited numbers not in the results: {bad[:5]}",
            "summary_author": "llm (numbers checked against results)"}
