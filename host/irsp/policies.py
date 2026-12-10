"""Policy registry with origin, lineage and a 'live' pointer (REQ-EVL-012, Nemesis-parity row 8).

Upstream policies come from assets/manifests/*.policy.json (origin upstream_pretrained). Policies trained here live
in runs/policies/<id>/ with a PolicyArtifact manifest (origin trained_here) and MUST reference a TrainingJob record.
The live pointer and every promotion are recorded in runs/policies/registry.json with a changelog; promotion is a
human decision (the API requires an explicit confirm flag from the UI).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .contracts import digest_file, validate
from .paths import MANIFESTS, RUNS

STORE = RUNS / "policies"
REG = STORE / "registry.json"
def upstream_ids() -> list[str]:
    """Every robot module's shipped policies (M-21): a new robot's policies appear without editing this file."""
    from .robots import registry as robots
    return [pid for rid in robots.MODULES for pid in getattr(robots.get(rid), "POLICY_IDS", [])]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _load() -> dict:
    if REG.is_file():
        return json.loads(REG.read_text())
    return {"live": "velstand", "changelog": [{"at": _now(), "event": "registry created", "live": "velstand"}]}


def _save(reg: dict) -> None:
    STORE.mkdir(parents=True, exist_ok=True)
    REG.write_text(json.dumps(reg, indent=2) + "\n")


def manifest_path(policy_id: str) -> Path:
    p = MANIFESTS / f"{policy_id}.policy.json"
    return p if p.is_file() else STORE / policy_id / f"{policy_id}.policy.json"


def registry() -> dict:
    reg = _load()
    out = []
    up = upstream_ids()
    ids = up + sorted(p.name for p in STORE.iterdir() if p.is_dir()) if STORE.is_dir() else up
    for pid in ids:
        mp = manifest_path(pid)
        if not mp.is_file():
            continue
        m = json.loads(mp.read_text())
        out.append({"policy_id": pid, "robot_model_id": m.get("robot_model_id", "microduck"), "display_name": m.get("display_name", pid), "origin": m["origin"]["kind"],
                    "parent_policy_id": m["origin"].get("parent_policy_id"), "training_job_id": m["origin"].get("training_job_id"),
                    "digest": m["digest"], "live": pid == reg["live"], "gate": m.get("extensions", {}).get("gate")})
    return {"live": reg["live"], "policies": out, "changelog": reg["changelog"][-50:]}


def register_trained(policy_id: str, onnx_path: Path, parent_policy_id: str, training_job_id: str, note: str, gate: dict | None = None) -> dict:
    """Add a policy produced by a TrainingJob. The file is copied into the store; the manifest is validated."""
    from .robots import microduck as robot

    if (MANIFESTS / f"{policy_id}.policy.json").is_file() or (STORE / policy_id).exists():
        raise ValueError(f"policy id {policy_id} already exists")
    parent = robot.policy_manifest(parent_policy_id)
    d = STORE / policy_id
    d.mkdir(parents=True)
    dst = d / "policy.onnx"
    dst.write_bytes(Path(onnx_path).read_bytes())
    man = json.loads(json.dumps(parent))
    man.update({"policy_id": policy_id, "display_name": note, "file": f"../../runs/policies/{policy_id}/policy.onnx",
                "digest": digest_file(dst),
                "origin": {"kind": "trained_here", "training_job_id": training_job_id, "parent_policy_id": parent_policy_id},
                "io_verification": {"status": "UNVERIFIED", "evidence": "exported by the upstream export script from the fine-tuned checkpoint; same layout as parent"}})
    if gate:
        man["extensions"] = {"gate": gate}
    validate(man, "policy-artifact")
    (d / f"{policy_id}.policy.json").write_text(json.dumps(man, indent=2) + "\n")
    reg = _load()
    reg["changelog"].append({"at": _now(), "event": "registered", "policy_id": policy_id, "parent": parent_policy_id, "training_job_id": training_job_id})
    _save(reg)
    robot.policy_manifest.cache_clear()
    return man


def set_gate(policy_id: str, gate: dict) -> None:
    mp = STORE / policy_id / f"{policy_id}.policy.json"
    m = json.loads(mp.read_text())
    m.setdefault("extensions", {})["gate"] = gate
    mp.write_text(json.dumps(m, indent=2) + "\n")
    from .robots import microduck as robot
    robot.policy_manifest.cache_clear()


def promote(policy_id: str, decided_by: str, reason: str) -> dict:
    """Make a policy live. Trained policies must have passed their gate; the decision is recorded as human."""
    ids = {p["policy_id"]: p for p in registry()["policies"]}
    if policy_id not in ids:
        raise ValueError("unknown policy")
    p = ids[policy_id]
    if p.get("robot_model_id", "microduck") != "microduck":     # the live policy and its gate are the Microduck's (M-21)
        raise ValueError(f"{policy_id} drives {p['robot_model_id']}; only Microduck policies can be made live")
    if p["origin"] == "trained_here" and not (p.get("gate") or {}).get("passed"):
        raise ValueError("this trained policy has not passed its promotion gate")
    reg = _load()
    prev = reg["live"]
    reg["live"] = policy_id
    reg["changelog"].append({"at": _now(), "event": "promoted", "policy_id": policy_id, "previous_live": prev,
                             "decided_by": decided_by, "reason": reason[:300]})
    _save(reg)
    return registry()


def live_policy() -> str:
    return _load()["live"]
