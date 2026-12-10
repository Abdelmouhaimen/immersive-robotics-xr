"""Spatial controls and declarative bindings, simulation only (M-19; specs/connectors REQ-CNX-001..008, 010).

A binding document (generated-connector.schema.json) maps an input (a spatial slider, knob, button or pad, or a
voice phrase) to an action that an installed, human-reviewed DRIVER declares. Authors only choose among declared
actions; nothing is code. A document goes proposed -> dry_run_passed -> armed (a person) -> disarmed (the person,
the global stop, or the watchdog). Only armed bindings act, and every action they take goes through the live bench's
existing validated paths (command, environment, quick push, objects) at a control-step boundary, so it is journalled
and replays. Every state change and action is appended to runs/connectors/audit.jsonl.

M-20 (external devices): the device path is built and exercised against ONE simulated device, `virtual-instrument`
(MOCK: it lives in this process and its notes are played by the user's own browser). It has the full device
discipline - low-risk classification, a permission prompt a person confirms, receipts and before/after observation
("sent" and "confirmed" are different states; a failed check disarms), a confirmed safe state on stop. No driver for a
real device is installed: one needs the owner's approval (DEC-025). physical_robot targets are always refused
(REQ-CNX-011).
"""
from __future__ import annotations

import hashlib
import json
import re
import time

from ..contracts import problems
from ..paths import RUNS
from ..sim.runtime import uuid7

AUDIT = RUNS / "connectors" / "audit.jsonl"
AUDIT_SCHEMA = "connector-audit@1.1.0"
PERMISSION_TTL_S = 30 * 60

# Human-reviewed drivers (reviewed 2026-12-01 with M-19). An action is continuous (value in [lo, hi]) or a trigger.
DRIVERS = {
    "sim-robot": {"version": "1.0.0", "kind": "sim_robot", "max_rate_hz": 20.0, "actions": {
        "set_walk_speed": {"kind": "continuous", "range": [-0.4, 0.4], "unit": "m/s", "label": "walk speed"},
        "set_turn_rate": {"kind": "continuous", "range": [-1.0, 1.0], "unit": "rad/s", "label": "turn rate"},
        "set_gravity": {"kind": "continuous", "range": [1.0, 15.0], "unit": "m/s²", "label": "gravity"},
        "set_floor_friction": {"kind": "continuous", "range": [0.05, 1.5], "unit": "", "label": "floor friction"},
        "push_left": {"kind": "trigger", "label": "push from the left (3 N, 0.2 s)"},
        "push_right": {"kind": "trigger", "label": "push from the right (3 N, 0.2 s)"},
        "push_front": {"kind": "trigger", "label": "push from the front (3 N, 0.2 s)"},
        "push_behind": {"kind": "trigger", "label": "push from behind (3 N, 0.2 s)"},
        "reset_robot": {"kind": "trigger", "label": "reset the robot"},
    }},
    "sim-object": {"version": "1.0.0", "kind": "sim_object", "max_rate_hz": 2.0, "actions": {
        "set_mass": {"kind": "continuous", "range": [0.005, 0.3], "unit": "kg", "label": "mass"},
        "set_friction": {"kind": "continuous", "range": [0.05, 1.5], "unit": "", "label": "friction"},
        "remove_object": {"kind": "trigger", "label": "remove it"},
    }},
    # M-20: the first external-device driver, against a simulated device (MOCK). REQ-CNX-011 classification below.
    "virtual-instrument": {"version": "1.0.0", "kind": "external_device", "max_rate_hz": 8.0, "mock": True,
        "risk": {"class": "low", "worst_case": "one note at no more than 0.8 of full volume, played by this browser",
                 "reversible": True, "observable": True, "reviewer": "Claude Code draft 2026-12-01; owner review pending"},
        "receipt": {"timeout_s": 0.5}, "safe_action": "all_notes_off", "actions": {
        "play_c4": {"kind": "trigger", "label": "play C4", "note": 60},
        "play_e4": {"kind": "trigger", "label": "play E4", "note": 64},
        "play_g4": {"kind": "trigger", "label": "play G4", "note": 67},
        "play_c5": {"kind": "trigger", "label": "play C5", "note": 72},
        "set_volume": {"kind": "continuous", "range": [0.0, 0.8], "unit": "", "label": "volume"},
        "all_notes_off": {"kind": "trigger", "label": "all notes off"},
    }},
}
NOT_INSTALLED = {"midi-out": "a real MIDI output on this PC", "serial-device": "a serial device", "bluetooth-device": "a Bluetooth device"}


