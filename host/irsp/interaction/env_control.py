"""Live environment edits on the bench (M-08: "lower gravity", "make the floor grippier"), spoken or typed.

A sentence becomes a proposed change with every number shown; it is checked against the robot's bounds profile
(out of range = rejected, never clamped), applied only after an explicit accept, at a control-step boundary, and
journalled with the exact values so the session replays bit for bit. Templates only: no model, no network.
"""
from __future__ import annotations

import math
import re

import numpy as np

from ..sim.runtime import uuid7

PLACES = {"moon": 1.62, "mars": 3.71, "earth": 9.81, "normal": 9.81, "jupiter": 24.79}
G0 = 9.81


def _num(pat: str, t: str) -> float | None:
    m = re.search(pat, t)
    return float(m.group(1).replace(",", ".")) if m else None


def is_env_text(text: str) -> bool:
    return bool(re.search(r"\b(gravity|floor|ground|friction|slope|slippery|slippier|slick|icy|ice|grippy|grippier|sticky|uphill|downhill|tilt|incline|moon|mars|jupiter|environment)\b",
                          text.lower()))


def parse(text: str, current: dict) -> dict:
    """-> {"change": {...} | None, "summary" | "message"}; `current` = {"gravity_mps2", "friction_mu", "slope_pitch_rad", "slope_roll_rad"}."""
    t = " " + text.lower().strip() + " "
    ch: dict = {}
    if re.search(r"\b(reset|default|normal) (the )?(environment|world|everything)\b", t):
        return {"change": {"gravity_mps2": G0, "friction_mu": 1.0, "slope_pitch_rad": 0.0, "slope_roll_rad": 0.0}, "summary": "back to normal"}
    if "gravity" in t or any(p in t for p in PLACES if p not in ("normal", "earth")):
        g = _num(r"gravity[^0-9]{0,12}(\d+(?:[.,]\d+)?)", t) or _num(r"(\d+(?:[.,]\d+)?)\s*(?:m/s2|m/s²|m/s\^2)", t)
        place = next((p for p in PLACES if re.search(rf"\b{p}\b", t)), None)
        if g is None and place:
            g = PLACES[place]
        elif g is None and re.search(r"\b(lower|less|reduce|weaker|half)\b", t):
            g = round(current["gravity_mps2"] / 2, 3)
        elif g is None and re.search(r"\b(higher|more|stronger|heavier|double)\b", t):
            g = round(current["gravity_mps2"] * 1.5 if "double" not in t else current["gravity_mps2"] * 2, 3)
        if g is not None:
            ch["gravity_mps2"] = g
    if re.search(r"\b(floor|ground|friction|slippery|slippier|slick|icy|ice|grippy|grippier|sticky|rubber|wet)\b", t):
        mu = _num(r"friction[^0-9]{0,12}(\d+(?:[.,]\d+)?)", t) or _num(r"\bmu[^0-9]{0,4}(\d+(?:[.,]\d+)?)", t)
        if mu is None:
            # owner direction 2026-12-05: plain "slippery" is 0.3, the lowest friction at which the Microduck still follows
            # a path (0.2: 2.5 m off a 50 cm circle; 0.05: it falls without being touched). Lower values must be asked for.
            if re.search(r"\b(icy|ice)\b", t):
                mu = 0.05
            elif re.search(r"\b(very|really|extremely|super) (slippery|slick|wet)\b", t):
                mu = 0.2
            elif re.search(r"\b(slippery|slippier|slick|wet)\b", t):
                mu = 0.3
            elif re.search(r"\b(grippy|grippier|sticky|rubber)\b", t):
                mu = 1.3
            elif re.search(r"\bnormal (floor|ground|friction)\b", t):
                mu = 1.0
        if mu is not None:
            ch["friction_mu"] = mu
    if re.search(r"\b(slope|uphill|downhill|tilt|incline|flat)\b", t):
        deg = _num(r"(\d+(?:[.,]\d+)?)\s*(?:°|deg|degrees?)", t)
        rad = _num(r"(\d+(?:[.,]\d+)?)\s*rad", t)
        a = math.radians(deg) if deg is not None else rad
        if re.search(r"\bflat\b", t):
            ch["slope_pitch_rad"], ch["slope_roll_rad"] = 0.0, 0.0
        elif a is not None:
            key = "slope_roll_rad" if re.search(r"\b(sideways|side|roll|left|right)\b", t) else "slope_pitch_rad"
            ch[key] = round(-a if "downhill" in t else a, 4)
    if not ch:
        return {"change": None, "message": "Not understood. Try \"moon gravity\", \"make the floor slippery\", \"a 10 degree uphill\" or \"reset the environment\"."}
    parts = []
    if "gravity_mps2" in ch:
        parts.append(f"gravity {ch['gravity_mps2']:g} m/s²")
    if "friction_mu" in ch:
        mu = ch["friction_mu"]
        parts.append(f"floor friction {mu:g} (normal floor 1)" + (
            " · warning: below 0.3 the walking policy may not steer or stay up (Microduck, measured: 0.2 drifted 2.5 m off a "
            "50 cm circle, 0.05 fell without being touched)" if mu < 0.3 else ""))
    if "slope_pitch_rad" in ch or "slope_roll_rad" in ch:
        parts.append(f"slope {math.degrees(ch.get('slope_pitch_rad', current['slope_pitch_rad'])):.0f}° pitch, "
                     f"{math.degrees(ch.get('slope_roll_rad', current['slope_roll_rad'])):.0f}° roll")
    return {"change": ch, "summary": ", ".join(parts)}


