"""XR input samples (specs/api-contracts/xr-input-sample.schema.json): checks and the tracked points proxies follow.

Every sample gets a fast structural check (shape, finite numbers, unit quaternions, plausible positions); a sampled
subset also gets full JSON-Schema validation, and both counts are reported so conformance is measured, not assumed.
Samples arrive already in the simulation world frame W (the client frame adapter is the only X <-> W conversion).
"""
from __future__ import annotations

import math

from ..contracts import problems

INDEX_TIP = 9                     # WebXR Hand Input joint order: index-finger-tip
MAX_ABS_POS_M = 50.0
SIDES = ("left", "right")
PROXY_FOR = {("left", "hand"): "left-hand-tip", ("right", "hand"): "right-hand-tip",
             ("left", "controller"): "left-controller-tip", ("right", "controller"): "right-controller-tip"}
SOURCE_DEVICES = {"quest3", "desktop_emulator", "desktop_pointer", "replay"}


def _vec(v, n: int) -> bool:
    return isinstance(v, list) and len(v) == n and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v)


def _pos_ok(v) -> bool:
    return _vec(v, 3) and all(abs(x) <= MAX_ABS_POS_M for x in v)


def _quat_ok(q) -> bool:
    return _vec(q, 4) and abs(math.sqrt(sum(x * x for x in q)) - 1.0) <= 1e-3


def _pose_ok(p) -> bool:
    return p is None or (isinstance(p, dict) and _pos_ok(p.get("position_m")) and _quat_ok(p.get("orientation_wxyz")))


def quick_check(s) -> str | None:
    """Return None if the sample is structurally usable, else a short reason. Cheap enough for every sample."""
    if not isinstance(s, dict):
        return "sample is not an object"
    for k in ("schema_version", "session_id", "seq", "t_xr_ms", "calibration_id", "head", "left", "right", "consent"):
        if k not in s:
            return f"missing {k}"
    if not isinstance(s["seq"], int) or s["seq"] < 0:
        return "seq must be a non-negative integer"
    if not isinstance(s["t_xr_ms"], (int, float)) or not math.isfinite(s["t_xr_ms"]):
        return "t_xr_ms must be a finite number"
    if s.get("source_device") is not None and s["source_device"] not in SOURCE_DEVICES:
        return "unknown source_device"
    if not isinstance(s["head"], dict) or not _pose_ok(s["head"].get("pose")):
        return "head pose invalid (position in metres, unit quaternion [w,x,y,z])"
    for side in SIDES:
        si = s[side]
        if not isinstance(si, dict) or si.get("mode") not in ("none", "hand", "controller"):
            return f"{side}.mode must be none, hand or controller"
        if si["mode"] == "hand":
            h = si.get("hand")
            if not isinstance(h, dict):
                return f"{side}.hand missing"
            jp, jo = h.get("joint_positions_m"), h.get("joint_orientations_wxyz")
            if not (isinstance(jp, list) and len(jp) == 25 and isinstance(jo, list) and len(jo) == 25):
                return f"{side}.hand needs 25 joint positions and 25 orientations"
            if any(p is not None and not _pos_ok(p) for p in jp) or any(q is not None and not _quat_ok(q) for q in jo):
                return f"{side}.hand joint pose invalid"
        elif si["mode"] == "controller":
            c = si.get("controller")
            if not isinstance(c, dict) or not _pose_ok(c.get("grip")) or not _pose_ok(c.get("aim")):
                return f"{side}.controller pose invalid"
            if any(not isinstance(b, (int, float)) or not 0 <= b <= 1 for b in c.get("buttons", [])):
                return f"{side}.controller buttons must be in [0, 1]"
    return None


def schema_problems(s: dict) -> list[tuple[str, str]]:
    return problems(s, "xr-input-sample")


def tracked_points(s: dict) -> dict[str, tuple[list[float] | None, bool]]:
    """Per active proxy id: (W point or None, tracked?). Proxies of inactive sources are absent."""
    out: dict[str, tuple[list[float] | None, bool]] = {}
    for side in SIDES:
        si = s[side]
        if si["mode"] == "hand":
            h = si["hand"]
            p = h["joint_positions_m"][INDEX_TIP]
            out[PROXY_FOR[(side, "hand")]] = (p, h.get("tracking") != "lost" and p is not None)
        elif si["mode"] == "controller":
            c = si["controller"]
            pose = c.get("aim") or c.get("grip")
            p = pose["position_m"] if pose else None
            out[PROXY_FOR[(side, "controller")]] = (p, c.get("tracking") != "lost" and p is not None)
    return out
