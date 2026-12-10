"""Live-bench object control (M-09): proposals -> accepted operations -> journalled spawns; pinch/grip -> grab and
release at control-step boundaries; object-to-robot impact records. Objects live in robot A's simulation.

Everything that changes physics is decided once per control step and journalled with explicit numbers (slot, pose,
grasp offset, launch velocity), so replay applies the same operations without re-deciding anything (REQ-OBJ-010).
"""
from __future__ import annotations

import math
import time

import mujoco
import numpy as np

from ..authors import objects as author
from ..sim.runtime import uuid7
from .objects import OBJECT_LIMITS, SLOTS, ObjectBank, check_object, limits_ref, palm_pose

GRIP_BUTTON = 1                  # xr-standard: squeeze
THROW_WINDOW_STEPS = 10          # rate limiting in the last 0.2 s before release => "throw limited"


def _r(v, n=5):
    return [round(float(x), n) for x in v]


def apply_entry(bank: ObjectBank, e: dict) -> None:
    """Apply one journalled object entry (shared by the live session and replay)."""
    t = e["type"]
    if t == "object_spawn":
        bank.spawn(e["slot"], e["object"], e["position_m"], e["orientation_wxyz"])
        if e.get("grab"):
            bank.grab(e["slot"], e["grab"]["proxy"], e["grab"]["offset_m"])
    elif t == "object_despawn":
        bank.despawn(e["slot"])
    elif t == "grab":
        bank.grab(e["slot"], e["proxy"], e["offset_m"])
    elif t == "release":
        bank.release(e["slot"], e["velocity_mps"])


