"""Motion plans (2026-12-05): "walk in a circle of 1 m diameter" becomes a short list of velocity-command segments.

One parser and one compiler serve the live bench (spoken or typed, applied after ACCEPT, journalled as ordinary
`command` entries so a session replays bit for bit) and authored scenarios (`robot.command` + `command_change`
perturbations). Templates only: no model, no network, nothing executable.

What a plan is, honestly: the robot's walking policy is given a velocity command (forward, sideways, turn rate) that
an ideal walker would follow along the stated path, for example a circle of diameter d at speed v needs a turn rate
of 2v/d. The policy tracks commands imperfectly, so the path actually walked differs; the live bench measures it
(fitted diameter, distance walked, angle turned) and shows both. Out-of-range values are rejected with the reason,
never clamped. When the user gives no speed, a speed that fits the robot's limits is chosen and stated.
"""
from __future__ import annotations

import math
import re

SPEED_MIN_MPS = 0.05          # below this the walking policies shuffle in place rather than walk a path
YAW_USE = 0.8                 # a chosen (not stated) speed uses at most 80 % of the turn-rate limit
TURN_RATE_DEFAULT = 0.5       # rad/s for turns and square corners when none is stated
MAX_PATH_M = 4.0              # largest diameter / side / distance (same scale as the terrain route limit)
MAX_CYCLE_S = 120.0           # one cycle of a plan must fit a batch run (scenario.MAX_DURATION_S)

MOTION_WORDS = re.compile(
    r"\b(circles?|circular|square|figure[- ]?(?:8|eight)|spin|spinning|rotate|rotating|turn(?:s|ing)?\s+(?:left|right|around|\d+)|step(?:s)?\s+(?:to the\s+)?(?:left|right|forward|back)|"
    r"walk(?:s|ing)?|mov(?:e|es|ing)|go(?:es)?\s+(?:forward|backward|back|straight|left|right)|forwards?|backwards?|sideways|strafe|"
    r"stand still|stop (?:walking|moving)|laps?|clockwise|counter-?clockwise)\b")
OBJECT_WORDS = re.compile(r"\b(ball|sphere|box|cube|block|brick|stick|rod|can|cylinder|capsule|object)s?\b")
NUM = r"(\d+(?:[.,]\d+)?)"


def is_motion_text(text: str) -> bool:
    t = text.lower()
    return bool(MOTION_WORDS.search(t)) and not OBJECT_WORDS.search(t)


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def _length(t: str, keys: str) -> tuple[float | None, str | None]:
    """A length next to one of `keys` ("diameter", "radius", "side", ...), in metres, and an assumption note."""
    unit = r"\s*(m\b|meters?\b|metres?\b|cm\b|centimet(?:er|re)s?\b|mm\b)?"
    for pat in (rf"{NUM}{unit}\s*(?:in\s+)?(?:{keys})", rf"(?:{keys})\s*(?:of|is|=|:)?\s*{NUM}{unit}"):
        m = re.search(pat, t)
        if m:
            v, u = _f(m.group(1)), (m.group(2) or "").strip()
            if u.startswith("c"):
                return v / 100, None
            if u.startswith("mm"):
                return v / 1000, None
            return v, (None if u else f"{v:g} with no unit: taken as metres")
    return None, None


def _speed(t: str) -> float | None:
    m = re.search(NUM + r"\s*(?:m/s|meters? per second|metres? per second|mps)\b", t)
    if m:
        return _f(m.group(1))
    m = re.search(NUM + r"\s*(?:cm/s|centimet(?:er|re)s? per second)\b", t)
    return _f(m.group(1)) / 100 if m else None


def _laps(t: str) -> int | None:
    words = {"once": 1, "one": 1, "twice": 2, "two": 2, "three": 3, "thrice": 3, "four": 4, "five": 5}
    m = re.search(r"\b(\d+|one|two|three|four|five)\s*(?:laps?|times|rounds?|loops?)\b", t)
    if m:
        g = m.group(1)
        return int(g) if g.isdigit() else words[g]
    m = re.search(r"\b(once|twice|thrice)\b", t)
    return words[m.group(1)] if m else None


