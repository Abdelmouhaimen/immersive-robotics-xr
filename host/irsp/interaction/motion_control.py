"""Motion plans on the live bench (2026-12-05): "walk in a circle of 1 m diameter", spoken or typed.

A sentence becomes a proposal with every number shown (irsp.motion); after ACCEPT the plan runs from the robot's pose
at that moment. Every command it sets is journalled as an ordinary `command` entry at a control-step boundary, so the
session replays bit for bit without the plan code. The thumbstick, the desktop speed controls, a reset or STOP end the
plan. The ideal path is sent to the headset for drawing; the path actually walked is measured from the simulation
(fitted circle diameter, distance walked or angle turned) and shown next to it, because the policy tracks velocity
commands imperfectly.
"""
from __future__ import annotations

import math

from .. import motion as M
from ..sim.runtime import uuid7

SAMPLE_EVERY = 5                 # control steps between path samples of the walked path
SETTLE_S = 1.0                   # samples taken before this are ignored by the circle fit (the robot is still turning in)


class MotionControl:
    def __init__(self, session, bounds: dict, default_speed: float, control_dt: float):
        self.s, self.max_cmd, self.default_speed, self.dt = session, bounds["max_command"], default_speed, control_dt
        self.proposals: dict[str, dict] = {}
        self.queue: list[dict] = []
        self.active: dict | None = None
        self.last: dict | None = None        # the most recent plan (also after it ended), for "test this"

    # ---- proposals ---------------------------------------------------------------------------
    def propose(self, text: str) -> dict:
        r = M.propose(text, self.max_cmd, self.default_speed)
        p = {"proposal_id": uuid7(), "text": text[:200], "status": r["status"], "problems": r["problems"],
             "summary": r["summary"] + (f" · {'; '.join(r['notes'])}" if r["notes"] and r["status"] == "valid" else ""),
             "plan": r["plan"], "segments": r["segments"], "loops": r["loops"]}
        self.proposals = dict(list(self.proposals.items())[-4:])
        self.proposals[p["proposal_id"]] = p
        return {"type": "motion_proposal", **{k: v for k, v in p.items() if k != "segments"}}

    def accept(self, proposal_id: str) -> dict:
        p = self.proposals.pop(str(proposal_id), None)
        if p is None:
            return {"type": "refused", "message": "unknown or expired proposal"}
        if p["status"] != "valid":
            return {"type": "refused", "message": "this proposal was rejected: " + "; ".join(p["problems"])}
        self.queue = [p]
        return {"type": "motion_queued", "proposal_id": p["proposal_id"]}

    def cancel(self, reason: str, stand: bool = False) -> None:
        """End the running plan (thumbstick, reset, STOP). stand=True also sets a zero command (journalled)."""
        self.queue = []
        if self.active is None:
            return
        a, self.active = self.active, None
        self.s._event({"event": "motion_ended", "reason": reason, "summary": a["summary"]})
        if stand:
            self._set((0.0, 0.0, 0.0), a["plan_id"])

    # ---- the control step ------------------------------------------------------------------------
    def _set(self, cmd, plan_id: str) -> None:
        cmd = tuple(float(x) for x in cmd)
        if cmd != tuple(self.s.command):
            self.s.command = cmd
            self.s.journal.append({"step": self.s.step_n, "type": "command", "command": list(cmd), "source": "motion", "plan_id": plan_id})

    def _pose(self) -> tuple[float, float, float]:
        r = self.s.robots[0]
        p = r.sim.data.xpos[r.duck.trunk]
        return float(p[0]), float(p[1]), float(r.duck.heading())

    def before_step(self, step: int) -> None:
        if self.queue:
            p = self.queue.pop()
            if self.active is not None:
                self.cancel("replaced")
            x, y, h = self._pose()
            segs = p["segments"]
            steps = [max(1, int(round(sg["duration_s"] / self.dt))) if sg["duration_s"] > 0 else 0 for sg in segs]
            self.active = {"plan_id": p["proposal_id"], "plan": p["plan"], "summary": p["summary"].split(" · ")[0], "segments": segs,
                           "steps": steps, "loops": p["loops"], "start_step": step, "start_pose": [round(x, 4), round(y, 4), round(h, 5)],
                           "path": M.path(segs, x, y, h), "walked": [], "turned": 0.0, "prev_h": h, "dist": 0.0, "prev_xy": (x, y)}
            if M.followable(p["plan"], segs):          # closed loop: steer onto the path every step
                self.active["follower"] = M.Follower(p["plan"]["kind"], segs, p["loops"], x, y, h, self.max_cmd, M.lookahead_for(self.default_speed))
                self.active["offsets"] = []
            self.last = {k: self.active[k] for k in ("plan_id", "plan", "summary", "segments", "loops")}
            self.s.journal.append({"step": step, "type": "motion_started", "plan_id": p["proposal_id"], "text": p["text"],
                                   "plan": p["plan"], "segments": segs, "loops": p["loops"], "start_pose": self.active["start_pose"],
                                   "follower": M.FOLLOWER_ID if "follower" in self.active else "open_loop_commands",
                                   "lookahead_m": M.lookahead_for(self.default_speed) if "follower" in self.active else None})
            self.s._event({"event": "motion_started", "summary": self.active["summary"]})
        a = self.active
        if a is None:
            return
        k = step - a["start_step"]
        F = a.get("follower")
        if F is not None:
            x, y, h = self._pose()
            cmd = F.step(x, y, h)
            if F.done:
                self._set((0.0, 0.0, 0.0), a["plan_id"])
                self.s._event({"event": "motion_done", "summary": a["summary"]})
                self.active = None
                return
            self._set(cmd, a["plan_id"])
            if k % SAMPLE_EVERY == 0:
                a["turned"] += math.atan2(math.sin(h - a["prev_h"]), math.cos(h - a["prev_h"]))
                a["prev_h"] = h
                a["dist"] += math.hypot(x - a["prev_xy"][0], y - a["prev_xy"][1])
                a["prev_xy"] = (x, y)
                a["walked"].append((round(x, 4), round(y, 4), k * self.dt, a["turned"]))
                a["walked"] = a["walked"][-3000:]
                a["offsets"].append(F.offset(x, y))
                a["offsets"] = a["offsets"][-200:]
            return
        cycle = sum(a["steps"])
        if a["plan"]["kind"] == "stop" or cycle == 0:
            self._set((0.0, 0.0, 0.0), a["plan_id"])
            self.active = None
            return
        if not a["loops"] and k >= cycle:
            self._set((0.0, 0.0, 0.0), a["plan_id"])
            self.s._event({"event": "motion_done", "summary": a["summary"]})
            self.active = None
            return
        j, kk = 0, k % cycle
        while kk >= a["steps"][j]:
            kk -= a["steps"][j]
            j += 1
        self._set(a["segments"][j]["command"], a["plan_id"])
        if k % SAMPLE_EVERY == 0:
            x, y, h = self._pose()
            a["turned"] += math.atan2(math.sin(h - a["prev_h"]), math.cos(h - a["prev_h"]))
            a["walked"].append((round(x, 4), round(y, 4), k * self.dt, a["turned"]))
            a["walked"] = a["walked"][-3000:]
            a["prev_h"] = h
            a["dist"] += math.hypot(x - a["prev_xy"][0], y - a["prev_xy"][1])
            a["prev_xy"] = (x, y)

    # ---- what the headset and the desktop show ------------------------------------------------------
    def measured(self) -> dict | None:
        """What the robot actually did, from the simulation. Laps are counted by the angle actually turned (the walking
        policy is slower than the command: the Microduck covers about a third of a commanded 0.2 m/s)."""
        a = self.active
        if a is None:
            return None
        kind, t = a["plan"]["kind"], (self.s.step_n - a["start_step"]) * self.dt
        cmd_v = max(abs(sg["command"][0]) + abs(sg["command"][1]) for sg in a["segments"])
        speed = a["dist"] / t if t > 1.0 else None
        sp = f"walking {speed:.2f} m/s (commanded {cmd_v:.2f})" if speed is not None and cmd_v > 0 else ""
        out = {"speed_mps": round(speed, 3) if speed is not None else None}
        if a.get("offsets"):
            off = a["offsets"]
            out["off_path_m"] = round(off[-1], 3)
            sp = (sp + " · " if sp else "") + f"{off[-1] * 100:.0f} cm from the path (max {max(off) * 100:.0f} cm lately)"
        if kind in ("circle", "figure_eight", "square"):
            turned = abs(a["turned"])
            lap = a["follower"].laps + 1 if a.get("follower") is not None else int(turned // (2 * math.pi)) + 1
            text = f"lap {lap}" + (f" · {sp}" if sp else "")
            if kind == "circle":
                now = a["turned"]
                pts = [(x, y) for x, y, ts, tr in a["walked"] if ts >= SETTLE_S and abs(now - tr) <= 2 * math.pi]
                c = M.fit_circle(pts) if turned >= 1.5 * math.pi else None
                if c:
                    out["diameter_m"] = round(2 * c[2], 3)
                    text += f" · walked circle ≈ {2 * c[2]:.2f} m across (measured)"
                elif turned < 1.5 * math.pi:
                    text += f" · {math.degrees(turned):.0f}° of the first lap"
            return {**out, "text": text, "laps": lap}
        if kind in ("straight", "sideways"):
            return {**out, "text": f"walked {a['dist']:.2f} m" + (f" · {sp}" if sp else "") + " (measured)", "distance_m": round(a["dist"], 3)}
        if kind == "turn":
            return {**out, "text": f"turned {abs(math.degrees(a['turned'])):.0f}° (measured)", "turned_deg": round(math.degrees(a["turned"]), 1)}
        return {**out, "text": sp}

    def snapshot(self, with_path: bool) -> dict | None:
        a = self.active
        if a is None:
            return {"active": False, "last_summary": self.last["summary"] if self.last else None}
        out = {"active": True, "plan_id": a["plan_id"], "kind": a["plan"]["kind"], "summary": a["summary"],
               "elapsed_s": round((self.s.step_n - a["start_step"]) * self.dt, 1), "measured": self.measured(),
               "label": ("path follower " + M.FOLLOWER_ID + ": steers the walking command onto the path; the policy decides the steps")
               if a.get("follower") else "commanded path (ideal, open-loop commands); the robot's walking policy decides the actual steps"}
        if with_path:
            out["path_m"] = a["path"]
            out["walked_m"] = [[x, y] for x, y, _, _ in a["walked"][-600:]]
        return out