class VirtualInstrument:
    """The simulated device behind `virtual-instrument` (MOCK). It acknowledges each command with a receipt and
    exposes an observable state; the browser plays the notes it reports. Nothing leaves this process."""

    NOTE_S = 0.6

    def __init__(self):
        self.volume, self.notes_played, self.seq = 0.3, 0, 0
        self.sounding: list[dict] = []
        self.events: list[dict] = []

    def _tick(self, now: float) -> None:
        self.sounding = [n for n in self.sounding if n["until"] > now]

    def observe(self) -> dict:
        self._tick(time.monotonic())
        return {"volume": round(self.volume, 3), "notes_played": self.notes_played, "sounding": [n["note"] for n in self.sounding]}

    def apply(self, action: str, spec: dict, value: float | None) -> dict:
        now = time.monotonic()
        self._tick(now)
        self.seq += 1
        if "note" in spec:
            self.sounding.append({"note": spec["note"], "until": now + self.NOTE_S})
            self.notes_played += 1
            self.events.append({"seq": self.seq, "note": spec["note"], "volume": round(self.volume, 3), "duration_s": self.NOTE_S})
        elif action == "set_volume":
            self.volume = float(value)
        elif action == "all_notes_off":
            self.sounding = []
            self.events.append({"seq": self.seq, "all_off": True})
        self.events = self.events[-16:]
        return {"seq": self.seq, "action": action, "ack": True, "latency_s": round(time.monotonic() - now, 6)}


def _verify(action: str, spec: dict, value, before: dict, after: dict) -> str:
    """Before/after observation for the instrument: pass only if the observable state shows the effect."""
    if "note" in spec:
        return "pass" if after["notes_played"] == before["notes_played"] + 1 and spec["note"] in after["sounding"] else "fail"
    if action == "set_volume":
        return "pass" if abs(after["volume"] - float(value)) < 1e-6 else "fail"
    if action == "all_notes_off":
        return "pass" if not after["sounding"] else "fail"
    return "inconclusive"


def _ts() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def binding_digest(doc: dict) -> str:
    core = {k: doc[k] for k in ("connector_id", "target", "bindings", "limits") if k in doc}
    return "sha256:" + hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def permission_prompt(doc: dict, drv: dict) -> str:
    """Plain words from validated fields only (REQ-CNX-005): never author text."""
    tg = doc["target"]
    what = {"sim_robot": "the simulated robot", "sim_object": f"the simulated object {tg.get('device_ref', '')}".strip(),
            "external_device": "the SIMULATED instrument (a mock device: your browser plays its notes)"}.get(tg["kind"], tg["kind"])
    lines = [f"Allow this panel to control {what} through driver {tg['driver_id']}@{tg['driver_version']}?"]
    for b in doc["bindings"]:
        a = drv["actions"][b["action"]["action_id"]]
        rng = b["action"].get("mapping", {}).get("output_range")
        lines.append(f"- {b['input']['kind'].replace('_', ' ')} -> {a['label']}" + (f", {rng[0]:g} to {rng[1]:g} {a.get('unit', '')}".rstrip() if rng else ""))
    lines.append(f"At most {doc['limits']['max_rate_hz']:g} actions per second per control; controls not touched for "
                 f"{doc['limits']['watchdog_timeout_s']:g} s return to rest; this permission expires after {PERMISSION_TTL_S // 60} minutes; STOP ends it.")
    if "risk" in drv:
        lines.append(f"Device risk: {drv['risk']['class']} (worst case: {drv['risk']['worst_case']}).")
    return "\n".join(lines)


