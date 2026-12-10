"""Terrain courses (Nemesis-parity rows 3/10): stairs, curbs, ramps, flats and slippery stretches along the start
heading. Validated against Microduck-scaled limits (a 25 cm robot: risers <= 3 cm, ramps <= 15 deg), then compiled
into MuJoCo box geoms. Ice/wet stretches become low-friction rectangles handled like ice patches."""
from __future__ import annotations

import numpy as np

MAX_RISER_M = 0.03          # Microduck leg ~10 cm; Nemesis Go1 allowed 0.15 m
MAX_STEPS = 6
TREAD_RANGE_M = (0.08, 0.40)
MAX_RAMP_DEG = 15.0
MAX_ROUTE_M = 4.0
TERRAIN_RGBA = [0.78, 0.74, 0.66, 1.0]


def check(terrain: dict) -> list[tuple[str, str, float | None, float | None]]:
    """Return (path, message, limit, value) problems; empty if valid."""
    out = []
    total = terrain.get("start_ahead_m", 0.4)
    level = 0.0
    for i, s in enumerate(terrain["segments"]):
        b = f"/environment/terrain/segments/{i}"
        k = s["kind"]
        total += s.get("gap_m", 0.0)
        if k in ("stairs_up", "stairs_down", "curb"):
            h = s.get("height_m")
            if h is None:
                out.append((b + "/height_m", "height is required", None, None)); continue
            if h > MAX_RISER_M:
                out.append((b + "/height_m", f"step/curb height above what a 25 cm robot can be tested on", MAX_RISER_M, h))
            n = s.get("count", 1) if k != "curb" else 1
            if n > MAX_STEPS:
                out.append((b + "/count", "too many steps", MAX_STEPS, n))
            dpt = s.get("depth_m", 0.2)
            if not TREAD_RANGE_M[0] <= dpt <= TREAD_RANGE_M[1] and k != "curb":
                out.append((b + "/depth_m", f"tread depth outside {TREAD_RANGE_M} m", None, dpt))
            if k == "stairs_down" and level - n * h < -1e-9:
                out.append((b, "stairs_down needs enough height above the floor (put stairs_up or a curb first)", None, None))
            level += (n * h) * (1 if k == "stairs_up" else -1 if k == "stairs_down" else 1)
            total += n * dpt if k != "curb" else s.get("depth_m", 0.3)
        elif k == "ramp_up":
            a = s.get("angle_deg")
            if a is None or a > MAX_RAMP_DEG:
                out.append((b + "/angle_deg", "ramp angle above limit", MAX_RAMP_DEG, a))
            L = s.get("length_m", 0.6)
            total += L
            level += L * np.sin(np.radians(a or 0))
        else:
            total += s.get("depth_m", 0.4)
            if k in ("ice", "wet") and not 0.05 <= s.get("friction_mu", 0.1 if k == "ice" else 0.3) <= 1.5:
                out.append((b + "/friction_mu", "friction outside [0.05, 1.5]", None, s.get("friction_mu")))
    if total > MAX_ROUTE_M + 1e-9:
        out.append(("/environment/terrain", "route longer than 4 m", MAX_ROUTE_M, round(total, 3)))
    return out