def parse(text: str, max_cmd: dict, default_speed: float) -> dict:
    """-> {"plan": {...}} or {"plan": None, "message": ...}. `max_cmd` = bounds_profile.max_command."""
    t = " " + text.lower().replace("-", " ").strip() + " "
    t = t.replace("counter clockwise", "counterclockwise").replace("anti clockwise", "counterclockwise")
    t = re.sub(r"\b(half a|a half) (met(?:er|re))", r"0.5 \2", t)       # spoken sizes: "half a metre"
    t = re.sub(r"\b(a|one) (met(?:er|re))", r"1 \2", t)
    notes: list[str] = []
    speed = _speed(t)
    if speed is None and re.search(r"\b(slow|slowly)\b", t):
        speed, _ = round(default_speed * 0.5, 3), notes.append(f"slowly: {default_speed * 0.5:.2f} m/s")
    elif speed is None and re.search(r"\b(fast|quickly|quick)\b", t):
        speed, _ = round(max_cmd["forward_mps"] * 0.9, 3), notes.append(f"fast: {max_cmd['forward_mps'] * 0.9:.2f} m/s")
    laps = _laps(t)
    right = bool(re.search(r"\b(right|clockwise)\b", t)) and "counterclockwise" not in t
    rate = None
    m = re.search(NUM + r"\s*(?:rad/s|radians? per second)", t)
    if m:
        rate = _f(m.group(1))
    m = re.search(NUM + r"\s*(?:deg(?:rees?)?/s|degrees? per second)", t)
    if m:
        rate = math.radians(_f(m.group(1)))

    if re.search(r"\b(stand still|stop (walking|moving)|stay still|stand up|halt)\b", t) or re.fullmatch(r"\s*(stop|stand)\s*", t):
        return {"plan": {"kind": "stop", "notes": notes}}
    if re.search(r"\bfigure\s*(8|eight)\b", t):
        d, note = _length(t, r"diameter|wide|across|loops?")
        if d is None:
            r_, note = _length(t, "radius")
            d = 2 * r_ if r_ is not None else None
        if d is None:
            d = 0.6
            notes.append("no size given: loops of 0.6 m diameter")
        if note:
            notes.append(note)
        return {"plan": {"kind": "figure_eight", "diameter_m": d, "speed_mps": speed, "laps": laps, "notes": notes}}
    if re.search(r"\b(circles?|circular|round in|around in a)\b", t) or re.search(r"\b(diameter|radius)\b", t):
        d, note = _length(t, r"diameter|wide|across")
        if d is None:
            r_, note = _length(t, "radius")
            d = 2 * r_ if r_ is not None else None
        if d is None:
            d, note = _length(t, r"circles?")            # "a 1 m circle"
        if d is None:
            d = 0.6
            notes.append("no size given: 0.6 m diameter")
        if note:
            notes.append(note)
        return {"plan": {"kind": "circle", "diameter_m": d, "direction": "right" if right else "left", "speed_mps": speed,
                         "laps": laps, "notes": notes}}
    if re.search(r"\bsquare\b", t):
        s, note = _length(t, r"sides?|squares?|wide|each side")
        if s is None:
            s = 0.5
            notes.append("no size given: 0.5 m sides")
        if note:
            notes.append(note)
        return {"plan": {"kind": "square", "side_m": s, "direction": "right" if right else "left", "speed_mps": speed,
                         "yaw_rate_radps": rate, "laps": laps, "notes": notes}}
    if re.search(r"\b(spin|spinning|rotate|rotating|turn(s|ing)?)\b", t) and not re.search(r"\b(walk|go|move)s?\b.*\b(forward|backward)", t):
        ang = None
        m = re.search(NUM + r"\s*(?:°|deg\b|degrees?)(?!\s*(?:/s|per))", t)
        if m:
            ang = _f(m.group(1))
        elif re.search(r"\bturn(s|ing)? around\b|\babout face\b", t):
            ang = 180.0
        elif re.search(r"\b(full turn|full circle|360)\b", t):
            ang = 360.0
        return {"plan": {"kind": "turn", "direction": "right" if right else "left", "angle_deg": ang, "yaw_rate_radps": rate,
                         "laps": laps, "notes": notes}}
    if re.search(r"\b(sideways|strafe|side step|sidestep|step (to the )?(left|right))\b", t):
        dist, note = _length(t, r"(?:to the )?(?:left|right)|sideways|away")
        if note:
            notes.append(note)
        return {"plan": {"kind": "sideways", "direction": "right" if right else "left", "distance_m": dist, "speed_mps": speed, "notes": notes}}
    if re.search(r"\b(walk|walks|walking|move|moves|moving|go|goes|forwards?|backwards?|straight|back)\b", t):
        back = bool(re.search(r"\b(backwards?|back up|go back|walk back|reverse)\b", t))
        dist, note = _length(t, r"forwards?|backwards?|ahead|straight|back")
        if dist is None:
            m = re.search(NUM + r"\s*(m\b|meters?\b|metres?\b|cm\b|centimet\w*)(?!\s*/)", t)
            if m:
                dist = _f(m.group(1)) / (100 if m.group(2).startswith("c") else 1)
        if note:
            notes.append(note)
        return {"plan": {"kind": "straight", "direction": "backward" if back else "forward", "distance_m": dist, "speed_mps": speed,
                         "notes": notes}}
    return {"plan": None, "message": ("Not understood as a motion. Try \"walk in a circle of 1 m diameter\", \"turn 90 degrees left\", "
                                      "\"walk forward 1 m\", \"a square of 50 cm\", \"a figure eight\" or \"stand still\".")}