class ObjectControl:
    def __init__(self, session):
        self.s = session
        self.bank: ObjectBank | None = session.robots[0].objects
        self.proposals: dict[str, dict] = {}
        self.queue: list[dict] = []                       # accepted operations waiting for the next step boundary
        self.pending_hand: dict | None = None             # in-hand spawn waiting for a tracked palm
        self.hand: dict[str, tuple[dict, float]] = {}     # side -> (HandInput, host receive time)
        self.grip: dict[str, tuple[bool, float, str]] = {}   # side -> (wanted, time, mode)
        self.prev_want: dict[str, bool] = {"left": False, "right": False}
        self.auto: dict[int, bool] = {}                   # slot -> auto-held after an in-hand spawn, waiting for a pinch cycle
        self.refused_at: dict[int, int] = {}
        self.impacts: list[dict] = []
        self.open_impacts: dict[int, dict] = {}
        self.message: str | None = None
        self.limiting_steps: dict[int, int] = {}
        self.twins: dict[int, dict] = {}

    # ---- inputs -------------------------------------------------------------------------------------------
    def on_sample(self, s: dict, now: float) -> None:
        for side in ("left", "right"):
            si = s.get(side) or {}
            if si.get("mode") == "hand" and si.get("hand"):
                h = si["hand"]
                self.hand[side] = (h, now)
                self.grip[side] = (bool(h.get("pinch")) and h.get("tracking") == "tracked", now, "hand")
            elif si.get("mode") == "controller" and si.get("controller"):
                b = si["controller"].get("buttons") or []
                self.grip[side] = (len(b) > GRIP_BUTTON and b[GRIP_BUTTON] > 0.5, now, "controller")
            else:
                self.grip.pop(side, None)
                self.hand.pop(side, None)

    def on_message(self, msg: dict) -> dict | None:
        if self.bank is None:
            return {"type": "refused", "message": "objects need contact mapping 1.2.0 or later in this session"}
        t = msg.get("type")
        if t == "object_propose":
            text = str(msg.get("text", ""))[:300]
            return self.propose(author.propose(text, self.listing(), self.robot_pose()), text)
        if t == "object_propose_spec":                     # a numeric edit from the review card
            obj = msg.get("object")
            if not isinstance(obj, dict):
                return {"type": "refused", "message": "object must be an ObjectSpec"}
            return self.propose({"op": "spawn", "object": obj, "summary": f"{obj.get('id')}: edited"}, "edited on the review card")
        if t == "object_accept":
            p = self.proposals.get(str(msg.get("proposal_id")))
            if p is None:
                return {"type": "refused", "message": "unknown or expired proposal"}
            if p.get("association") and msg.get("via") != "two_hand_confirm":       # REQ-MRO-008
                return {"type": "refused", "message": "a real object is associated only with the two-hand confirm: pinch both hands for 0.6 s in the headset"}
            self.proposals.pop(str(msg.get("proposal_id")))
            if p["problems"]:
                return {"type": "refused", "message": "this proposal was rejected: " + "; ".join(p["problems"])}
            self.queue.append(p)
            return {"type": "object_queued", "proposal_id": p["proposal_id"]}
        if t == "object_reject":
            self.proposals.pop(str(msg.get("proposal_id")), None)
            return None
        if t == "object_quick":                            # bench pads: a deliberate poke is the confirmation
            what = msg.get("what")
            if what == "ball":
                prop = author.propose("a ball in front of the robot", self.listing(), self.robot_pose())
                prop["alternatives"] = [author.propose(f"a ball to the {w} of the robot" if w != "behind" else "a ball behind the robot",
                                                       self.listing(), self.robot_pose())["object"]["placement"]["pose"]
                                        for w in ("left", "right", "behind")]
            elif what == "stick":
                prop = author.propose("a stick in front of the robot", self.listing(), self.robot_pose())
                if prop.get("op") == "spawn":
                    prop["alternatives"] = [author.propose(f"a stick to the {w} of the robot" if w != "behind" else "a stick behind the robot",
                                                           self.listing(), self.robot_pose())["object"]["placement"]["pose"]
                                            for w in ("left", "right", "behind")]
            elif what == "clear":
                prop = {"op": "clear", "summary": "remove every object"}
            else:
                return {"type": "refused", "message": "unknown quick object"}
            p = self.propose(prop, f"pad {what}")
            if p["problems"]:
                return {"type": "refused", "message": "; ".join(p["problems"])}
            self.queue.append(self.proposals.pop(p["proposal_id"]))
            return None
        return None

    def propose(self, op: dict, text: str) -> dict:
        problems: list[str] = []
        if op["op"] == "none":
            problems = [op["message"]]
        elif op["op"] in ("spawn", "edit"):
            problems = check_object(op["object"])
            if op["op"] == "spawn" and not problems:
                if any(o["object_id"] == op["object"]["id"] for o in self.listing()):
                    problems.append(f"an object named {op['object']['id']} already exists")
                elif len(self.bank.active()) + sum(1 for q in self.queue if q["op"] == "spawn") >= OBJECT_LIMITS["max_objects"]:
                    problems.append(f"at most {OBJECT_LIMITS['max_objects']} objects")
                elif self.bank.free_slot(op["object"]["shape"]) is None:
                    problems.append(f"no free {op['object']['shape']} slot (this bench holds "
                                    f"{', '.join(f'{n} {k}' for k, n in SLOTS.items())})")
        p = {"proposal_id": uuid7(), "text": text, **op, "problems": problems, "limits": limits_ref(),
             "status": "rejected" if problems else "valid"}
        self.proposals = {k: v for k, v in list(self.proposals.items())[-4:]}
        self.proposals[p["proposal_id"]] = p
        return {"type": "object_proposal", **p}

    # ---- once per control step, before physics -------------------------------------------------------------
    def before_step(self, step: int, now: float) -> None:
        if self.bank is None:
            return
        for p in self.queue:
            self._apply_op(p, step, now)
        self.queue = []
        if self.pending_hand:
            self._try_in_hand(step, now)
        self._grasp_latch(step, now)

    def _journal(self, entry: dict) -> None:
        self.s.journal.append(entry)
        apply_entry(self.bank, entry)

    def _apply_op(self, p: dict, step: int, now: float) -> None:
        if p["op"] == "clear":
            for n in list(self.bank.active()):
                self._despawn(n, step, "cleared")
            return
        if p["op"] == "remove":
            n = self.bank.slot_of(p["object_id"])
            if n is not None:
                self._despawn(n, step, "removed")
            return
        obj = p["object"]
        if p["op"] == "edit":                              # a new validated spec, respawned at the same pose at rest
            n = self.bank.slot_of(p["object_id"])
            if n is None:
                self.message = f"{p['object_id']} is gone"
                return
            pos, quat = self.bank.position(n).tolist(), self.bank.d.qpos[self.bank.slots[n]["qadr"] + 3:self.bank.slots[n]["qadr"] + 7].tolist()
            self._despawn(n, step, "edited")
            # a resting object touches the floor: respawn it at the same place lifted just clear of contact (first free)
            cands = [{"position_m": _r([pos[0], pos[1], pos[2] + h]), "orientation_wxyz": _r(quat)} for h in (0.003, 0.01, 0.03)]
            obj = dict(obj, placement={"kind": "world", "pose": cands[0]})
            p = dict(p, alternatives=cands[1:])
        if obj["placement"]["kind"] == "in_hand":
            self.pending_hand = {"object": obj, "since": now, "association": p.get("association")}
            self._try_in_hand(step, now)
            return
        n = self.bank.free_slot(obj["shape"])
        if n is None:
            self.message = f"no free {obj['shape']} slot"
            return
        for pose in [obj["placement"]["pose"], *p.get("alternatives", [])]:     # pads: first spot that is free
            if self.bank.overlaps(n, obj, _r(pose["position_m"]), _r(pose["orientation_wxyz"])) is None or pose is (p.get("alternatives") or [None])[-1]:
                obj = dict(obj, placement={"kind": "world", "pose": pose})
                self._spawn(n, obj, pose["position_m"], pose["orientation_wxyz"], step, None)
                return
            if not p.get("alternatives"):
                break
        pose = obj["placement"]["pose"]
        self._spawn(n, obj, pose["position_m"], pose["orientation_wxyz"], step, None)

    def _spawn(self, n: int, obj: dict, pos, quat, step: int, grab: dict | None, association: dict | None = None) -> bool:
        hit = self.bank.overlaps(n, obj, _r(pos), _r(quat))
        if hit:
            self.message = f"{obj['id']} would overlap {hit}: not placed"
            self.s._event({"event": "object_refused", "object_id": obj["id"], "reason": f"overlaps {hit}"})
            return False
        self._journal({"step": step, "type": "object_spawn", "slot": n, "object": obj, "position_m": _r(pos), "orientation_wxyz": _r(quat),
                       "limits": limits_ref(), **({"grab": grab} if grab else {}), **({"association": association} if association else {})})
        if association:
            self.twins[n] = association
        self.s._event({"event": "object_spawned", "object_id": obj["id"], "shape": obj["shape"]})
        self.message = f"{obj['id']} placed"
        return True

    def _despawn(self, n: int, step: int, why: str) -> None:
        oid = self.bank.slots[n]["id"]
        self._journal({"step": step, "type": "object_despawn", "slot": n, "object_id": oid, "reason": why})
        self.auto.pop(n, None)
        self.twins.pop(n, None)
        self._close_impact(n)

    def _try_in_hand(self, step: int, now: float) -> None:
        ph = self.pending_hand
        side = ph["object"]["placement"]["side"]
        stale = self.s.latch.stale if self.s.latch else 0.25
        h = self.hand.get(side)
        k = self.s.proxy_index.get(f"{side}-hand-tip")
        bank = self.s.robots[0].bank
        pose = palm_pose(h[0]) if h and h[0].get("tracking") == "tracked" and now - h[1] <= stale else None
        if pose is None or k is None or not bank.engaged[k]:
            if now - ph["since"] > OBJECT_LIMITS["in_hand_timeout_s"]:
                self.message = f"{side.capitalize()} hand not tracked: the {ph['object']['id']} request expired"
                self.pending_hand = None
            else:
                self.message = f"{side.capitalize()} hand not tracked — hold it in view and try again"
            return
        n = self.bank.free_slot(ph["object"]["shape"])
        if n is None:
            self.pending_hand, self.message = None, f"no free {ph['object']['shape']} slot"
            return
        offset = (np.asarray(pose[0]) - bank.position(k)).tolist()
        if self._spawn(n, ph["object"], pose[0], pose[1], step, {"proxy": int(k), "offset_m": _r(offset)}, ph.get("association")):
            self.auto[n] = "twin" if ph.get("association") else True
        self.pending_hand = None

    def _grasp_latch(self, step: int, now: float) -> None:
        P, B = self.s.robots[0].bank, self.bank
        stale = self.s.latch.stale if self.s.latch else 0.25
        for side in ("left", "right"):
            g = self.grip.get(side)
            mode = g[2] if g else None
            k = self.s.proxy_index.get(f"{side}-{'hand' if mode == 'hand' else 'controller'}-tip") if mode else None
            want = bool(g and g[0] and now - g[1] <= stale and k is not None and P.engaged[k])
            edge_on = want and not self.prev_want[side]
            edge_off = self.prev_want[side] and not want
            self.prev_want[side] = want
            if k is not None and self.s.latch.limiting[k]:
                self.limiting_steps[k] = step
            held = B.held_by(k) if k is not None else None
            if held is None and edge_on:
                n, gap = B.nearest(P.position(k), float(P.radius[k]))
                if n is None or gap > OBJECT_LIMITS["grab_distance_m"]:
                    self.message = "nothing in reach" + (f" (nearest {gap * 100:.1f} cm away; reach {OBJECT_LIMITS['grab_distance_m'] * 100:.0f} cm)" if n is not None else "")
                    continue
                offset = (B.position(n) - P.position(k)).tolist()
                self._journal({"step": step, "type": "grab", "slot": n, "object_id": B.slots[n]["id"], "proxy": int(k),
                               "proxy_id": P.ids[k], "offset_m": _r(offset)})
                self.s._event({"event": "grab", "object_id": B.slots[n]["id"], "proxy_id": P.ids[k]})
            elif held is not None and self.auto.get(held) == "twin":
                continue                                   # a real object's twin stays in that hand until removed
            elif held is not None and edge_on and self.auto.get(held):
                self.auto[held] = False                    # in-hand object: the pinch cycle starts; opening releases
            elif held is not None and not want and not self.auto.get(held):
                self._release(held, k, step, edge_off)
        for n, h in list(B.held.items()):                  # proxy gone (tracking lost, stale, teleport, estop): drop
            if not P.engaged[h["proxy"]]:
                oid = B.slots[n]["id"]
                if self.auto.get(n) == "twin":             # the real object is not tracked: no invented drop, the twin goes
                    self._despawn(n, step, "hand tracking lost: real-object twin removed")
                    self.message = f"{oid}: hand lost, twin removed (the real object is not tracked)"
                    continue
                self._journal({"step": step, "type": "release", "slot": n, "object_id": oid, "proxy_id": P.ids[h["proxy"]],
                               "velocity_mps": None, "reason": "proxy_disengaged"})
                self.s._event({"event": "release", "object_id": oid, "reason": "proxy disengaged (dropped)"})
                self.auto.pop(n, None)

    def _release(self, n: int, k: int, step: int, first_try: bool) -> None:
        P, B = self.s.robots[0].bank, self.bank
        v = P.d.qvel[P.dadr[k]:P.dadr[k] + 3].copy()
        speed = float(np.linalg.norm(v))
        m = float(B.m.body_mass[B.slots[n]["body"]])
        ke = 0.5 * m * speed * speed
        oid = B.slots[n]["id"]
        L = OBJECT_LIMITS
        if speed > L["max_launch_speed_mps"] or ke > L["max_kinetic_energy_j"]:
            if first_try or step - self.refused_at.get(n, -999) > 25:
                lim = (f"launch speed {speed:.2f} m/s > {L['max_launch_speed_mps']} m/s" if speed > L["max_launch_speed_mps"]
                       else f"kinetic energy {ke:.2f} J > {L['max_kinetic_energy_j']} J")
                self.s._event({"event": "release_refused", "object_id": oid, "reason": lim})
                self.message = f"Release refused: {lim}. Slow down to let go."
                self.refused_at[n] = step
            return
        limited = step - self.limiting_steps.get(k, -999) <= THROW_WINDOW_STEPS
        thrown = speed >= L["release_rest_speed_mps"]
        self._journal({"step": step, "type": "release", "slot": n, "object_id": oid, "proxy_id": P.ids[k],
                       "velocity_mps": _r(v), "speed_mps": round(speed, 4), "kinetic_energy_j": round(ke, 5),
                       "thrown": thrown, "throw_limited": bool(limited and thrown)})
        self.s._event({"event": "release", "object_id": oid, "speed_mps": round(speed, 3), "throw_limited": bool(limited and thrown)})
        self.message = (f"{oid} thrown at {speed:.2f} m/s" + (" (throw limited by the proxy speed limit)" if limited and thrown else "")
                        if thrown else f"{oid} dropped")
        self.auto.pop(n, None)

    # ---- after physics: object -> robot impacts -------------------------------------------------------------
    def after_step(self, step: int, dt: float) -> None:
        if self.bank is None:
            return
        B, r = self.bank, self.s.robots[0]
        for n in B.active():
            f = B.contact_force[n]
            fn = float(np.linalg.norm(f))
            imp = self.open_impacts.get(n)
            if fn > 0.05:
                if imp is None:
                    held = B.held.get(n)
                    imp = {"impact_id": uuid7(), "object_id": B.slots[n]["id"], "start_step": step, "peak_force_est_n": 0.0,
                           "impulse_est_n_s": 0.0, "bodies": {}, "gap": 0, "knockdowns_before": r.knockdowns,
                           "held_by": self.s.robots[0].bank.ids[held["proxy"]] if held else None,
                           "label": "ESTIMATED", "method": "solver_contact_force", "outcome": "pending"}
                    self.open_impacts[n] = imp
                    self.s._event({"event": "contact_begin", "source": "object", "object_id": imp["object_id"]})
                imp["peak_force_est_n"] = max(imp["peak_force_est_n"], round(fn, 3))
                imp["impulse_est_n_s"] = round(imp["impulse_est_n_s"] + fn * dt, 4)
                bname = mujoco.mj_id2name(B.m, mujoco.mjtObj.mjOBJ_BODY, int(B.contact_body[n])) or "?"
                imp["bodies"][bname] = imp["bodies"].get(bname, 0) + 1
                imp["gap"] = 0
            elif imp is not None:
                imp["gap"] += 1
                if imp["gap"] >= 5:
                    self._close_impact(n, step)
        for imp in self.impacts:
            if imp["outcome"] == "pending" and step >= imp["end_step"] + 100:
                imp["outcome"] = "knocked_down" if r.knockdowns > imp["knockdowns_before"] else "stayed_up"

    def _close_impact(self, n: int, step: int | None = None) -> None:
        imp = self.open_impacts.pop(n, None)
        if imp is None:
            return
        imp.pop("gap", None)
        imp["end_step"] = step if step is not None else self.s.step_n
        self.impacts.append(imp)
        self.s.journal.append({"step": self.s.step_n, "type": "object_impact_recorded", **{k: imp[k] for k in
                               ("impact_id", "object_id", "peak_force_est_n", "impulse_est_n_s", "label", "method")}})
        self.s._event({"event": "contact_end", "source": "object", "object_id": imp["object_id"], "peak_force_est_n": imp["peak_force_est_n"]})

    # ---- views ------------------------------------------------------------------------------------------------
    def listing(self) -> list[dict]:
        if self.bank is None:
            return []
        return [{"object_id": s["id"], "shape": s["shape"], "spec": s["spec"]} for s in self.bank.slots if s["id"] is not None]

    def robot_pose(self) -> dict:
        r = self.s.robots[0]
        d = r.sim.data
        R = d.xmat[r.duck.trunk].reshape(3, 3)
        return {"position_m": _r(d.xpos[r.duck.trunk], 4), "heading_rad": float(math.atan2(R[1, 0], R[0, 0]))}

    def snapshot(self) -> dict | None:
        if self.bank is None:
            return None
        return {"objects": self.bank.snapshot(), "limits": limits_ref(), "message": self.message,
                "pending_in_hand": self.pending_hand["object"]["id"] if self.pending_hand else None,
                "impacts": [{k: v for k, v in i.items() if k != "knockdowns_before"} for i in self.impacts[-6:]],
                "twins": [{"object_id": self.bank.slots[n]["id"],
                           "notice": f"Approximation: assumed to be in your {a['side']} hand, not tracked itself; position uncertainty {a['uncertainty']}"}
                          for n, a in self.twins.items() if self.bank.slots[n]["id"]]}

    def reset(self) -> None:
        self.auto.clear()
        self.twins.clear()
        self.open_impacts.clear()
        self.pending_hand = None
        self.prev_want = {"left": False, "right": False}
