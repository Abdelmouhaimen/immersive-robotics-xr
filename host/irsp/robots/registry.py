"""Robot registry (M-21): every robot module offers the same API as robots/microduck.py; callers look a robot up by
robot_model_id (scenarios) or by policy (its manifest names the robot)."""
from __future__ import annotations

import importlib
import json
from functools import lru_cache

MODULES = {"microduck": "irsp.robots.microduck", "unitree_g1": "irsp.robots.g1", "unitree_go2": "irsp.robots.go2"}


def get(robot_id: str | None):
    if robot_id is None:
        robot_id = "microduck"
    if robot_id not in MODULES:
        raise KeyError(f"unknown robot {robot_id!r}; known: {sorted(MODULES)}")
    return importlib.import_module(MODULES[robot_id])


@lru_cache(maxsize=None)
def robot_of_policy(policy_id: str) -> str:
    from ..policies import manifest_path
    return json.loads(manifest_path(policy_id).read_text(encoding="utf-8"))["robot_model_id"]


def for_policy(policy_id: str):
    return get(robot_of_policy(policy_id))


def available() -> list[dict]:
    """Robots whose manifests and model files are present (fetched)."""
    out = []
    for rid in MODULES:
        R = get(rid)
        try:
            man = R.robot_manifest()
            ok = (getattr(R, "MODEL_DIR", None) is None) or (R.MODEL_DIR / man["mjcf_entry"]).is_file()
        except (FileNotFoundError, OSError):
            continue
        if ok:
            out.append({"robot_model_id": rid, "display_name": man["display_name"], "stage": getattr(R, "STAGE", {"kind": "bench"}),
                        "default_policy": getattr(R, "DEFAULT_POLICY", "velstand"), "bounds_profile": man["bounds_profile"],
                        "total_mass_kg": man["physical"]["total_mass_kg"]})
    return out
