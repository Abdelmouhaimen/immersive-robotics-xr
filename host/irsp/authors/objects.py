"""Offline object author (M-09): a short sentence becomes a proposed ObjectSpec operation, shown with every number
before it is accepted. Templates only, no model and no network; the result is data that is validated against the
ObjectSpec schema and the live-bench limits like any other proposal (objects.check_object). Unknown phrasing yields a
"not understood" reply, never a guess at an object.
"""
from __future__ import annotations

import math
import re

SHAPES = [("sphere", r"\b(ball|sphere|marble|orb)s?\b"), ("box", r"\b(box|cube|block|brick)e?s?\b"),
          ("cylinder", r"\b(cylinder|can|tin|puck)s?\b"), ("capsule", r"\b(capsule|stick|rod|baton|pill)s?\b")]
DEFAULTS = {"sphere": ([0.03], 0.05), "box": ([0.025, 0.025, 0.025], 0.08), "cylinder": ([0.025, 0.04], 0.10),
            "capsule": ([0.01, 0.15], 0.06)}          # stick: 2 cm thick, 32 cm long overall, 60 g (light wood)
COLOURS = {"red": [0.86, 0.22, 0.2, 1], "blue": [0.17, 0.33, 0.79, 1], "green": [0.09, 0.53, 0.35, 1],
           "yellow": [0.95, 0.78, 0.15, 1], "orange": [0.95, 0.55, 0.15, 1], "purple": [0.42, 0.31, 0.73, 1],
           "white": [0.93, 0.93, 0.93, 1], "black": [0.15, 0.15, 0.17, 1]}
NAMES = {"sphere": "ball", "box": "box", "cylinder": "can", "capsule": "stick"}


def _num(pat: str, t: str) -> float | None:
    m = re.search(pat, t)
    return float(m.group(1).replace(",", ".")) if m else None


def _shape(t: str) -> str | None:
    for s, pat in SHAPES:
        if re.search(pat, t):
            return s
    return None


def _target(t: str, objects: list[dict]) -> dict | None:
    if not objects:
        return None
    s = _shape(t)
    named = [o for o in objects if o["object_id"] in t] or ([o for o in objects if o["shape"] == s] if s else [])
    return (named or objects)[-1]


def _new_id(shape: str, objects: list[dict]) -> str:
    base, used = NAMES[shape], {o["object_id"] for o in objects}
    if base not in used:
        return base
    i = 2
    while f"{base}-{i}" in used:
        i += 1
    return f"{base}-{i}"


def _place(t: str, size: list[float], shape: str, robot: dict) -> dict:
    """A numeric pose from a named place, relative to the robot as it stands now (the user sees the numbers)."""
    m = re.search(r"\b(?:in|into|on)\s+(?:my\s+)?(left|right)\s+(?:hand|palm)\b", t)
    if m:
        return {"kind": "in_hand", "side": m.group(1)}
    h = robot["heading_rad"]
    fwd, left = (math.cos(h), math.sin(h)), (-math.sin(h), math.cos(h))
    lying = shape in ("capsule", "cylinder") and size[1] > 2 * size[0]       # a stick or rod lies down, across the robot's path
    half_h = {"sphere": size[0], "box": size[-1], "cylinder": size[0] if lying else size[-1], "capsule": size[0]}[shape]
    x, y, z = robot["position_m"][0], robot["position_m"][1], half_h + 0.002
    d = _num(r"(\d+(?:[.,]\d+)?)\s*cm\s+(?:in front|ahead|away|behind|to the)", t)
    dist = d / 100 if d is not None else (0.22 if lying else 0.15)
    # lying: the body z axis (the stick's length) turned onto the robot's left axis = 90 deg about the forward axis
    quat = [round(math.cos(-math.pi / 4), 6), round(math.sin(-math.pi / 4) * fwd[0], 6), round(math.sin(-math.pi / 4) * fwd[1], 6), 0.0] \
        if lying else [1.0, 0.0, 0.0, 0.0]
    if re.search(r"\b(above|on top of|onto|drop it on|drop .* on) (?:the )?(robot|duck|head)\b", t):
        z = robot["position_m"][2] + 0.25
    elif re.search(r"\bbehind\b", t):
        x, y = x - fwd[0] * dist, y - fwd[1] * dist
    elif re.search(r"\b(?:to the |on the |at the )?left\b", t):
        x, y = x + left[0] * dist, y + left[1] * dist
    elif re.search(r"\b(?:to the |on the |at the )?right\b", t):
        x, y = x - left[0] * dist, y - left[1] * dist
    else:                                                     # default and "in front of the robot"
        x, y = x + fwd[0] * dist, y + fwd[1] * dist
    return {"kind": "world", "pose": {"position_m": [round(x, 4), round(y, 4), round(z, 4)], "orientation_wxyz": quat}}