def check(change: dict, bounds: dict) -> list[str]:
    why = []
    g = change.get("gravity_mps2")
    if g is not None:
        lo, hi = bounds["gravity_magnitude_range_mps2"]
        if not lo <= g <= hi:
            why.append(f"gravity {g:g} m/s² is outside {lo:g}-{hi:g} m/s² for this robot")
    mu = change.get("friction_mu")
    if mu is not None:
        lo, hi = bounds["ground_friction_mu_range"]
        if not lo <= mu <= hi:
            why.append(f"floor friction {mu:g} is outside {lo:g}-{hi:g}")
    for k in ("slope_pitch_rad", "slope_roll_rad"):
        v = change.get(k)
        if v is not None and abs(v) > bounds["max_slope_rad"]:
            why.append(f"slope {math.degrees(v):.0f}° exceeds the {math.degrees(bounds['max_slope_rad']):.0f}° limit")
    return why


def gravity_vector(g: float, pitch: float, roll: float) -> list[float]:
    cp, sp, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    return [round(float(x), 6) for x in Rx @ Ry @ np.array([0.0, 0.0, -g])]


def apply_entry(robots, e: dict) -> None:
    """Apply a journalled env_changed entry to every robot's simulation (live and replay)."""
    for r in robots:
        m = r.sim.model
        m.opt.gravity[:] = e["gravity_vector_mps2"]
        for g in r.sim.foot_geoms:
            m.geom_friction[g, 0] = e["friction_mu"]


class EnvControl:
    def __init__(self, session, bounds: dict):
        self.s, self.bounds = session, bounds
        self.state = {"gravity_mps2": G0, "friction_mu": 1.0, "slope_pitch_rad": 0.0, "slope_roll_rad": 0.0}
        self.proposals: dict[str, dict] = {}
        self.queue: list[dict] = []

    def propose(self, text: str) -> dict:
        r = parse(text, self.state)
        if r["change"] is None:
            p = {"proposal_id": uuid7(), "text": text[:200], "status": "rejected", "problems": [r["message"]], "change": None}
        else:
            problems = check(r["change"], self.bounds)
            p = {"proposal_id": uuid7(), "text": text[:200], "status": "rejected" if problems else "valid", "problems": problems,
                 "change": r["change"], "summary": r["summary"]}
        self.proposals = dict(list(self.proposals.items())[-4:])
        self.proposals[p["proposal_id"]] = p
        return {"type": "env_proposal", **p}

    def accept(self, proposal_id: str) -> dict:
        p = self.proposals.pop(str(proposal_id), None)
        if p is None:
            return {"type": "refused", "message": "unknown or expired proposal"}
        if p["status"] != "valid":
            return {"type": "refused", "message": "this proposal was rejected: " + "; ".join(p["problems"])}
        self.queue.append(p)
        return {"type": "env_queued", "proposal_id": p["proposal_id"]}

    def before_step(self, step: int) -> None:
        for p in self.queue:
            self.state.update(p["change"])
            st = self.state
            e = {"step": step, "type": "env_changed", "gravity_mps2": st["gravity_mps2"], "friction_mu": st["friction_mu"],
                 "slope_pitch_rad": st["slope_pitch_rad"], "slope_roll_rad": st["slope_roll_rad"],
                 "gravity_vector_mps2": gravity_vector(st["gravity_mps2"], st["slope_pitch_rad"], st["slope_roll_rad"]),
                 "text": p["text"]}
            self.s.journal.append(e)
            apply_entry(self.s.robots, e)
            self.s._event({"event": "environment_changed", "summary": p.get("summary", "")})
        self.queue = []

    def reapply(self) -> None:
        """After a robot reset (mj_resetData keeps model fields, but be explicit): nothing to do; model fields persist."""

    def snapshot(self) -> dict:
        st = self.state
        return {"gravity_mps2": st["gravity_mps2"], "friction_mu": st["friction_mu"],
                "slope_deg": [round(math.degrees(st["slope_pitch_rad"]), 1), round(math.degrees(st["slope_roll_rad"]), 1)]}