def drivers_for(robot_id: str = "microduck") -> dict:
    """The drivers as installed for one robot (M-21). Reviewed 2026-12-01: the only per-robot differences are the
    walk/turn ranges (the robot's max_command) and the push size (20 % of its max_external_force_n, 0.2 s); the
    Microduck keeps the reviewed values above."""
    drv = json.loads(json.dumps(DRIVERS))
    if robot_id == "microduck":
        for side in ("left", "right", "front", "behind"):
            drv["sim-robot"]["actions"][f"push_{side}"]["magnitude_n"] = 3.0
        return drv
    from ..robots import registry
    b = registry.get(robot_id).robot_manifest()["bounds_profile"]
    acts = drv["sim-robot"]["actions"]
    fwd, yaw = float(b["max_command"]["forward_mps"]), float(b["max_command"]["yaw_rate_radps"])
    acts["set_walk_speed"]["range"] = [-fwd, fwd]
    acts["set_turn_rate"]["range"] = [-yaw, yaw]
    push = round(0.2 * float(b["max_external_force_n"]), 1)
    for side, word in (("left", "the left"), ("right", "the right"), ("front", "the front"), ("behind", "behind")):
        acts[f"push_{side}"].update({"label": f"push from {word} ({push:g} N, 0.2 s)", "magnitude_n": push})
    return drv


INPUT_FOR = {"continuous": ("spatial_slider", "spatial_knob", "pinch"), "trigger": ("spatial_button", "spatial_pad", "pinch")}
# Declared in the schema but not built: refused at validation rather than accepted and never fired. A head pose never
# drives anything here (REQ-CNX-004).
NOT_BUILT_INPUTS = {"swipe": "swipe gestures", "palm_pose": "palm-pose gestures", "voice_phrase": "voice-phrase bindings",
                    "head_pose": "head-pose bindings (a head pose never drives the robot or a device)"}
PINCH_OPEN_M, PINCH_CLOSED_M = 0.09, 0.01      # thumb tip to index tip: 9 cm or more = 0, 1 cm or less = 1


def pinch_value(hand: dict) -> float | None:
    """Pinch closure in [0, 1] from the tracked thumb-tip (4) and index-tip (9) joints, or None if not measurable."""
    jp = hand.get("joint_positions_m") or []
    if len(jp) < 10 or jp[4] is None or jp[9] is None:
        return None
    d = sum((a - b) ** 2 for a, b in zip(jp[4], jp[9])) ** 0.5
    return min(1.0, max(0.0, (PINCH_OPEN_M - d) / (PINCH_OPEN_M - PINCH_CLOSED_M)))
WORDS = [("set_walk_speed", r"\b(walk|speed|forward)"), ("set_turn_rate", r"\b(turn|yaw|rotate)"), ("set_gravity", r"\bgravity"),
         ("set_floor_friction", r"\b(floor|friction|slipper)"), ("push_left", r"\bpush\w*\b.*\bleft"), ("push_right", r"\bpush\w*\b.*\bright"),
         ("push_front", r"\bpush\w*\b.*\bfront"), ("push_behind", r"\bpush\w*\b.*\b(behind|back)"), ("reset_robot", r"\breset"),
         ("set_mass", r"\b(mass|weight|heav)"), ("set_friction", r"\b(grip|friction)"), ("remove_object", r"\b(remove|delete)")]


def audit(entry: dict, doc: dict | None = None) -> None:
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    head = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "schema": AUDIT_SCHEMA}
    if doc is not None:
        head["binding_digest"] = binding_digest(doc)
    with AUDIT.open("a", encoding="utf-8") as f:                 # append-only (REQ-CNX-010)
        f.write(json.dumps({**head, **entry}, separators=(",", ":")) + "\n")