def compile_plan(plan: dict, max_cmd: dict, default_speed: float) -> tuple[list[dict], bool, list[str], list[str]]:
    """plan -> (segments of one cycle [{"command": [vx, vy, wz], "duration_s"}], loops, problems, notes). Problems are
    rejections with the reason; nothing is clamped. A chosen speed (none stated) is stated in the notes."""
    k, notes, why = plan["kind"], list(plan.get("notes", [])), []
    vmax, ymax, lmax = max_cmd["forward_mps"], max_cmd["yaw_rate_radps"], max_cmd["lateral_mps"]
    v_stated = plan.get("speed_mps")
    laps = plan.get("laps")
    if laps is not None and not 1 <= laps <= 20:
        why.append(f"{laps} laps: 1-20 allowed")

    def fit_speed(r: float) -> float | None:
        """Speed for a turn of radius r: the stated one (checked), else the default lowered to fit the turn limit."""
        if v_stated is not None:
            if v_stated > vmax:
                why.append(f"{v_stated:g} m/s is above this robot's {vmax:g} m/s limit")
            elif v_stated < SPEED_MIN_MPS:
                why.append(f"{v_stated:g} m/s is below {SPEED_MIN_MPS} m/s: the robot would not walk a path")
            elif v_stated / r > ymax + 1e-9:
                why.append(f"at {v_stated:g} m/s a {2 * r:g} m circle needs {v_stated / r:.2f} rad/s of turning; the limit is {ymax:g} rad/s "
                           f"(go at most {ymax * r:.2f} m/s, or make it at least {2 * v_stated / ymax:.2f} m across)")
            return v_stated
        v = min(default_speed, YAW_USE * ymax * r, vmax)
        if v < SPEED_MIN_MPS:
            why.append(f"a {2 * r:g} m circle is too tight for this robot: the smallest is about {2 * SPEED_MIN_MPS / (YAW_USE * ymax):.2f} m across")
            return None
        notes.append(f"speed {v:.2f} m/s (chosen to fit the {ymax:g} rad/s turn limit)" if v < default_speed - 1e-9 else f"speed {v:.2f} m/s")
        return v

    def size_ok(name: str, v: float) -> bool:
        if not 0 < v <= MAX_PATH_M:
            why.append(f"{name} {v:g} m is outside 0-{MAX_PATH_M:g} m" + (" (did you mean centimetres?)" if v > MAX_PATH_M and v <= 400 else ""))
            return False
        return True

    def turn_rate() -> float:
        w = plan.get("yaw_rate_radps")
        if w is None:
            return min(TURN_RATE_DEFAULT, ymax)
        if not 0 < w <= ymax:
            why.append(f"turn rate {w:g} rad/s is outside 0-{ymax:g} rad/s")
        return w

    segs: list[dict] = []
    loops = False
    sign = -1.0 if plan.get("direction") == "right" else 1.0
    if k == "stop":
        segs = [{"command": [0.0, 0.0, 0.0], "duration_s": 0.0}]
    elif k == "circle":
        d = plan["diameter_m"]
        if size_ok("diameter", d):
            r = d / 2
            v = fit_speed(r)
            if v is not None:
                segs = [{"command": [v, 0.0, sign * v / r], "duration_s": 2 * math.pi * r / v}]
                loops = laps is None
    elif k == "figure_eight":
        d = plan["diameter_m"]
        if size_ok("loop diameter", d):
            r = d / 2
            v = fit_speed(r)
            if v is not None:
                T = 2 * math.pi * r / v
                segs = [{"command": [v, 0.0, v / r], "duration_s": T}, {"command": [v, 0.0, -v / r], "duration_s": T}]
                loops = laps is None
    elif k == "square":
        s = plan["side_m"]
        if size_ok("side", s):
            v = v_stated if v_stated is not None else min(default_speed, vmax)
            if v_stated is not None and not SPEED_MIN_MPS <= v <= vmax:
                why.append(f"{v:g} m/s is outside {SPEED_MIN_MPS}-{vmax:g} m/s")
            elif v_stated is None:
                notes.append(f"speed {v:.2f} m/s, corners turned in place")
            w = turn_rate()
            for _ in range(4):
                segs += [{"command": [v, 0.0, 0.0], "duration_s": s / v}, {"command": [0.0, 0.0, sign * w], "duration_s": (math.pi / 2) / w}]
            loops = laps is None
    elif k == "turn":
        w = turn_rate()
        ang = plan.get("angle_deg")
        if ang is not None and not 0 < ang <= 3600:
            why.append(f"{ang:g}° is outside 0-3600°")
        T = math.radians(ang) / w if ang else 2 * math.pi / w
        segs = [{"command": [0.0, 0.0, sign * w], "duration_s": T}]
        loops = ang is None and laps is None
        if ang is None:
            notes.append(f"turning at {w:.2f} rad/s until told otherwise" if laps is None else f"{w:.2f} rad/s")
    elif k == "straight":
        v = v_stated if v_stated is not None else min(default_speed, vmax)
        if not SPEED_MIN_MPS <= v <= vmax:
            why.append(f"{v:g} m/s is outside {SPEED_MIN_MPS}-{vmax:g} m/s for this robot")
        elif v_stated is None:
            notes.append(f"speed {v:.2f} m/s")
        sgn = -1.0 if plan["direction"] == "backward" else 1.0
        dist = plan.get("distance_m")
        if dist is not None and size_ok("distance", dist):
            segs = [{"command": [sgn * v, 0.0, 0.0], "duration_s": dist / v}]
        elif dist is None:
            segs = [{"command": [sgn * v, 0.0, 0.0], "duration_s": 10.0}]
            loops = True
            notes.append("until told otherwise")
    elif k == "sideways":
        v = v_stated if v_stated is not None else min(0.5 * default_speed, lmax)
        if not SPEED_MIN_MPS <= v <= lmax:
            why.append(f"{v:g} m/s sideways is outside {SPEED_MIN_MPS}-{lmax:g} m/s for this robot")
        dist = plan.get("distance_m")
        if dist is not None and size_ok("distance", dist):
            segs = [{"command": [0.0, sign * v, 0.0], "duration_s": dist / v}]
        elif dist is None:
            segs = [{"command": [0.0, sign * v, 0.0], "duration_s": 10.0}]
            loops = True
    else:
        why.append(f"unknown motion {k!r}")
    cycle = sum(s["duration_s"] for s in segs)
    if cycle > MAX_CYCLE_S:
        why.append(f"one cycle takes {cycle:.0f} s; the limit is {MAX_CYCLE_S:.0f} s")
    for s in segs:
        s["command"] = [round(x, 5) for x in s["command"]]
        s["duration_s"] = round(s["duration_s"], 4)
    if laps and segs and k not in ("stop", "straight", "sideways"):
        segs = segs * int(laps)
    return segs, loops, why, notes