def layout(terrain: dict, start_xy: np.ndarray, yaw: float) -> tuple[list[dict], list[dict]]:
    """Boxes (world frame) and low-friction rectangles (start-heading frame: center [fwd, left], size) for a course."""
    c, s = np.cos(yaw), np.sin(yaw)
    w = lambda x, y: start_xy + np.array([c * x - s * y, s * x + c * y])
    boxes, patches = [], []
    x = terrain.get("start_ahead_m", 0.4)
    level = 0.0
    # each box: start x (along heading), length, top height (absolute), optional pitch
    for seg in terrain["segments"]:
        x += seg.get("gap_m", 0.0)
        k, width = seg["kind"], seg.get("width_m", 1.2)
        if level > 1e-9 and seg.get("gap_m", 0.0) > 0:      # keep the raised top continuous over the gap
            boxes.append({"x0": x - seg["gap_m"], "len": seg["gap_m"], "top": level, "width": width})
        if k in ("stairs_up", "stairs_down"):
            n, h, dpt = seg.get("count", 1), seg["height_m"], seg.get("depth_m", 0.2)
            for i in range(n):
                level += h if k == "stairs_up" else -h
                if level > 1e-9:
                    boxes.append({"x0": x, "len": dpt, "top": level, "width": width})
                x += dpt
        elif k == "curb":
            level += seg["height_m"]
            L = seg.get("depth_m", 0.3)
            boxes.append({"x0": x, "len": L, "top": level, "width": width})
            x += L
        elif k == "ramp_up":
            a, L = np.radians(seg["angle_deg"]), seg.get("length_m", 0.6)
            boxes.append({"x0": x, "len": L * np.cos(a), "top": level, "width": width, "pitch": a, "rise": L * np.sin(a)})
            x += L * np.cos(a)
            level += L * np.sin(a)
        else:
            L = seg.get("depth_m", 0.4)
            if level > 1e-9:
                boxes.append({"x0": x, "len": L, "top": level, "width": width})
            if k in ("ice", "wet"):
                patches.append({"center_m": [x + L / 2, 0.0], "size_m": [L, width], "friction_mu": seg.get("friction_mu", 0.1 if k == "ice" else 0.3)})
            x += L
    if level > 1e-9:  # finish on a landing so the robot does not walk off a cliff into nothing
        boxes.append({"x0": x, "len": 1.0, "top": level, "width": 1.2})
    geoms = []
    for bx in boxes:
        T = 0.01 if "pitch" in bx else bx["top"] / 2 if bx["top"] > 0 else 0.005
        if "pitch" in bx:   # thin tilted plank whose top surface goes from 'top' to 'top + rise'
            a = bx["pitch"]
            cx = bx["x0"] + bx["len"] / 2
            cz = bx["top"] + bx["rise"] / 2 - T * np.cos(a)
            half = [bx["len"] / (2 * np.cos(a)), bx["width"] / 2, T]
            ctr = w(cx, 0.0)
            # rotation: yaw about z, then pitch up about the local y axis (nose up -> negative pitch about +y in MuJoCo)
            qz = np.array([np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
            qy = np.array([np.cos(-a / 2), 0, np.sin(-a / 2), 0])
            q = _qmul(qz, qy)
            geoms.append({"pos": [float(ctr[0]), float(ctr[1]), float(cz)], "quat": [float(v) for v in q], "size": [float(v) for v in half], "kind": "ramp"})
            # solid support under the ramp's high end is unnecessary: the plank is a rigid static geom
        else:
            ctr = w(bx["x0"] + bx["len"] / 2, 0.0)
            geoms.append({"pos": [float(ctr[0]), float(ctr[1]), float(bx["top"] / 2)], "quat": [float(np.cos(yaw / 2)), 0.0, 0.0, float(np.sin(yaw / 2))],
                          "size": [float(bx["len"] / 2), float(bx["width"] / 2), float(max(bx["top"] / 2, 0.002))], "kind": "box"})
    return geoms, patches


def _qmul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def route_length(terrain: dict) -> float:
    """Distance from the start to the end of the last segment, along the start heading."""
    x = terrain.get("start_ahead_m", 0.4)
    for seg in terrain["segments"]:
        x += seg.get("gap_m", 0.0)
        k = seg["kind"]
        if k in ("stairs_up", "stairs_down"):
            x += seg.get("count", 1) * seg.get("depth_m", 0.2)
        elif k == "curb":
            x += seg.get("depth_m", 0.3)
        elif k == "ramp_up":
            x += seg.get("length_m", 0.6) * float(np.cos(np.radians(seg.get("angle_deg", 0.0))))
        else:
            x += seg.get("depth_m", 0.4)
    return float(x)
