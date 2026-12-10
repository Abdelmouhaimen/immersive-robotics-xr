"""Matched challenge (Nemesis-parity row 11): a person and the AI each try to knock the robot down with the smallest
disturbance, under the same bounds, seeds and policy. The AI's attack is sealed (SHA-256 of its canonical JSON) and
the hash is shown BEFORE the person submits; the attack is revealed after, and anyone can re-hash it.

Scoring rule (published, reproducible): score = round(100 x knock-down rate x (1 - size)), where size is the
scenario's largest disturbance as a fraction of its limit (adversary.common.scenario_size). A refused attack scores 0.
"""
from __future__ import annotations

import hashlib
import json
import time

from .. import config
from ..authors import DEFAULT_MODEL, DRAFT_SCHEMA, _schema_for, _system_prompt_for, author, draft_to_spec
from ..contracts import canonical_json
from ..scenario import ScenarioRejected, validate_scenario
from ..sim.runtime import uuid7
from .autopilot import _chat
from .common import evaluate, evaluate_many, robot_bounds, scenario_size

SEEDS = list(range(200, 208))
CHALLENGES: dict[str, dict] = {}

AI_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["candidates"],
             "properties": {"candidates": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                            "required": ["say", "draft"], "properties": {"say": {"type": "string"}, "draft": DRAFT_SCHEMA}}}}}


def score(rate: float, size: float) -> int:
    return int(round(100 * rate * (1 - size)))


def _robot_of(policy: str) -> str:
    from ..robots import registry
    return registry.robot_of_policy(policy) or "microduck"


def _ai_attack(ch: dict, job) -> None:
    hard = ch["hard"]
    n = 4 if hard else 1
    rid = _robot_of(ch["policy"])
    b = robot_bounds({"robot": {"robot_model_id": rid}})
    sysmsg = _system_prompt_for(rid) + f"""

MATCHED CHALLENGE: propose {n} attack(s) that knock the robot down with the SMALLEST possible disturbance.
Score = 100 x knock-down rate x (1 - size); size is the largest disturbance as a fraction of its limit
(e.g. push impulse / {b.get('max_impulse_n_s', 3.0):g} N*s, (1 - friction)/0.95, payload / {b.get('max_payload_kg', 0.3):g} kg). Previous rounds are given; do not repeat them."""
    schema = json.loads(json.dumps(AI_SCHEMA))
    schema["properties"]["candidates"]["items"]["properties"]["draft"] = _schema_for(rid)
    cands = _chat([{"role": "system", "content": sysmsg},
                   {"role": "user", "content": json.dumps({"previous_rounds": [{"ai": r.get("ai_say"), "human": r.get("human_text")} for r in ch["rounds"]]})}],
                  schema, "attacks", "challenge_ai")["candidates"][:n]
    valid = []
    for c in cands:
        try:
            valid.append((c, validate_scenario(draft_to_spec(c["draft"], c["say"], "llm", config.get("OPENAI_MODEL", DEFAULT_MODEL), rid))))
        except ScenarioRejected:
            continue
    exps = [0] * len(valid)
    if hard and valid:   # practise privately on other seeds against the challenge's policy; keep the best expected score
        job.phase = f"AI practising {len(valid)} candidate attacks"
        stats = evaluate_many(job, [spec for _, spec in valid], list(range(300, 304)), policy=ch["policy"])
        exps = [score(st["rate"], scenario_size(spec)) for st, (_, spec) in zip(stats, valid)]
    best = None
    for exp, (c, spec) in zip(exps, valid):
        if best is None or exp > best[0]:
            best = (exp, c["say"], spec)
    if best is None:
        ch["pending_ai"] = {"say": "(the AI could not produce a valid attack this round)", "spec": None}
    else:
        ch["pending_ai"] = {"say": best[1], "spec": best[2], "practised": len(cands) if hard else 0}
    sealed = canonical_json({"say": ch["pending_ai"]["say"], "spec": ch["pending_ai"]["spec"]})
    ch["pending_ai"]["sealed"] = sealed.decode()
    ch["pending_ai"]["commit"] = "sha256:" + hashlib.sha256(sealed).hexdigest()


def new_challenge(job, rounds: int, hard: bool, policy: str) -> dict:
    ch = {"challenge_id": uuid7(), "rounds_total": rounds, "hard": hard, "policy": policy, "rounds": [], "created": time.time()}
    CHALLENGES[ch["challenge_id"]] = ch
    _ai_attack(ch, job)
    return public(ch)


def play_round(job, challenge_id: str, human_text: str) -> dict:
    ch = CHALLENGES[challenge_id]
    if len(ch["rounds"]) >= ch["rounds_total"]:
        raise ValueError("challenge finished")
    r = {"round": len(ch["rounds"]) + 1, "human_text": human_text[:500], "ai_say": ch["pending_ai"]["say"],
         "ai_commit": ch["pending_ai"]["commit"], "ai_sealed": ch["pending_ai"]["sealed"]}
    a = author(human_text, _robot_of(ch["policy"]))
    sides = {}
    for who, spec, note in (("human", a.get("spec") if a["status"] == "valid" else None, a.get("message") or (a.get("messages") or [{}])[0].get("message")),
                            ("ai", ch["pending_ai"]["spec"], None)):
        if spec is None:
            sides[who] = {"valid": False, "score": 0, "note": note or "refused"}
            continue
        job.phase = f"Round {r['round']}: testing the {who} attack on {len(SEEDS)} seeds"
        st = evaluate(job, spec, SEEDS, write=True, policy=ch["policy"])
        size = scenario_size(spec)
        sides[who] = {"valid": True, "title": spec["title"], "size": size, "rate": round(st["rate"], 4), "knocked_down": st["knocked_down"],
                      "n": st["n"], "upright_at_end": st["upright_at_end"], "score": score(st["rate"], size), "runs": st["runs"],
                      "perturbations": spec["perturbations"], "friction_mu": spec["environment"]["ground"]["friction_mu"]}
    r["human"], r["ai"] = sides["human"], sides["ai"]
    r["winner"] = "human" if sides["human"]["score"] > sides["ai"]["score"] else "ai" if sides["ai"]["score"] > sides["human"]["score"] else "draw"
    ch["rounds"].append(r)
    if len(ch["rounds"]) < ch["rounds_total"]:
        _ai_attack(ch, job)
    else:
        ch["pending_ai"] = None
    return public(ch)


def public(ch: dict) -> dict:
    tot_h = sum(r["human"]["score"] for r in ch["rounds"])
    tot_a = sum(r["ai"]["score"] for r in ch["rounds"])
    return {"challenge_id": ch["challenge_id"], "hard": ch["hard"], "policy": ch["policy"], "rounds_total": ch["rounds_total"],
            "rounds": ch["rounds"], "next_ai_commit": (ch.get("pending_ai") or {}).get("commit"),
            "totals": {"human": tot_h, "ai": tot_a}, "finished": len(ch["rounds"]) >= ch["rounds_total"],
            "scoring_rule": "score = round(100 x knock-down rate x (1 - size)); size = largest disturbance / its limit; 8 fixed seeds; refused attack = 0"}