def summary(plan: dict, segs: list[dict], loops: bool) -> str:
    k = plan["kind"]
    if k == "stop":
        return "stand still"
    v = abs(segs[0]["command"][0] or segs[0]["command"][1]) if segs else 0.0
    rep = "" if not plan.get("laps") else f", {plan['laps']} lap{'s' if plan['laps'] > 1 else ''}"
    tail = " (repeats)" if loops else ""
    if k == "circle":
        return f"walk a circle {plan['diameter_m']:g} m across, turning {plan['direction']}, at {v:.2f} m/s{rep}{tail}"
    if k == "figure_eight":
        return f"walk a figure eight of {plan['diameter_m']:g} m loops at {v:.2f} m/s{rep}{tail}"
    if k == "square":
        return f"walk a square of {plan['side_m']:g} m sides, turning {plan['direction']}, at {v:.2f} m/s{rep}{tail}"
    if k == "turn":
        w = abs(segs[0]["command"][2]) if segs else 0.0
        return f"turn {plan['direction']}" + (f" {plan['angle_deg']:g}°" if plan.get("angle_deg") else "") + f" in place at {w:.2f} rad/s{tail}"
    if k == "straight":
        return f"walk {plan['direction']}" + (f" {plan['distance_m']:g} m" if plan.get("distance_m") else "") + f" at {v:.2f} m/s{tail}"
    if k == "sideways":
        return f"step sideways to the {plan['direction']}" + (f" {plan['distance_m']:g} m" if plan.get("distance_m") else "") + f" at {v:.2f} m/s{tail}"
    return k