def propose(text: str, objects: list[dict], robot: dict) -> dict:
    """-> {"op": spawn|edit|remove|clear|none, ...}. `objects`: live objects (object_id, shape, spec); `robot`: trunk
    position_m and heading_rad of robot A."""
    t = " " + text.lower().strip() + " "
    if re.search(r"\b(remove|delete|clear|take away|get rid of)\b", t):
        if re.search(r"\b(all|everything|every object|objects)\b", t):
            return {"op": "clear", "summary": "remove every object"}
        o = _target(t, objects)
        return {"op": "remove", "object_id": o["object_id"], "summary": f"remove {o['object_id']}"} if o else \
            {"op": "none", "message": "There is no object to remove."}
    edit = re.search(r"\b(heavier|lighter|bigger|larger|smaller|slipperier|slippery|grippier|grippy|sticky)\b", t)
    if edit and re.search(r"\b(make|turn|set)\b", t):
        o = _target(t, objects)
        if not o:
            return {"op": "none", "message": "There is no object to change."}
        spec = {k: (list(v) if isinstance(v, list) else v) for k, v in o["spec"].items()}
        w = edit.group(1)
        if w == "heavier":
            spec["mass_kg"] = round(spec["mass_kg"] * 2, 4)
        elif w == "lighter":
            spec["mass_kg"] = round(spec["mass_kg"] / 2, 4)
        elif w in ("bigger", "larger"):
            spec["size_m"] = [round(v * 1.5, 4) for v in spec["size_m"]]
        elif w == "smaller":
            spec["size_m"] = [round(v / 1.5, 4) for v in spec["size_m"]]
        elif w in ("slipperier", "slippery"):
            spec["friction_mu"] = 0.1
        else:
            spec["friction_mu"] = 1.4
        return {"op": "edit", "object_id": o["object_id"], "object": spec, "summary": f"make {o['object_id']} {w}"}
    shape = _shape(t)
    real = re.search(r"\b(real|physical|actual)\b", t) and shape
    if real and not re.search(r"\b(left|right)\s+(hand|palm)\b", t):
        return {"op": "none", "message": "Say which hand holds the real object, e.g. \"my real ball is in my right hand\"."}
    if not shape:
        return {"op": "none", "message": "Not understood. Try \"a ball in my right hand\", \"a 200 g box in front of the robot\", "
                                         "\"make the ball heavier\" or \"remove everything\"."}
    size, mass = list(DEFAULTS[shape][0]), DEFAULTS[shape][1]
    if shape == "capsule" and re.search(r"\blong\b", t) and not re.search(r"\d\s*cm", t):
        size = [size[0], 0.24]
    if re.search(r"\b(big|large|huge)\b", t):
        size = [round(v * 1.6, 4) for v in size]
    if re.search(r"\b(small|tiny|little)\b", t):
        size = [round(v * 0.6, 4) for v in size]
    if re.search(r"\bheavy\b", t):
        mass = round(mass * 3, 4)
    if re.search(r"\blight\b", t):
        mass = round(mass * 0.5, 4)
    cm = _num(r"(\d+(?:[.,]\d+)?)\s*(?:cm|centimet(?:er|re)s?)\b(?!\s+(?:in front|ahead|away|behind|to the))", t)
    if cm is not None:
        v = cm / 100
        if shape == "sphere":
            size = [round(v if re.search(r"\bradius\b", t) else v / 2, 4)]
        elif shape == "box":
            size = [round(v / 2, 4)] * 3
        elif shape == "capsule" and not re.search(r"\b(thick|wide|across)\b", t):
            size = [size[0], round(max(v / 2 - size[0], 0.01), 4)]          # "a 40 cm stick": its length, caps included
        else:
            size = [size[0], round(v / 2, 4)] if re.search(r"\blong\b", t) else [round(v / 2, 4), size[1]]
    g = _num(r"(\d+(?:[.,]\d+)?)\s*(?:g|grams?)\b", t)
    kg = _num(r"(\d+(?:[.,]\d+)?)\s*(?:kg|kilo(?:gram)?s?)\b", t)
    if g is not None:
        mass = g / 1000
    if kg is not None:
        mass = kg
    obj = {"id": _new_id(shape, objects), "shape": shape, "size_m": size, "mass_kg": round(mass, 4),
           "placement": _place(t, size, shape, robot)}
    if re.search(r"\b(slippery|icy|smooth)\b", t):
        obj["friction_mu"] = 0.1
    elif re.search(r"\b(grippy|rubber|sticky)\b", t):
        obj["friction_mu"] = 1.4
    for name, rgba in COLOURS.items():
        if re.search(rf"\b{name}\b", t):
            obj["rgba"] = rgba
    where = f"in your {obj['placement']['side']} hand" if obj["placement"]["kind"] == "in_hand" else "at the position shown"
    if real:                                           # M-16 first deliverable (REQ-MRO-007/008): a disclosed approximation
        obj["id"] = obj["id"].replace(NAMES[shape], f"real-{NAMES[shape]}", 1)
        side = obj["placement"]["side"]
        return {"op": "spawn", "object": obj,
                "association": {"kind": "real_object_twin", "method": "hand_relative_fixed_offset", "side": side,
                                "uncertainty": "not measured", "confirm": "two_hand"},
                "summary": f"{obj['id']}: twin of your real {NAMES[shape]}, {mass * 1000:.0f} g, assumed in your {side} hand (not tracked itself)"}
    return {"op": "spawn", "object": obj, "summary": f"{obj['id']}: {shape}, {mass * 1000:.0f} g, {where}"}