def propose_from_text(text: str, target_object: str | None = None, drivers: dict | None = None) -> dict:
    """Template author: picks declared actions by keyword and the input kind that suits each. Never invents actions."""
    DRV = drivers or drivers_for()
    t = text.lower()
    if re.search(r"\b(instrument|midi|note|notes|piano|keyboard|music|synth)\b", t):
        driver = "virtual-instrument"
    else:
        driver = "sim-object" if target_object or re.search(r"\b(ball|box|object|can|stick)\b", t) else "sim-robot"
    acts = DRV[driver]["actions"]
    chosen = [a for a, pat in WORDS if a in acts and re.search(pat, t)]
    if driver == "virtual-instrument":
        chosen = ["play_c4", "play_e4", "play_g4", "play_c5", "set_volume", "all_notes_off"]
    if not chosen:
        chosen = ["set_walk_speed", "set_turn_rate", "push_left", "push_right"] if driver == "sim-robot" else ["set_mass", "remove_object"]
    knob = bool(re.search(r"\bknob", t))
    pinch = bool(re.search(r"\bpinch", t)) and driver != "virtual-instrument"
    hand = re.search(r"\b(left|right) hand\b", t)
    bindings = []
    for a in chosen[:8]:
        spec = acts[a]
        if pinch:                                       # REQ-CNX-004: the same declared actions, driven by a pinch
            inp = {"kind": "pinch", "label": f"pinch: {spec['label']}", **({"side": hand.group(1)} if hand else {})}
        else:
            inp = {"kind": ("spatial_knob" if knob else "spatial_slider") if spec["kind"] == "continuous" else "spatial_button", "label": spec["label"]}
        if spec["kind"] == "continuous":
            lo, hi = spec["range"]
            bindings.append({"input": inp, "action": {"action_id": a, "mapping": {"input_range": [0.0, 1.0], "output_range": [lo, hi], "curve": "linear"}}})
        else:
            bindings.append({"input": inp, "action": {"action_id": a}})
    doc = {"schema_version": "1.0.0", "connector_id": f"panel-{uuid7()[-8:]}", "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "generated_by": {"author_kind": "template", "author_id": "irsp-panel-author", "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
           "target": {"kind": DRV[driver]["kind"], "driver_id": driver, "driver_version": DRV[driver]["version"],
                      **({"device_ref": target_object} if target_object else {})},
           "bindings": bindings, "limits": {"max_rate_hz": DRV[driver]["max_rate_hz"], "watchdog_timeout_s": 2.0},
           "state": "proposed"}
    return doc


def check(doc: dict, drivers: dict | None = None) -> list[str]:
    """Schema + driver declarations + ranges (REQ-CNX-001/002/006). Out of range = rejected, never clamped."""
    DRV = drivers or drivers_for()
    out = [f"schema {p}: {m}" for p, m in problems(doc, "generated-connector")[:4]]
    if out:
        return out
    tg = doc["target"]
    if tg["kind"] == "physical_robot":                 # REQ-CNX-011: parked behind a safety case and an owner decision
        return ["target kind physical_robot is refused: physical robot actuation needs a safety case and an owner decision"]
    if tg["kind"] == "host_application":
        return ["target kind host_application is not driven in this build"]
    if tg["driver_id"] in NOT_INSTALLED:
        return [f"driver {tg['driver_id']} ({NOT_INSTALLED[tg['driver_id']]}) is not installed: a real device needs the owner's approval (M-20, DEC-025)"]
    drv = DRV.get(tg["driver_id"])
    if drv is None or drv["version"] != tg["driver_version"] or drv["kind"] != tg["kind"]:
        return [f"no installed driver {tg['driver_id']}@{tg['driver_version']} for {tg['kind']}"]
    if tg["kind"] == "external_device" and not (drv.get("risk", {}).get("class") == "low" and drv.get("mock")):
        return [f"driver {tg['driver_id']} is not admitted: only a low-risk driver may be the first device, and real devices need the owner's approval"]
    if doc["limits"]["max_rate_hz"] > drv["max_rate_hz"]:
        out.append(f"max_rate_hz {doc['limits']['max_rate_hz']} exceeds the driver's {drv['max_rate_hz']}")
    if not 0.2 <= doc["limits"]["watchdog_timeout_s"] <= 10:
        out.append("watchdog_timeout_s must be 0.2-10 s")
    for i, b in enumerate(doc["bindings"]):
        if b["input"]["kind"] in NOT_BUILT_INPUTS:
            out.append(f"binding {i}: {NOT_BUILT_INPUTS[b['input']['kind']]} are not built in this build")
            continue
        if b["input"]["kind"] == "pinch" and tg["kind"] not in ("sim_object", "sim_robot"):
            out.append(f"binding {i}: a pinch can drive only the simulated robot or a simulated object")
            continue
        a = drv["actions"].get(b["action"]["action_id"])
        if a is None:
            out.append(f"binding {i}: action {b['action']['action_id']} is not declared by {tg['driver_id']}")
            continue
        if b["input"]["kind"] not in INPUT_FOR[a["kind"]]:
            out.append(f"binding {i}: input {b['input']['kind']} cannot drive a {a['kind']} action")
        mp = b["action"].get("mapping")
        if a["kind"] == "continuous":
            if not mp or "output_range" not in mp:
                out.append(f"binding {i}: a continuous action needs a mapping with output_range")
            else:
                lo, hi = a["range"]
                o0, o1 = mp["output_range"]
                if not (lo <= min(o0, o1) and max(o0, o1) <= hi):
                    out.append(f"binding {i}: output {o0}-{o1} is outside the action's {lo}-{hi} {a['unit']}")
    return out