def propose(text: str, max_cmd: dict, default_speed: float) -> dict:
    """Parse + compile. -> {"status": valid|rejected, "plan", "segments", "loops", "summary", "problems", "notes"}."""
    p = parse(text, max_cmd, default_speed)
    if p["plan"] is None:
        return {"status": "rejected", "plan": None, "segments": [], "loops": False, "summary": "", "problems": [p["message"]], "notes": []}
    segs, loops, why, notes = compile_plan(p["plan"], max_cmd, default_speed)
    return {"status": "rejected" if why else "valid", "plan": p["plan"], "segments": segs, "loops": loops,
            "summary": summary(p["plan"], segs, loops) if not why else p["plan"]["kind"].replace("_", " "), "problems": why, "notes": notes}


def path(segs: list[dict], x: float, y: float, heading: float, dt: float = 0.05, max_points: int = 160) -> list[list[float]]:
    """The ideal path of one pass through `segs` from (x, y, heading) in the world frame (unicycle model; the walk
    the policy actually produces differs and is measured separately)."""
    pts = [[x, y]]
    for s in segs:
        vx, vy, wz = s["command"]
        n = max(1, int(math.ceil(s["duration_s"] / dt)))
        h = s["duration_s"] / n
        for _ in range(n):
            c, sn = math.cos(heading), math.sin(heading)
            x += (c * vx - sn * vy) * h
            y += (sn * vx + c * vy) * h
            heading += wz * h
            pts.append([x, y])
    if len(pts) > max_points:
        step = len(pts) / max_points
        pts = [pts[int(i * step)] for i in range(max_points)] + [pts[-1]]
    return [[round(a, 4), round(b, 4)] for a, b in pts]


def fit_circle(pts: list[tuple[float, float]]) -> tuple[float, float, float] | None:
    """Least-squares circle (Kasa) through 2-D points -> (cx, cy, r), or None when degenerate."""
    n = len(pts)
    if n < 8:
        return None
    sx = sy = sxx = syy = sxy = sxz = syz = sz = 0.0
    for x, y in pts:
        z = x * x + y * y
        sx += x; sy += y; sxx += x * x; syy += y * y; sxy += x * y; sxz += x * z; syz += y * z; sz += z
    a = [[sxx, sxy, sx], [sxy, syy, sy], [sx, sy, n]]
    b = [sxz, syz, sz]
    det = (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
           + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
    if abs(det) < 1e-12:
        return None

    def solve(col: int) -> float:
        m = [row[:] for row in a]
        for i in range(3):
            m[i][col] = b[i]
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])) / det
    A, B, C = solve(0), solve(1), solve(2)
    cx, cy = A / 2, B / 2
    r2 = C + cx * cx + cy * cy
    return (cx, cy, math.sqrt(r2)) if r2 > 0 else None


