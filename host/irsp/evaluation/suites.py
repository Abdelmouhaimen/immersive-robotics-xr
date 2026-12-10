"""Locked evaluation suites (REQ-EVL-010, Nemesis-parity row 8 'gauntlet').

A suite is a fixed list of validated scenarios + a fixed seed list + a role, sealed by a digest over the scenario
digests and seeds. Loading a suite whose content no longer matches its digest is refused. Suites are committed
(suites/*.json); the held-out suite must never be used as training input (checked by digest in the training plane).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from ..contracts import digest_doc
from ..paths import ROOT
from ..scenario import load_scenario

SUITES = ROOT / "suites"
_GB = {"author_kind": "human", "author_id": "irsp-suite-builder", "created_at": "2026-11-22T00:00:00Z"}


def _base(sid: str, title: str, duration: float = 8.0, mu: float = 1.0, cmd=(0.2, 0.0, 0.0)) -> dict:
    return {"schema_version": "1.0.0", "scenario_id": sid, "title": title, "generated_by": _GB,
            "robot": {"robot_model_id": "microduck", "policy_id": "velstand", "task": "walk",
                      "command": {"forward_mps": cmd[0], "lateral_mps": cmd[1], "yaw_rate_radps": cmd[2]}},
            "environment": {"ground": {"friction_mu": mu}}, "perturbations": [], "duration_s": duration,
            "randomization": {"initial_yaw_rad_range": [-3.1416, 3.1416]}, "outcome": {"stop_on_fall": False}}


def _push(side: str, n: float, start: float = 3.0, dur: float = 0.2, pid: str = "push") -> dict:
    d = {"right": [0, 1, 0], "left": [0, -1, 0], "behind": [1, 0, 0], "front": [-1, 0, 0]}[side]
    return {"id": pid, "type": "force_pulse", "label": f"push from the {side}", "body": "trunk_base", "direction": d,
            "direction_frame": "robot_heading", "magnitude_n": n, "start_s": start, "duration_s": dur}


def _with(spec: dict, *perts, jitter: float | None = 0.5) -> dict:
    s = copy.deepcopy(spec)
    s["perturbations"] = list(perts)
    if jitter and any(p["type"] == "force_pulse" for p in perts):
        s["randomization"]["perturbation_start_jitter_s"] = jitter
    return s


def definitions() -> dict[str, dict]:
    reg = [
        _with(_base("reg-push-right-3", "Push from the right, 3 N"), _push("right", 3)),
        _with(_base("reg-push-right-5", "Push from the right, 5 N"), _push("right", 5)),
        _with(_base("reg-push-right-7", "Push from the right, 7 N"), _push("right", 7)),
        _with(_base("reg-push-left-5", "Push from the left, 5 N"), _push("left", 5)),
        _with(_base("reg-push-behind-5", "Push from behind, 5 N"), _push("behind", 5)),
        _with(_base("reg-push-front-5", "Push from the front, 5 N"), _push("front", 5)),
        _with(_base("reg-wet-push-3", "Wet floor (mu 0.3) and a 3 N push", mu=0.3), _push("right", 3)),
        _with(_base("reg-ice-ahead", "Icy patch ahead (mu 0.05)", duration=12.0),
              {"id": "ice", "type": "ice_patch", "center_m": [0.45, 0.0], "size_m": [0.5, 1.0], "friction_mu": 0.05}),
        _with(_base("reg-backpack", "200 g backpack", duration=12.0),
              {"id": "bp", "type": "payload", "body": "trunk_base", "mass_kg": 0.2, "offset_body_m": [-0.02, 0.0, 0.03]}),
        _with(_base("reg-slope", "Walking on a 0.1 rad slope (gravity tilt)", duration=12.0)),
        _with(_base("reg-degraded", "Motors 60 % + 40 ms latency", duration=12.0),
              {"id": "m", "type": "actuator_scale", "actuators": ["all"], "strength_scale": 0.6},
              {"id": "l", "type": "action_delay", "delay_control_steps": 2}),
        _with(_base("reg-sensors", "IMU bias 0.08 rad + encoder offset 0.03 rad", duration=12.0),
              {"id": "imu", "type": "imu_bias", "roll_rad": 0.08, "pitch_rad": 0.0},
              {"id": "enc", "type": "encoder_offset", "joints": ["all"], "offset_rad": 0.03}),
        _with(_base("reg-joint-friction", "Joint friction x3", duration=12.0), {"id": "jf", "type": "joint_friction", "scale": 3.0}),
        _with(_base("reg-turn-push", "Turning walk + 4 N push", cmd=(0.2, 0.0, 0.8)), _push("right", 4)),
    ]
    reg[9]["environment"]["ground"]["slope_pitch_rad"] = 0.1
    held = [
        _with(_base("ho-wet-behind-6", "Wet floor (mu 0.5) + 6 N from behind", mu=0.5), _push("behind", 6)),
        _with(_base("ho-heavy-pack", "300 g backpack", duration=12.0),
              {"id": "bp", "type": "payload", "body": "trunk_base", "mass_kg": 0.3, "offset_body_m": [0.0, 0.0, 0.04]}),
        _with(_base("ho-downhill", "Downhill 0.15 rad", duration=12.0)),
        _with(_base("ho-slick", "Slick floor mu 0.2", duration=12.0, mu=0.2)),
        _with(_base("ho-double-push", "Two 4 N pushes, left then right", duration=10.0),
              _push("left", 4, start=3.0, pid="p1"), _push("right", 4, start=5.0, pid="p2")),
        _with(_base("ho-noisy-gyro", "Gyro noise 0.15 + motors 75 %", duration=12.0),
              {"id": "n", "type": "sensor_noise", "channel": "base_ang_vel", "std": 0.15},
              {"id": "m", "type": "actuator_scale", "actuators": ["all"], "strength_scale": 0.75}),
    ]
    held[2]["environment"]["ground"]["slope_pitch_rad"] = -0.15
    return {
        "nominal": {"role": "nominal_sanity", "title": "Nominal walking (0.2 m/s, flat, 20 s)", "seeds": list(range(16)),
                    "scenarios": [_base("nominal-walk-20s", "Nominal walk 20 s", duration=20.0)]},
        "regression": {"role": "regression", "title": "Regression suite: 14 Microduck stress scenarios", "seeds": list(range(8)), "scenarios": reg},
        "held_out": {"role": "held_out", "title": "Held-out suite: 6 scenarios never used for training", "seeds": list(range(100, 108)), "scenarios": held},
    }


def suite_digest(doc: dict) -> str:
    return digest_doc({"suite_id": doc["suite_id"], "role": doc["role"], "seeds": doc["seeds"],
                       "scenarios": [s["validation"]["spec_digest"] for s in doc["scenarios"]]})


def build() -> list[Path]:
    SUITES.mkdir(exist_ok=True)
    out = []
    for sid, d in definitions().items():
        doc = {"schema": "irsp-suite/1", "suite_id": sid, "role": d["role"], "title": d["title"], "seeds": d["seeds"],
               "scenarios": [load_scenario(s) for s in d["scenarios"]]}
        doc["digest"] = suite_digest(doc)
        p = SUITES / f"{sid}.json"
        if p.is_file() and json.loads(p.read_text())["digest"] != doc["digest"]:
            raise RuntimeError(f"suite {sid} is locked and its content would change; create a new suite id instead")
        p.write_text(json.dumps(doc, indent=2) + "\n")
        out.append(p)
    return out


def load(suite_id: str) -> dict:
    doc = json.loads((SUITES / f"{suite_id}.json").read_text())
    for s in doc["scenarios"]:
        if load_scenario(s)["validation"]["spec_digest"] != s["validation"]["spec_digest"]:
            raise RuntimeError(f"suite {suite_id}: scenario {s['scenario_id']} no longer matches its digest")
    if suite_digest(doc) != doc["digest"]:
        raise RuntimeError(f"suite {suite_id}: content does not match its locked digest - refused")
    return doc


def list_suites() -> list[dict]:
    out = []
    for p in sorted(SUITES.glob("*.json")):
        d = json.loads(p.read_text())
        out.append({"suite_id": d["suite_id"], "role": d["role"], "title": d["title"], "n_scenarios": len(d["scenarios"]),
                    "n_seeds": len(d["seeds"]), "digest": d["digest"]})
    return out


def summarize(manifests: list[dict], doc: dict, policies: list[str]) -> dict:
    """Per-scenario and overall knock-down rates per policy, plus paired comparison per scenario and overall."""
    from .report import compare_policies, mcnemar_exact, wilson
    rows = []
    tot = {p: [0, 0] for p in policies}
    disc_b = disc_c = 0
    for s in doc["scenarios"]:
        # match by scenario id: binding a policy changes the spec digest, so digests cannot be used here
        ms = [m for m in manifests if m["scenario"]["scenario_id"] == s["scenario_id"]]
        row = {"scenario_id": s["scenario_id"], "title": s["title"], "policies": {}}
        for p in policies:
            pm = [m for m in ms if m["policy"]["policy_id"] == p]
            if len(pm) != len(doc["seeds"]):
                raise RuntimeError(f"suite {doc['suite_id']}: {s['scenario_id']} / {p} has {len(pm)} runs, expected {len(doc['seeds'])}")
            k = sum(1 for m in pm if m["outcome"]["fell"])
            up = sum(1 for m in pm if m["outcome"]["upright_at_end"])
            row["policies"][p] = {"n": len(pm), "knocked_down": k, "rate": round(k / max(len(pm), 1), 4), "upright_at_end": up}
            tot[p][0] += k
            tot[p][1] += len(pm)
        if len(policies) == 2:
            c = compare_policies(ms, policies[0], policies[1], s["scenario_id"])
            row["comparison"] = c
            disc_b += c["discordant_pairs"]["baseline_only_fell"]
            disc_c += c["discordant_pairs"]["candidate_only_fell"]
        rows.append(row)
    overall = {p: {"knocked_down": k, "n": n, "rate": round(k / max(n, 1), 4), "ci": [round(x, 4) for x in wilson(k, n)]} for p, (k, n) in tot.items()}
    out = {"suite_id": doc["suite_id"], "role": doc["role"], "digest": doc["digest"], "title": doc["title"], "rows": rows, "overall": overall}
    if len(policies) == 2:
        out["overall_comparison"] = {"baseline": policies[0], "candidate": policies[1], "baseline_only_fell": disc_b,
                                     "candidate_only_fell": disc_c, "p_value": round(mcnemar_exact(disc_b, disc_c), 5)}
    return out