def map_value(b: dict, v: float) -> float:
    mp = b["action"]["mapping"]
    i0, i1 = mp.get("input_range", [0.0, 1.0])
    o0, o1 = mp["output_range"]
    x = min(1.0, max(0.0, (v - i0) / (i1 - i0))) if i1 != i0 else 0.0     # input position on the control, not the output
    if mp.get("curve") == "step":
        x = round(x)
    return o0 + (o1 - o0) * x


class ConnectorControl:
    """Per live session: proposed/armed panels, rate limits, watchdog, dispatch to the bench's validated paths."""

    def __init__(self, session):
        self.s = session
        self.drivers = drivers_for(getattr(session, "robot_model_id", "microduck"))
        self.devices = {"virtual-instrument": VirtualInstrument()}
        self.pinch_state: dict[tuple, dict] = {}
        self.panels: dict[str, dict] = {}
        self.last_at: dict[tuple[str, int], float] = {}
        self.touched: dict[tuple[str, int], float] = {}

    def on_message(self, msg: dict) -> dict | None:
        t = msg.get("type")
        if t == "panel_propose":
            doc = msg.get("doc") if isinstance(msg.get("doc"), dict) else propose_from_text(str(msg.get("text", ""))[:200], msg.get("object_id"), self.drivers)
            why = check(doc, self.drivers)
            doc = dict(doc, state="proposed")
            self.panels[doc["connector_id"]] = {"doc": doc, "problems": why}
            audit({"event": "proposed", "connector_id": doc["connector_id"], "session_id": self.s.session_id, "problems": why,
                   "author_kind": doc.get("generated_by", {}).get("author_kind")}, doc)
            return {"type": "panel", **self.view(doc["connector_id"])}
        cid = str(msg.get("connector_id", ""))
        p = self.panels.get(cid)
        if p is None:
            return {"type": "refused", "message": "unknown panel"}
        doc = p["doc"]
        if t == "panel_dry_run":                        # REQ-CNX-008: every binding evaluated at its input extremes
            if p["problems"]:
                return {"type": "refused", "message": "fix the problems first: " + "; ".join(p["problems"])}
            drv = self.drivers[doc["target"]["driver_id"]]
            report = []
            for i, b in enumerate(doc["bindings"]):
                a = drv["actions"][b["action"]["action_id"]]
                if a["kind"] == "continuous":
                    lo, hi = a["range"]
                    outs = [map_value(b, b["action"]["mapping"].get("input_range", [0, 1])[k]) for k in (0, 1)]
                    ok = all(lo - 1e-9 <= o <= hi + 1e-9 for o in outs)
                    report.append({"binding": i, "action": b["action"]["action_id"], "outputs": [round(o, 4) for o in outs], "ok": ok})
                else:
                    report.append({"binding": i, "action": b["action"]["action_id"], "outputs": ["trigger"], "ok": True})
            passed = all(r["ok"] for r in report)
            doc["state"] = "dry_run_passed" if passed else "proposed"
            p["dry_run"] = report
            doc.setdefault("verification", []).append({"at": _ts(), "kind": "dry_run", "result": "pass" if passed else "fail",
                                                       "evidence": "every binding at its input extremes; the device was not contacted"})
            if passed:                                  # the prompt is written by this code from validated fields only
                p["prompt"] = permission_prompt(doc, drv)
                p["prompt_digest"] = "sha256:" + hashlib.sha256(p["prompt"].encode()).hexdigest()
            audit({"event": "dry_run", "connector_id": cid, "passed": passed, "report": report}, doc)
            return {"type": "panel", **self.view(cid)}
        if t == "panel_arm":                            # REQ-CNX-005: a person confirms the prompt, only after a passed dry run
            if doc["state"] != "dry_run_passed":
                return {"type": "refused", "message": "run the dry run first"}
            if msg.get("confirm") not in ("button", "two_hand") or msg.get("prompt_digest") != p.get("prompt_digest"):
                audit({"event": "permission_refused", "connector_id": cid, "reason": "prompt not confirmed"}, doc)
                return {"type": "refused", "message": "confirm the permission prompt shown for this panel (button or two-hand confirm)"}
            doc["state"] = "armed"
            doc["permission"] = {"granted_by": "human", "granted_at": _ts(),
                                 "scope": f"{p['prompt_digest']} via {msg['confirm']}; expires after {PERMISSION_TTL_S // 60} min"}
            p["expires_at"] = time.monotonic() + PERMISSION_TTL_S
            audit({"event": "permission_granted", "connector_id": cid, "confirm": msg["confirm"], "prompt_digest": p["prompt_digest"]}, doc)
            audit({"event": "armed", "connector_id": cid}, doc)
            return {"type": "panel", **self.view(cid)}
        if t == "panel_disarm":
            self.disarm(cid, "user")
            return {"type": "panel", **self.view(cid)}
        if t == "panel_input":
            return self.input(cid, int(msg.get("binding", -1)), msg.get("value"))
        return None

    def disarm(self, cid: str, why: str) -> None:
        p = self.panels.get(cid)
        if p and p["doc"]["state"] == "armed":
            p["doc"]["state"] = "disarmed"
            p["doc"].pop("permission", None)                       # a fresh confirmation is needed to arm again
            audit({"event": "disarmed", "connector_id": cid, "reason": why}, p["doc"])
            for k, b in enumerate(p["doc"]["bindings"]):          # continuous robot controls return to rest when disarmed
                if b["action"]["action_id"] in ("set_walk_speed", "set_turn_rate"):
                    self._dispatch(p["doc"], b, 0.0, rest=True)
            drv = self.drivers.get(p["doc"]["target"]["driver_id"], {})
            if drv.get("kind") == "external_device":               # the device goes to its safe state, and we check it did
                r = self._device(p["doc"], drv["safe_action"], None)
                audit({"event": "safe_state", "connector_id": cid, "confirmed": r["confirmed"]}, p["doc"])

    def disarm_all(self, why: str) -> None:             # REQ-CNX-007: the global stop disarms everything at once
        for cid in list(self.panels):
            self.disarm(cid, why)

    def input(self, cid: str, i: int, value) -> dict | None:
        p = self.panels[cid]
        doc = p["doc"]
        if doc["state"] != "armed":
            return {"type": "refused", "message": f"panel is {doc['state']}: arm it first"}
        if not 0 <= i < len(doc["bindings"]):
            return {"type": "refused", "message": "unknown control"}
        now = time.monotonic()
        key = (cid, i)
        if now - self.last_at.get(key, -1e9) < 1.0 / doc["limits"]["max_rate_hz"]:      # REQ-CNX-006 rate limit
            return None
        self.last_at[key] = now
        self.touched[key] = now
        if time.monotonic() > p.get("expires_at", float("inf")):
            self.disarm(cid, "permission_expired")
            return {"type": "refused", "message": "the permission for this panel expired: dry run and confirm again"}
        b = doc["bindings"][i]
        a = self.drivers[doc["target"]["driver_id"]]["actions"][b["action"]["action_id"]]
        if a["kind"] == "continuous":
            if not isinstance(value, (int, float)):
                return {"type": "refused", "message": "a slider or knob needs a value"}
            out = map_value(b, float(value))
            lo, hi = a["range"]
            if not lo - 1e-9 <= out <= hi + 1e-9:                     # cannot happen after check(); belt and braces
                return {"type": "refused", "message": "value outside the declared range"}
        else:
            out = None
        r = self._dispatch(doc, b, out)
        audit({"event": "action", "connector_id": cid, "binding": i, "action": b["action"]["action_id"], "value": out,
               "sim_step": getattr(self.s, "step_n", None)}, doc)
        return r

    def on_xr_sample(self, sample: dict) -> None:
        """Armed pinch bindings (REQ-CNX-004). A trigger fires on the pinch's rising edge; a continuous action follows
        the pinch closure in [0, 1] through the binding's mapping, re-sent at most every 0.5 s while it is held so the
        watchdog sees a live hand. A side that is not `tracked` acts on nothing (its edge state is reset)."""
        for cid, p in list(self.panels.items()):
            doc = p["doc"]
            if doc["state"] != "armed":
                continue
            for i, b in enumerate(doc["bindings"]):
                if b["input"]["kind"] != "pinch":
                    continue
                for side in ([b["input"]["side"]] if b["input"].get("side") else ["left", "right"]):
                    key = (cid, i, side)
                    hd = (sample.get(side) or {})
                    hand = hd.get("hand") if hd.get("mode") == "hand" else None
                    if not hand or hand.get("tracking") != "tracked":
                        self.pinch_state.pop(key, None)
                        continue
                    a = self.drivers[doc["target"]["driver_id"]]["actions"][b["action"]["action_id"]]
                    st = self.pinch_state.setdefault(key, {"down": False, "v": None, "at": 0.0})
                    if a["kind"] == "trigger":
                        down = bool(hand.get("pinch"))
                        if down and not st["down"]:
                            self.input(cid, i, None)
                        st["down"] = down
                    else:
                        v = pinch_value(hand)
                        now = time.monotonic()
                        if v is not None and (st["v"] is None or abs(v - st["v"]) > 0.02 or now - st["at"] > 0.5):
                            before = self.last_at.get((cid, i))
                            self.input(cid, i, round(v, 3))
                            if self.last_at.get((cid, i)) != before:         # applied, not dropped by the rate limit
                                st["v"], st["at"] = v, now

    def watchdog(self) -> None:
        """Continuous robot controls not touched within the watchdog time go back to rest (REQ-CNX-006)."""
        now = time.monotonic()
        for cid, p in list(self.panels.items()):
            if p["doc"]["state"] == "armed" and now > p.get("expires_at", float("inf")):
                self.disarm(cid, "permission_expired")
        for (cid, i), t0 in list(self.touched.items()):
            p = self.panels.get(cid)
            if not p or p["doc"]["state"] != "armed":
                self.touched.pop((cid, i), None)
                continue
            b = p["doc"]["bindings"][i]
            if b["action"]["action_id"] in ("set_walk_speed", "set_turn_rate") and now - t0 > p["doc"]["limits"]["watchdog_timeout_s"]:
                self._dispatch(p["doc"], b, 0.0, rest=True)
                audit({"event": "watchdog_rest", "connector_id": cid, "binding": i}, p["doc"])
                self.touched.pop((cid, i), None)

    def _device(self, doc: dict, action: str, value: float | None) -> dict:
        """One device action with its receipt and before/after observation (REQ-CNX-009). A fail disarms."""
        drv = self.drivers[doc["target"]["driver_id"]]
        dev = self.devices.get(doc["target"]["driver_id"])
        spec = drv["actions"][action]
        if dev is None:
            return {"type": "device_ack", "sent": False, "confirmed": False, "message": "device not present"}
        before = dev.observe()
        receipt = dev.apply(action, spec, value)
        after = dev.observe()
        got = bool(receipt.get("ack")) and receipt.get("latency_s", 1e9) <= drv["receipt"]["timeout_s"]
        obs = _verify(action, spec, value, before, after)
        ver = doc.setdefault("verification", [])
        ver += [{"at": _ts(), "kind": "receipt", "result": "pass" if got else "inconclusive", "evidence": f"seq {receipt.get('seq')} ack {receipt.get('ack')}"},
                {"at": _ts(), "kind": "before_after_observation", "result": obs, "evidence": f"{before} -> {after}"}]
        del ver[:-40]
        audit({"event": "device_action", "connector_id": doc["connector_id"], "action": action, "value": value, "receipt": receipt,
               "observation": obs}, doc)
        confirmed = got and obs == "pass"
        if obs == "fail" and doc["state"] == "armed":
            self.disarm(doc["connector_id"], "verification_failed")
        return {"type": "device_ack", "action": action, "sent": True, "confirmed": confirmed,
                "message": "sent and confirmed" if confirmed else "sent, not confirmed"}

    def _dispatch(self, doc: dict, b: dict, value: float | None, rest: bool = False) -> dict | None:
        s, a = self.s, b["action"]["action_id"]
        if doc["target"]["kind"] == "external_device":
            return self._device(doc, a, value)
        if a == "set_walk_speed":
            return s.on_message({"type": "command", "forward_mps": value, "yaw_rate_radps": s.command[2]})
        if a == "set_turn_rate":
            return s.on_message({"type": "command", "forward_mps": s.command[0], "yaw_rate_radps": value})
        if a in ("set_gravity", "set_floor_friction"):
            key = "gravity_mps2" if a == "set_gravity" else "friction_mu"
            p = s.env.propose(f"{'gravity' if key == 'gravity_mps2' else 'floor friction'} {value:.3f}")
            return s.env.accept(p["proposal_id"]) if p["status"] == "valid" else {"type": "refused", "message": "; ".join(p["problems"])}
        if a.startswith("push_"):
            mag = self.drivers["sim-robot"]["actions"][a]["magnitude_n"]
            return s.on_message({"type": "quick_push", "side": a[5:], "magnitude_n": mag, "duration_s": 0.2})
        if a == "reset_robot":
            return s.on_message({"type": "reset"})
        if doc["target"]["kind"] == "sim_object" and s.objects is not None:
            oid = doc["target"].get("device_ref")
            cur = next((o for o in s.objects.listing() if o["object_id"] == oid), None)
            if cur is None:
                return {"type": "refused", "message": f"object {oid} is gone"}
            if a == "remove_object":
                prop = s.objects.propose({"op": "remove", "object_id": oid, "summary": f"remove {oid}"}, "panel")
                s.objects.queue.append(s.objects.proposals.pop(prop["proposal_id"]))
                return None
            spec = dict(cur["spec"], **({"mass_kg": round(value, 4)} if a == "set_mass" else {"friction_mu": round(value, 3)}))
            prop = s.objects.propose({"op": "edit", "object_id": oid, "object": spec, "summary": f"{oid}: {a} {value:.3f}"}, "panel")
            if prop["problems"]:
                return {"type": "refused", "message": "; ".join(prop["problems"])}
            s.objects.queue.append(s.objects.proposals.pop(prop["proposal_id"]))
            return None
        return {"type": "refused", "message": f"action {a} has no effect here"}

    def view(self, cid: str) -> dict:
        p = self.panels[cid]
        drv = self.drivers.get(p["doc"]["target"]["driver_id"], {"actions": {}})
        dev = self.devices.get(p["doc"]["target"]["driver_id"]) if drv.get("kind") == "external_device" else None
        left = p.get("expires_at")
        return {"connector_id": cid, "state": p["doc"]["state"], "problems": p["problems"], "dry_run": p.get("dry_run"),
                "target": p["doc"]["target"], "limits": p["doc"]["limits"],
                "prompt": p.get("prompt") if p["doc"]["state"] == "dry_run_passed" else None, "prompt_digest": p.get("prompt_digest"),
                "permission": p["doc"].get("permission"), "expires_in_s": round(left - time.monotonic()) if left and p["doc"]["state"] == "armed" else None,
                "mock": bool(drv.get("mock")), "risk": drv.get("risk"),
                "device": ({**dev.observe(), "events": dev.events[-8:]} if dev else None),
                "verification": p["doc"].get("verification", [])[-4:],
                "controls": [{"binding": i, "input": b["input"]["kind"], "side": b["input"].get("side"), "label": b["input"].get("label") or b["action"]["action_id"],
                              "action": b["action"]["action_id"], "kind": drv["actions"].get(b["action"]["action_id"], {}).get("kind"),
                              "unit": drv["actions"].get(b["action"]["action_id"], {}).get("unit", ""),
                              "output_range": (b["action"].get("mapping") or {}).get("output_range")} for i, b in enumerate(p["doc"]["bindings"])]}

    def snapshot(self) -> list[dict]:
        return [self.view(cid) for cid in list(self.panels)[-3:]]