def to_scenario_plan(plan: dict, segs: list[dict], loops: bool, default_speed: float, start_s: float = 0.5) -> tuple[dict, list[dict], float]:
    """Like to_scenario, but a followable plan becomes one path_follow perturbation (closed loop, as on the live bench).
    The returned end time is the ideal plan time; the real walk is slower, so callers give the run extra time."""
    if not followable(plan, segs):
        return to_scenario(segs, start_s)
    cmd = {"forward_mps": 0.0, "lateral_mps": 0.0, "yaw_rate_radps": 0.0}
    t_ideal = sum(s["duration_s"] for s in segs)
    pf = {"id": "motion-path", "type": "path_follow", "label": f"walk the path: {plan['kind'].replace('_', ' ')}",
          "start_s": start_s, "kind": plan["kind"], "segments": [{"command": s["command"], "duration_s": s["duration_s"]} for s in segs][:200],
          "loops": bool(loops), "follower": FOLLOWER_ID, "lookahead_m": lookahead_for(default_speed)}
    return cmd, [pf], start_s + t_ideal


def to_scenario(segs: list[dict], start_s: float = 0.0) -> tuple[dict, list[dict], float]:
    """-> (robot.command for t < start_s, command_change perturbations, end time of the plan). Before `start_s` the
    robot stands (zero command) so it settles; each segment becomes one command_change, and a final one stands still."""
    cmd = {"forward_mps": 0.0, "lateral_mps": 0.0, "yaw_rate_radps": 0.0}
    out, t = [], start_s
    for i, s in enumerate(segs):
        vx, vy, wz = s["command"]
        out.append({"id": f"motion-{i + 1}", "type": "command_change", "label": f"motion segment {i + 1}",
                    "command": {"forward_mps": vx, "lateral_mps": vy, "yaw_rate_radps": wz}, "start_s": round(t, 4)})
        t += s["duration_s"]
    if out:                                               # then stand still (a plan ends; it does not keep its last command)
        out.append({"id": f"motion-{len(out) + 1}", "type": "command_change", "label": "motion done: stand still",
                    "command": {"forward_mps": 0.0, "lateral_mps": 0.0, "yaw_rate_radps": 0.0}, "start_s": round(t, 4)})
    return cmd, out, t


# ------------------------------------------------------------------ closed-loop path following (2026-12-05)
FOLLOWER_ID = "pure-pursuit@1.0.0"
FOLLOW_KINDS = ("circle", "figure_eight", "square", "straight", "turn")
HEADING_GAIN = 3.0            # rad/s of turn command per rad of heading error (the policies turn far less than commanded)
TURN_IN_PLACE_RAD = 1.2       # target more than ~70 deg off the heading: turn hard while stepping slowly forward
TURN_STEP_FRACTION = 0.5      # forward speed while turning hard, as a fraction of the path speed. The walking policies
                              # barely turn on the spot (upstream velstand notes: 0.12-0.45 rad/s for a 1 rad/s command,
                              # about 0 at 0.3 rad/s) but turn while walking, so a "turn" is a tight walking arc
ARRIVE_M = 0.04
ARRIVE_RAD = math.radians(4)


def lookahead_for(default_speed: float) -> float:
    """Pure-pursuit look-ahead scaled to the robot: 0.16 m for the Microduck (0.2 m/s), 0.4 m for the G1/Go2 (0.5 m/s)."""
    return round(max(0.12, 0.8 * default_speed), 3)


def followable(plan: dict, segs: list[dict]) -> bool:
    if plan["kind"] == "turn":
        return bool(plan.get("angle_deg")) and len(segs) >= 1          # a stated angle, not "keep spinning"
    return plan["kind"] in FOLLOW_KINDS


class Follower:
    """Steers a walking policy along the ideal path of `segs` (a pure-pursuit path follower, like the navigation layer
    of a real robot). Open-loop velocity commands drift because the policies track them loosely (measured 2026-12-05 on
    the Microduck: about half the commanded speed, and 20-36 % of the commanded turn rate, worse at gentle rates, so a
    commanded 2 m circle walked off 5.8 m in 163 s). Each control step: find the robot's progress along the path, aim at
    the point `lookahead` metres further on, and command a turn proportional to the heading error, slowing (or turning
    on the spot) when the error is large. The output is a velocity command inside the robot's limits; the policy still
    decides every step. Deterministic: the same poses give the same commands, so runs replay bit for bit.

    kind "turn": a heading controller to the stated angle instead of a path, stepping slowly forward while it turns."""

    def __init__(self, kind: str, segs: list[dict], loops: bool, x: float, y: float, h: float, max_cmd: dict, lookahead: float):
        self.kind, self.loops, self.L = kind, loops, lookahead
        self.wmax = 0.9 * max_cmd["yaw_rate_radps"]
        self.done, self.laps = False, 0
        if kind == "turn":
            w = segs[0]["command"][2]
            self.target = w * sum(s["duration_s"] for s in segs)      # signed total angle (may exceed 180 deg)
            self.turned, self.prev_h = 0.0, h
            self.v = round(TURN_STEP_FRACTION * min(0.2, max_cmd["forward_mps"]) * 1.2, 3) if max_cmd["forward_mps"] < 0.6 else 0.25
            return
        vs = [s["command"][0] for s in segs if abs(s["command"][0]) > 1e-9]
        self.v = abs(vs[0]) if vs else 0.0
        self.back = bool(vs) and vs[0] < 0
        pts = path(segs, x, y, h, dt=0.02, max_points=10 ** 7)
        dense = [pts[0]]
        for q in pts[1:]:
            if math.dist(q, dense[-1]) > 1e-4:          # turn-in-place segments add no distance: they become a corner
                dense.append(q)
        self.pts = dense
        self.s = [0.0]
        for a, b in zip(dense, dense[1:]):
            self.s.append(self.s[-1] + math.dist(a, b))
        self.total = self.s[-1]
        self.i = 0
        self.closed = self.loops and math.dist(dense[0], dense[-1]) < 0.02

    def _at(self, s: float) -> list[float]:
        """Point at arc length s (wrapped on closed loops, held at the end otherwise)."""
        if self.closed:
            s %= self.total
        s = min(max(s, 0.0), self.total)
        lo, hi = 0, len(self.s) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if self.s[mid] < s:
                lo = mid + 1
            else:
                hi = mid
        return self.pts[lo]

    def step(self, x: float, y: float, h: float) -> tuple[float, float, float]:
        if self.done:
            return 0.0, 0.0, 0.0
        if self.kind == "turn":
            self.turned += math.atan2(math.sin(h - self.prev_h), math.cos(h - self.prev_h))
            self.prev_h = h
            err = self.target - self.turned
            if abs(err) < ARRIVE_RAD:
                self.done = True
                return 0.0, 0.0, 0.0
            return self.v, 0.0, round(max(-self.wmax, min(self.wmax, HEADING_GAIN * err)), 3)
        # progress: nearest point in a window ahead of the last one (never jumps across the loop or back)
        n, best, bi = len(self.pts), float("inf"), self.i
        j, s0 = self.i, self.s[self.i]
        while True:
            d = math.dist((x, y), self.pts[j])
            if d < best:
                best, bi = d, j
            j += 1
            if j >= n:
                if not self.closed:
                    break
                j = 0
            if (self.s[j] - s0) % (self.total if self.closed else float("inf")) > 4 * self.L or j == self.i:
                break
        if self.closed and bi < self.i and self.s[self.i] - self.s[bi] > self.total / 2:
            self.laps += 1
        self.i = bi
        s_here = self.s[bi]
        if not self.closed and self.total - s_here < 1.5 * ARRIVE_M and math.dist((x, y), self.pts[-1]) < 2.5 * ARRIVE_M:
            self.done = True
            return 0.0, 0.0, 0.0
        tx, ty = self._at(s_here + self.L)
        face = h + (math.pi if self.back else 0.0)
        err = math.atan2(ty - y, tx - x) - face
        err = math.atan2(math.sin(err), math.cos(err))
        wz = max(-self.wmax, min(self.wmax, HEADING_GAIN * err))
        vx = TURN_STEP_FRACTION * self.v if abs(err) > TURN_IN_PLACE_RAD else self.v * max(TURN_STEP_FRACTION, math.cos(err))
        if not self.closed and self.total - s_here < self.L:          # slow down into the end point
            vx *= max(0.7, (self.total - s_here) / self.L)    # (the policy hardly moves below ~0.1 m/s commanded)
        return round(-vx if self.back else vx, 3), 0.0, round(wz, 3)

    def offset(self, x: float, y: float) -> float:
        """Distance from the robot to the path near its current progress (metres)."""
        if self.kind == "turn":
            return 0.0
        lo, hi = max(0, self.i - 50), min(len(self.pts), self.i + 50)
        return min(math.dist((x, y), q) for q in self.pts[lo:hi])
