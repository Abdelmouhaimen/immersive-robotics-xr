"""Live bench (M-23, extended for M-02/M-04/M-05): host-authoritative real-time simulation streamed over WebSocket.

One or two Microducks (different policies, same start) walk live. Inputs - pointer-drag force, quick pushes, command
changes, reset, emergency stop, and XR input samples (head, hands, controllers) - are validated, bounded and LATCHED at
control-step boundaries, and every latched input is journalled, so a session can be re-executed headless and compared
bit for bit (ADR-0003/0008).

Two kinds of push, labelled differently everywhere:
- desktop pointer and quick pushes: exact applied forces set by the UI (capped at the robot's limit). Not measurements;
  MOCK for embodied purposes.
- XR hand / controller: the tracked point drives a force-limited proxy (ADR-0005, interaction/proxies.py); the force
  the robot receives is MuJoCo's contact force, ESTIMATED, tagged with the contact mapping id and version.
"""
from __future__ import annotations

import asyncio
import base64
import json
import time

import mujoco
import numpy as np

from ..interaction import xr_input
from ..interaction import capture as cap
from ..interaction import env_control
from ..interaction.loop_control import RETRAIN_WORDS, TEST_WORDS, LoopControl
from ..interaction.motion_control import MotionControl
from .. import motion as motion_text
from ..interaction.connectors import ConnectorControl
from ..interaction.object_control import ObjectControl, apply_entry as apply_object_entry
from ..interaction.objects import ObjectBank, limits_ref as object_limits_ref
from ..interaction.proxies import FORCE_EPS_N, ProxyBank, TargetLatch, load_mapping, load_mapping_ref, mapping_ref
from ..paths import RUNS
from ..robots import microduck as robot
from ..sim.runtime import uuid7

CONTROL_DT = robot.TIMESTEP * robot.DECIMATION      # 0.02 s
STALE_INPUT_S = 0.3                                  # a drag force not refreshed for this long is dropped
SNAPSHOT_RATES_HZ = (25, 50)
PUSH_GAP_STEPS = 5                                   # contact absent this long closes a push (0.1 s)
PUSH_OUTCOME_STEPS = 100                             # outcome judged 2 s after a push ends
SCHEMA_CHECK_FIRST, SCHEMA_CHECK_EVERY = 5, 30       # full JSON-Schema validation on a sample of XR inputs
RECOVERY_WINDOW_STEPS = 500                          # recovery time is looked for up to 10 s after a push ends
SUSTAINED_WINDOW_STEPS = 5                           # "sustained" force = 0.1 s rolling mean (E-1)
LINK_HISTORY_MAX = 2000
# Guided embodied trials (TEST_STRATEGY section 5, blocks D and E): reset, one push, outcome, next.
PROTOCOL_BLOCKS = {"D": ("hand", "press the trunk side slowly with a fingertip"),
                   "E": ("controller", "press the trunk side with the controller tip")}
PROTOCOL_TRIAL_TIMEOUT_S = 20.0
PROTOCOL_SETTLE_S = 1.0
# The impulse ceiling of scripted pushes (RobotModel.bounds_profile.max_impulse_n_s) also caps one drag gesture.


def _b64(a: np.ndarray) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=np.float32).tobytes()).decode()


def _r(v, n=4) -> list[float]:
    return [round(float(x), n) for x in v]


class SandboxRobot:
    def __init__(self, policy_id: str, offset_y: float, mapping: dict | None, objects_version: str | None = None):
        from ..robots import registry
        self.policy_id = policy_id
        self.R = R = registry.for_policy(policy_id)
        if abs(R.TIMESTEP * R.DECIMATION - CONTROL_DT) > 1e-12:
            raise ValueError(f"{R.ROBOT_ID}: control period must be {CONTROL_DT} s on the live bench")
        self.sim = R.build_sim(R.robot_manifest()["mjcf_entry"], R.DEFAULT_ACTUATOR, proxies=mapping)
        self.duck = R.Robot(self.sim, policy_id)
        self.bank = ProxyBank(self.sim.model, self.sim.data, mapping, CONTROL_DT, R.DECIMATION) if mapping else None
        self.objects = (ObjectBank(self.sim.model, self.sim.data, mapping, R.DECIMATION, CONTROL_DT, self.bank,
                                   **({"limits_version": objects_version} if objects_version else {}))
                        if mapping and "grasp" in mapping else None)
        self.n_bodies = (self.sim.model.nbody - (self.bank.n if self.bank else 0)
                         - (len(self.objects.slots) if self.objects else 0))      # robot bodies come first
        self.offset_y = offset_y
        self.unstable_events = 0
        self.reset()

    def reset(self):
        self.duck.reset(y=self.offset_y)
        if self.bank is not None:
            self.bank.reset()
        if getattr(self, "objects", None) is not None:
            self.objects.reset()                         # a reset clears the bench: every object parked
        self._badqacc = int(self.sim.data.warning[mujoco.mjtWarning.mjWARN_BADQACC].number)
        self.status = "stable"
        self.knockdowns = 0
        self._bad = 0
        self.max_tilt = 0.0

    def step(self, force: np.ndarray, command: tuple[float, float, float], targets: list | None = None) -> None:
        self.duck.set_command(*command)
        self.duck.policy_step()
        d = self.sim.data
        bank = self.bank
        objs = self.objects
        if bank is not None:
            bank.set_targets(targets if targets is not None else [None] * bank.n)
        if objs is not None:
            objs.begin_step()
        for j in range(self.R.DECIMATION):
            d.xfrc_applied[self.duck.trunk, :3] = force
            if bank is not None:
                bank.before_substep(j)
            if objs is not None:
                objs.before_substep()
            self.duck.physics_step()
            if bank is not None:
                bank.after_substep()
            if objs is not None:
                objs.after_substep()
        d.xfrc_applied[self.duck.trunk, :3] = 0.0
        if bank is not None:
            bank.after_control_step()
        if objs is not None:
            objs.end_step()
        if d.warning[mujoco.mjtWarning.mjWARN_BADQACC].number > self._badqacc or not self.duck.state_finite():
            self.unstable_events += 1
            self.reset()
            self.status = "unstable_reset"
            return
        tilt, z = self.duck.tilt(), self.duck.base_height()
        self.max_tilt = max(self.max_tilt, tilt)
        fd = self.R.robot_manifest()["fall_detector"]
        bad = tilt > fd["max_tilt_rad"] or z < fd["min_base_height_m"]
        self._bad = self._bad + 1 if bad else 0
        touching = bank is not None and bool((np.linalg.norm(bank.contact_force, axis=1) > FORCE_EPS_N).any())
        if self.status != "fallen" and self._bad * CONTROL_DT >= fd["confirm_time_s"]:
            self.status, self.knockdowns = "fallen", self.knockdowns + 1
        elif self.status == "fallen" and tilt <= fd["recovery_tilt_rad"] and z >= fd["recovery_min_base_height_m"]:
            self.status = "stable"
        elif self.status != "fallen":
            self.status = "disturbed" if (np.linalg.norm(force) > 0 or touching or tilt > fd["recovery_tilt_rad"]) else "stable"

    def snapshot(self) -> dict:
        d, n = self.sim.data, self.n_bodies
        out = {"policy_id": self.policy_id, "xpos": _b64(d.xpos[:n]), "xquat": _b64(d.xquat[:n]), "status": self.status,
               "unstable_events": self.unstable_events, "tilt_deg": round(float(np.degrees(self.duck.tilt())), 1),
               "knockdowns": self.knockdowns}
        if self.bank is not None:
            out["proxies"] = self.bank.snapshot()
        return out


class SandboxSession:
    """Owns the robots and the authoritative clock. Inputs arrive asynchronously and are latched per step."""

    def __init__(self, policies: list[str], embodied: bool = True):
        from ..interaction.proxies import mapping_for_robot
        from ..robots import registry
        self.session_id = uuid7()
        self.robot_model_id = registry.robot_of_policy(policies[0])          # M-21: one robot model per session
        policies = [p for p in policies if registry.robot_of_policy(p) == self.robot_model_id][:2]
        self.R = registry.get(self.robot_model_id)
        self.mapping = mapping_for_robot(self.robot_model_id) if embodied else None
        offsets = [0.0] if len(policies) == 1 else [self.R.PAIR_OFFSET, -self.R.PAIR_OFFSET]
        self.robots = [SandboxRobot(p, o, self.mapping) for p, o in zip(policies, offsets)]
        self.policies = policies          # (filtered to one robot model)
        self.step_n = 0
        self.command = (0.0, 0.0, 0.0)        # 2026-12-05: start standing (it used to walk at 0.2 m/s and leave the bench)
        self.drag: list[tuple[np.ndarray, float] | None] = [None] * len(policies)   # (force, t_received)
        self.drag_impulse = [0.0] * len(policies)       # impulse delivered by the current gesture
        self.max_impulse = float(self.R.robot_manifest()["bounds_profile"]["max_impulse_n_s"])
        self.pulses: list[dict] = []          # quick pushes: {robot, force, steps_left}
        self.paused = False
        self.model_variant = f"live-bench+proxies:{mapping_ref(self.mapping)}" if self.mapping else "live-bench"
        self.journal: list[dict] = [{"step": 0, "type": "session_start", "policies": policies, "command": list(self.command),
                                     "model_variant": self.model_variant, "robot_model_id": self.robot_model_id}]
        self.max_force = float(self.R.robot_manifest()["bounds_profile"]["max_external_force_n"])
        self.overruns = 0
        self.started = time.time()
        self.snapshot_hz = SNAPSHOT_RATES_HZ[0]
        self.last_forces = [np.zeros(3)] * len(policies)
        # XR / embodied state
        self.latch = TargetLatch(self.mapping, CONTROL_DT) if self.mapping else None
        self.proxy_index = {pid: k for k, pid in enumerate(self.latch.ids)} if self.latch else {}
        self.xr = {"received": 0, "rejected": 0, "out_of_order": 0, "schema_checked": 0, "schema_failed": 0,
                   "last_seq": -1, "last_t_xr_ms": None, "source_device": None, "calibration_id": None, "last_error": None}
        self.ack_seq: int | None = None
        self.ack_t_xr_ms: float | None = None
        self._last_targets_journalled: list | None = None
        self.pending_events: list[dict] = []
        self.event_counts: dict[str, int] = {}
        self.open_pushes: dict[tuple[int, int], dict] = {}
        self.pushes: list[dict] = []
        self.link_stats: dict | None = None
        self.link_history: list[dict] = []
        self.protocol: dict | None = None
        self.protocol_trials: list[dict] = []
        self.anchor: dict | None = None
        self.capture: cap.Capture | None = None
        self.last_capture: dict | None = None
        self.capture_followups: list[dict] = []
        self.combos: dict[str, dict] = {}          # saved recordings whose last push outcomes are still being judged
        self.env = env_control.EnvControl(self, self.R.robot_manifest()["bounds_profile"])
        self.last_proposal: dict | None = None             # newest proposal of any kind (the headset's ACCEPT pad)
        from ..authors import ROBOT_DEFAULTS
        self.motion = MotionControl(self, self.R.robot_manifest()["bounds_profile"],
                                    ROBOT_DEFAULTS.get(self.robot_model_id, ROBOT_DEFAULTS["microduck"])[1], CONTROL_DT)
        self.loop = LoopControl(self)
        self._path_plan, self._path_step = None, -10**9
        self.connectors = ConnectorControl(self)
        self.objects = ObjectControl(self) if self.robots[0].objects is not None else None
        if self.objects is not None:
            self.model_variant += f"+objects:{object_limits_ref()}"
            self.journal[0]["model_variant"] = self.model_variant

    # ---- inputs (called from the websocket handler) -------------------------------------
    def _cap(self, f) -> tuple[np.ndarray, bool]:
        v = np.array([float(f[0]), float(f[1]), 0.0])
        n = float(np.linalg.norm(v))
        if not np.isfinite(n):
            return np.zeros(3), True
        if n > self.max_force:
            return v * (self.max_force / n), True
        return v, False

    def _event(self, ev: dict) -> None:
        e = {"step": self.step_n, "type": "interaction_event", **ev}
        self.journal.append(e)
        self.pending_events.append(e)
        self.event_counts[ev["event"]] = self.event_counts.get(ev["event"], 0) + 1

    def on_xr_input(self, s) -> dict | None:
        if self.latch is None:
            return {"type": "error", "code": "embodied_disabled", "message": "this session has no proxies"}
        why = xr_input.quick_check(s)
        if why is None and s["session_id"] != self.session_id:
            why = "session_id does not match this session"
        if why:
            self.xr["rejected"] += 1
            self.xr["last_error"] = why
            n = self.xr["rejected"]
            return {"type": "error", "code": "invalid_xr_input", "message": why, "count": n} if n <= 3 or n % 100 == 0 else None
        if s["seq"] <= self.xr["last_seq"]:
            self.xr["out_of_order"] += 1
            return None
        x = self.xr
        x["received"] += 1
        if x["received"] <= SCHEMA_CHECK_FIRST or x["received"] % SCHEMA_CHECK_EVERY == 0:
            x["schema_checked"] += 1
            probs = xr_input.schema_problems(s)
            if probs:
                x["schema_failed"] += 1
                x["last_error"] = f"schema: {probs[0][0]} {probs[0][1]}"
        x["last_seq"], x["last_t_xr_ms"] = s["seq"], s["t_xr_ms"]
        x["source_device"] = s.get("source_device")
        x["last_rx_s"] = time.time()
        if s["calibration_id"] != x["calibration_id"]:
            x["calibration_id"] = s["calibration_id"]
        now = time.time()
        if self.capture is not None:
            self.capture.add_sample(s, time.time_ns(), self.step_n)
        if self.objects is not None:
            self.objects.on_sample(s, now)
        self.connectors.on_xr_sample(s)                         # REQ-CNX-004: armed pinch bindings
        points = xr_input.tracked_points(s)
        for pid, k in self.proxy_index.items():
            if pid in points:
                p, tracked = points[pid]
                self.latch.offer(k, None if p is None else np.asarray(p, dtype=float), tracked, now)
            else:
                self.latch.release(k)
        return None

    def on_message(self, msg: dict) -> dict | None:
        t = msg.get("type")
        if t == "xr_input":
            return self.on_xr_input(msg.get("sample"))
        i = int(msg.get("robot", 0))
        if t == "drag":
            if not 0 <= i < len(self.robots):
                return {"type": "error", "message": "unknown robot"}
            if msg.get("force") is None:
                self.drag[i] = None
                self.drag_impulse[i] = 0.0
            else:
                f, capped = self._cap(msg["force"])
                self.drag[i] = (f, time.time())
                return {"type": "ack", "capped": capped} if capped else None
        elif t == "quick_push":
            side = msg.get("side", "right")
            mag = float(msg.get("magnitude_n", 5.0))
            dur = float(msg.get("duration_s", 0.2))
            if side not in ("right", "left", "behind", "front"):
                return {"type": "refused", "message": f"unknown side {side!r}"}
            if not (0 < mag <= self.max_force) or not (0 < dur <= 0.5):
                return {"type": "refused", "message": f"quick push must be 0-{self.max_force} N and 0-0.5 s (asked {mag} N, {dur} s)"}
            for k in ([i] if msg.get("robot") is not None else range(len(self.robots))):
                h = self.robots[k].duck.heading()
                local = {"right": (0, 1), "left": (0, -1), "behind": (1, 0), "front": (-1, 0)}[side]
                f = mag * np.array([np.cos(h) * local[0] - np.sin(h) * local[1], np.sin(h) * local[0] + np.cos(h) * local[1], 0.0])
                self.pulses.append({"robot": k, "force": f, "steps_left": int(round(dur / CONTROL_DT))})
        elif t == "command":
            mc = self.R.robot_manifest()["bounds_profile"]["max_command"]       # the robot's own range (Microduck: 0.4 m/s, 1 rad/s)
            vx = float(np.clip(msg.get("forward_mps", 0.2), -mc["forward_mps"], mc["forward_mps"]))
            wz = float(np.clip(msg.get("yaw_rate_radps", 0.0), -mc["yaw_rate_radps"], mc["yaw_rate_radps"]))
            self.motion.cancel("thumbstick or speed control")
            self.command = (vx, 0.0, wz)
            self.journal.append({"step": self.step_n, "type": "command", "command": list(self.command)})
        elif t == "reset":
            for r in self.robots:
                r.reset()
            self.motion.cancel("reset", stand=True)
            self.drag = [None] * len(self.robots)
            self.pulses = []
            if self.latch:
                self.latch.clear()
            self._close_all_pushes(reason="reset")
            self._last_targets_journalled = None
            if self.objects is not None:
                self.objects.reset()
            self.journal.append({"step": self.step_n, "type": "reset"})
        elif t in ("estop", "pause"):
            self.paused, self.drag, self.pulses = True, [None] * len(self.robots), []
            if self.latch:
                self.latch.clear()
            for r in self.robots:                      # disengage every proxy immediately (E-7)
                if r.bank is not None:
                    r.bank.set_targets([None] * r.bank.n)
            self._close_all_pushes(reason=t)
            self.journal.append({"step": self.step_n, "type": t, "reason": msg.get("reason", "user_button")})
            self.motion.cancel(t, stand=True)
            if t == "estop":
                self._event({"event": "estop", "reason": msg.get("reason", "user_button")})
                self.connectors.disarm_all("global_stop")
        elif t == "resume":
            self.paused = False
            self.journal.append({"step": self.step_n, "type": "resume"})
        elif t == "calibration":
            cal = msg.get("T_W_X") or {}
            if not (isinstance(cal.get("yaw_rad"), (int, float)) and xr_input._pos_ok(cal.get("translation_m"))):
                return {"type": "error", "code": "invalid_calibration", "message": "T_W_X needs yaw_rad and translation_m"}
            if cal.get("scale", 1.0) != 1.0:
                return {"type": "refused", "message": "interaction_scale other than 1.0 is not supported in this build"}
            entry = {"step": self.step_n, "type": "calibration_changed", "calibration_id": msg.get("calibration_id"),
                     "T_W_X": {"yaw_rad": float(cal["yaw_rad"]), "translation_m": _r(cal["translation_m"], 5), "scale": 1.0}}
            a = msg.get("anchor")
            if isinstance(a, dict) and a.get("kind") in ("manual", "surface_hit_test", "floor_point") \
                    and isinstance(a.get("height_m"), (int, float)) and 0.0 <= float(a["height_m"]) <= 2.5:
                entry["anchor"] = {"kind": a["kind"], "height_m": round(float(a["height_m"]), 4)}      # REQ-MRO-002
                self.anchor = entry["anchor"]
            self.journal.append(entry)
        elif t == "set_rate":
            hz = int(msg.get("snapshot_hz", 25))
            if hz not in SNAPSHOT_RATES_HZ:
                return {"type": "refused", "message": f"snapshot rate must be one of {SNAPSHOT_RATES_HZ} Hz"}
            self.snapshot_hz = hz
        elif isinstance(t, str) and t.startswith("panel_"):
            return self.connectors.on_message(msg)
        elif t == "say":            # typed or spoken: retrain, test, motion, environment edit or object request (in that order)
            import re as _re
            text = str(msg.get("text", ""))[:300]
            low = text.lower()
            if _re.search(RETRAIN_WORDS, low):
                return self._remember("retrain", self.loop.propose_retrain(text))
            if _re.search(TEST_WORDS, low):
                return self._remember("test", self.loop.propose_test(text))
            if motion_text.is_motion_text(text) and env_control.is_env_text(text):
                return self._remember("combo", self._propose_combo(text))
            if motion_text.is_motion_text(text) and not env_control.is_env_text(text):
                return self._remember("motion", self.motion.propose(text))
            if env_control.is_env_text(text):
                return self._remember("env", self.env.propose(text))
            if self.objects is None:
                return {"type": "refused", "message": "objects are not available in this session"}
            return self._remember("object", self.objects.on_message({"type": "object_propose", "text": text}))
        elif t == "env_propose":
            return self._remember("env", self.env.propose(str(msg.get("text", ""))[:300]))
        elif t in ("env_accept", "proposal_accept") and (t == "env_accept" or (self.last_proposal or {}).get("kind") == "env"):
            r = self.env.accept(msg.get("proposal_id") or (self.last_proposal or {}).get("proposal_id"))
            self.last_proposal = None if r["type"] != "refused" else self.last_proposal
            return r
        elif t == "proposal_accept" and (self.last_proposal or {}).get("kind") == "combo":
            c = self.combos.pop(str(msg.get("proposal_id") or self.last_proposal["proposal_id"]), None)
            if c is None:
                return {"type": "refused", "message": "unknown or expired proposal"}
            r = self.env.accept(c["env"])                   # the floor first, then the walk, at the same step boundary
            if r["type"] == "refused":
                return r
            r = self.motion.accept(c["motion"])
            self.last_proposal = None if r["type"] != "refused" else self.last_proposal
            return {"type": "combo_queued", "proposal_id": c["proposal_id"]} if r["type"] != "refused" else r
        elif t == "proposal_accept" and (self.last_proposal or {}).get("kind") in ("motion", "test", "retrain"):
            kind, pid = self.last_proposal["kind"], msg.get("proposal_id") or self.last_proposal["proposal_id"]
            r = self.motion.accept(pid) if kind == "motion" else self.loop.accept(pid)
            self.last_proposal = None if r["type"] != "refused" else self.last_proposal
            return r
        elif t == "xr_ended":                              # the headset left VR: queued retraining may start now
            return self.loop.start_retrain("headset left VR")
        elif t == "retrain_start_now":                     # desktop button: start queued retraining while nobody is in VR
            return self.loop.start_retrain("started from the desktop")
        elif t == "proposal_accept":
            r = self.objects.on_message({"type": "object_accept", "proposal_id": msg.get("proposal_id") or (self.last_proposal or {}).get("proposal_id"),
                                         "via": msg.get("via")}) \
                if self.objects is not None else {"type": "refused", "message": "nothing to accept"}
            self.last_proposal = None if r and r.get("type") != "refused" else self.last_proposal
            return r
        elif t == "proposal_dismiss":
            self.last_proposal = None
        elif isinstance(t, str) and t.startswith("object_"):
            if self.objects is None:
                return {"type": "refused", "message": "objects are not available in this session"}
            r = self.objects.on_message(msg)
            if t == "object_propose" and r:
                self._remember("object", r)
            return r
        elif t == "capture_start":
            if self.capture is not None:
                return {"type": "refused", "message": "already recording"}
            scopes = msg.get("scopes", list(cap.SCOPES_OFFERED))
            subject = msg.get("subject_ref", "p1")
            why = cap.check_request(scopes, subject)
            if why:
                return {"type": "refused", "message": f"recording not started: {why}"}
            self.capture = cap.Capture(self, scopes, subject)
            self.journal.append({"step": self.step_n, "type": "capture_started", "capture_id": self.capture.capture_id, "scopes": scopes,
                                 "notice_version": cap.NOTICE_VERSION})
            return {"type": "capture_started", "capture_id": self.capture.capture_id, "scopes": scopes, "notice_version": cap.NOTICE_VERSION}
        elif t == "capture_stop":
            if self.capture is None:
                return {"type": "refused", "message": "not recording"}
            return self.capture_stop("user")
        elif t == "protocol_start":
            n = msg.get("trials", 10)
            if not isinstance(n, int) or not 1 <= n <= 10:
                return {"type": "refused", "message": "trials must be 1-10"}
            return self._protocol_start(str(msg.get("block", "")), n)
        elif t == "protocol_stop":
            if self.protocol and self.protocol["phase"] not in ("done", "aborted"):
                self.protocol["phase"] = "aborted"
                self.journal.append({"step": self.step_n, "type": "protocol_aborted", "block": self.protocol["block"]})
        elif t == "link_stats":
            st = msg.get("stats")
            if isinstance(st, dict) and len(json.dumps(st)) < 20000:
                self.link_stats = st
                if len(self.link_history) < LINK_HISTORY_MAX:
                    self.link_history.append({"step": self.step_n, "stats": st})
        return None

    # ---- pushes (embodied contact bookkeeping, for the push list and push capture) ------------------------
    def _track_pushes(self) -> None:
        for i, r in enumerate(self.robots):
            if r.bank is None:
                continue
            d = r.sim.data
            for k, pid in enumerate(r.bank.ids):
                f = r.bank.contact_force[k]
                fn = float(np.linalg.norm(f))
                key = (i, k)
                p = self.open_pushes.get(key)
                if fn > FORCE_EPS_N:
                    if p is None:
                        R = d.xmat[r.duck.trunk].reshape(3, 3)
                        p = {"push_id": uuid7(), "robot": i, "policy_id": r.policy_id, "proxy_id": pid,
                             "source": "hand" if "hand" in pid else "controller", "start_step": self.step_n,
                             "heading_rad": float(np.arctan2(R[1, 0], R[0, 0])), "knockdowns_before": r.knockdowns,
                             "command": list(self.command), "samples": [], "gap": 0, "saturated_steps": 0, "bodies": {},
                             "rate_limited_steps": 0, "tracking_gap_steps": 0, "input_age_ms": []}
                        self.open_pushes[key] = p
                    R = d.xmat[r.duck.trunk].reshape(3, 3)
                    pt_body = R.T @ (r.bank.contact_point[k] - d.xpos[r.duck.trunk])
                    p["samples"].append({"step": self.step_n, "force_world_n": _r(f, 4), "point_trunk_m": _r(pt_body, 4)})
                    bname = mujoco.mj_id2name(r.sim.model, mujoco.mjtObj.mjOBJ_BODY, int(r.bank.contact_body[k])) or "?"
                    p["bodies"][bname] = p["bodies"].get(bname, 0) + 1
                    p["saturated_steps"] += int(r.bank.saturated[k])
                    p["rate_limited_steps"] += int(self.latch.limiting[k])
                    p["tracking_gap_steps"] += int(self.latch.lost_since[k] is not None)
                    p["input_age_ms"].append(round(float(self.latch.age_s[k]) * 1000, 1))
                    p["gap"] = 0
                elif p is not None:
                    p["gap"] += 1
                    p["samples"].append({"step": self.step_n, "force_world_n": [0.0, 0.0, 0.0], "point_trunk_m": p["samples"][-1]["point_trunk_m"]})
                    if p["gap"] >= PUSH_GAP_STEPS:
                        self._close_push(key, "contact_ended")
        for p in self.pushes:
            if p.get("recovery") == "looking":
                # recovered = status "stable" held for the detector's stable time (0.5 s), after getting up if it fell;
                # recovery time = push end -> start of that stable stretch (fixed 2026-11-28: the first stable instant
                # was used before, which can precede the fall)
                r = self.robots[p["robot"]]
                need = round(float(r.R.robot_manifest()["fall_detector"]["recovery_stable_time_s"]) / CONTROL_DT)
                if r.status == "stable":
                    p.setdefault("_stable_since", self.step_n)
                    if self.step_n - p["_stable_since"] >= need:
                        p["recovery_time_s"], p["recovery"] = round((p.pop("_stable_since") - p["end_step"]) * CONTROL_DT, 2), "done"
                else:
                    p.pop("_stable_since", None)
                if p.get("recovery") == "looking" and self.step_n >= p["end_step"] + RECOVERY_WINDOW_STEPS:
                    p["recovery_time_s"], p["recovery"] = None, "not_within_10s"
                    p.pop("_stable_since", None)
            if p["outcome"] == "pending" and self.step_n >= p["end_step"] + PUSH_OUTCOME_STEPS:
                r = self.robots[p["robot"]]
                p["outcome"] = "knocked_down" if r.knockdowns > p["knockdowns_before"] else "stayed_up"

    def _close_push(self, key, reason: str) -> None:
        p = self.open_pushes.pop(key)
        while p["samples"] and p["samples"][-1]["force_world_n"] == [0.0, 0.0, 0.0]:
            p["samples"].pop()
        if not p["samples"]:
            return
        F = np.array([s["force_world_n"] for s in p["samples"]])
        n = np.linalg.norm(F, axis=1)
        w = min(SUSTAINED_WINDOW_STEPS, len(n))
        ages = p.pop("input_age_ms", [])
        p.update(end_step=p["samples"][-1]["step"] + 1, duration_s=round(len(F) * CONTROL_DT, 3), peak_force_est_n=round(float(n.max()), 3),
                 impulse_est_n_s=round(float(n.sum() * CONTROL_DT), 4), mean_force_est_n=round(float(n.mean()), 3),
                 sustained_peak_est_n=round(float(np.convolve(n, np.ones(w) / w, mode="valid").max()), 3),
                 input_age_ms_mean=round(float(np.mean(ages)), 1) if ages else None,
                 input_age_ms_max=round(float(np.max(ages)), 1) if ages else None,
                 closed_by=reason, outcome="pending", recovery="looking", recovery_time_s=None,
                 contact_mapping=mapping_ref(self.mapping), label="ESTIMATED")
        p.pop("gap", None)
        self.pushes.append(p)
        self.journal.append({"step": self.step_n, "type": "push_recorded", "push_id": p["push_id"], "robot": p["robot"],
                             "proxy_id": p["proxy_id"], "peak_force_est_n": p["peak_force_est_n"], "impulse_est_n_s": p["impulse_est_n_s"]})

    def _close_all_pushes(self, reason: str) -> None:
        for key in list(self.open_pushes):
            self._close_push(key, reason)

    def push_summaries(self, n: int = 8) -> list[dict]:
        keys = ("push_id", "robot", "policy_id", "proxy_id", "source", "start_step", "duration_s", "peak_force_est_n",
                "impulse_est_n_s", "mean_force_est_n", "sustained_peak_est_n", "outcome", "recovery_time_s", "contact_mapping",
                "label", "bodies", "saturated_steps", "rate_limited_steps", "tracking_gap_steps", "input_age_ms_mean", "trial")
        return [{k: p.get(k) for k in keys} for p in self.pushes[-n:]]

    def _propose_combo(self, text: str) -> dict:
        """One sentence with both a floor/gravity change and a walk ("walk a 50 cm circle on a slippery floor"): two
        proposals, each checked on its own, shown and accepted together. Either one rejected rejects both."""
        e, m = self.env.propose(text), self.motion.propose(text)
        problems = [f"environment: {x}" for x in e.get("problems", [])] + [f"walk: {x}" for x in m.get("problems", [])]
        pid = uuid7()
        self.combos = dict(list(self.combos.items())[-4:])
        self.combos[pid] = {"proposal_id": pid, "env": e["proposal_id"], "motion": m["proposal_id"]}
        return {"type": "combo_proposal", "proposal_id": pid, "text": text[:200], "status": "rejected" if problems else "valid",
                "problems": problems, "summary": f"{e.get('summary') or 'environment'}, then {m.get('summary') or 'walk'}"}

    def _remember(self, kind: str, reply: dict | None) -> dict | None:
        if reply and reply.get("proposal_id"):
            self.last_proposal = {"kind": kind, "proposal_id": reply["proposal_id"], "status": reply.get("status"),
                                  "summary": reply.get("short") or reply.get("summary") or reply.get("text", ""), "problems": reply.get("problems", [])[:3],
                                  "needs_two_hand_confirm": bool(reply.get("association"))}
        return reply

    def capture_stop(self, ended_by: str) -> dict:
        c, self.capture = self.capture, None
        self.journal.append({"step": self.step_n, "type": "capture_stopped", "capture_id": c.capture_id, "ended_by": ended_by})
        m = c.stop(ended_by)
        if "sim_events" in c.scopes:                     # derived files for "retrain on this recording"
            from ..interaction.loop_control import RECORDING_AUTHOR, bench_spec
            in_window = [q for q in self.pushes if q["start_step"] >= c.start_step]
            plan = self.motion.active or (self.motion.last if any(any(q.get("command", [0])) for q in in_window) else None)
            bench = {**bench_spec(self, plan, RECORDING_AUTHOR), "session_id": self.session_id, "robot_model_id": self.robot_model_id,
                     "note": "bench settings at the end of the recording"}
            cap.write_pushes(c.capture_id, self.session_id, in_window, bench)
            self.capture_followups.append({"capture_id": c.capture_id, "start": c.start_step, "end": self.step_n})
        self.last_capture = {"capture_id": c.capture_id, "ended_by": ended_by, "duration_s": round(c.seconds, 1),
                             "scopes": list(c.scopes), "start_step": c.start_step, "end_step": self.step_n,
                             "streams": {st["name"]: st["sample_count"] for st in m["streams"]}}
        return {"type": "capture_saved", **self.last_capture}

    # ---- guided embodied trials (protocol blocks D and E) ----------------------------------------------
    def _protocol_start(self, block: str, n: int = 10) -> dict | None:
        if block not in PROTOCOL_BLOCKS:
            return {"type": "refused", "message": f"unknown protocol block {block!r} (D = hand, E = controller)"}
        if self.latch is None:
            return {"type": "refused", "message": "this session has no proxies"}
        src, what = PROTOCOL_BLOCKS[block]
        self.protocol_attempts = getattr(self, "protocol_attempts", 0) + 1
        self.protocol = {"block": block, "source": src, "what": what, "n": n, "i": 0, "phase": "starting",
                         "phase_step": self.step_n, "registered": 0, "trial": None, "attempt": self.protocol_attempts}
        self.journal.append({"step": self.step_n, "type": "protocol_start", "block": block, "source": src, "trials": n})
        self._protocol_next_trial(self.step_n)              # called between steps: applies before step_n
        return None

    def _protocol_next_trial(self, at_step: int) -> None:
        """at_step: the first control step that sees the reset (journal convention: events apply before that step)."""
        pr = self.protocol
        pr["i"] += 1
        for r in self.robots:                                   # robot reset between trials (TEST_STRATEGY 5.2)
            r.reset()
        if self.latch:
            self.latch.clear()
        self._close_all_pushes(reason="protocol_reset")
        self._last_targets_journalled = None
        if self.objects is not None:
            self.objects.reset()
        self.paused = False
        self.journal.append({"step": at_step, "type": "reset", "reason": f"protocol {pr['block']} trial {pr['i']}"})
        pr["trial"] = {"block": pr["block"], "trial": pr["i"], "attempt": pr["attempt"], "source": pr["source"], "start_step": at_step,
                       "registered": False, "push_id": None, "other_source_pushes": 0, "extra_pushes": 0}
        pr["phase"], pr["phase_step"] = "waiting", at_step

    def _protocol_tick(self) -> None:
        pr = self.protocol
        if pr["phase"] in ("done", "aborted"):
            return
        tr = pr["trial"]
        since = (self.step_n - pr["phase_step"]) * CONTROL_DT
        new = [p for p in self.pushes if p["start_step"] >= tr["start_step"] and p["robot"] == 0 and "trial" not in p]
        for p in new:
            if p["source"] != pr["source"]:
                p["trial"] = None
                tr["other_source_pushes"] += 1
            elif tr["push_id"] is None and pr["phase"] == "waiting":
                p["trial"] = f"{pr['block']}{pr['i']}"
                tr["push_id"], tr["registered"] = p["push_id"], True
                pr["registered"] += 1
                pr["phase"], pr["phase_step"] = "judging", self.step_n
            else:
                p["trial"] = None
                tr["extra_pushes"] += 1
        if pr["phase"] == "waiting" and since >= PROTOCOL_TRIAL_TIMEOUT_S and not any(
                key[0] == 0 and self.open_pushes[key]["source"] == pr["source"] for key in self.open_pushes):
            tr["timeout"] = True
            pr["phase"], pr["phase_step"] = "settling", self.step_n
        elif pr["phase"] == "judging":
            p = next(p for p in self.pushes if p["push_id"] == tr["push_id"])
            if p["outcome"] != "pending" and p.get("recovery") != "looking":
                tr.update(outcome=p["outcome"], recovery_time_s=p["recovery_time_s"], peak_force_est_n=p["peak_force_est_n"])
                pr["phase"], pr["phase_step"] = "settling", self.step_n
        elif pr["phase"] == "settling" and since >= PROTOCOL_SETTLE_S:
            self.protocol_trials.append(tr)
            self.journal.append({"step": self.step_n, "type": "protocol_trial", **{k: tr[k] for k in ("block", "trial", "registered", "push_id")}})
            if pr["i"] >= pr["n"]:
                pr["phase"] = "done"
                self.journal.append({"step": self.step_n, "type": "protocol_done", "block": pr["block"], "registered": pr["registered"]})
            else:
                self._protocol_next_trial(self.step_n + 1)      # called inside step(): physics of step_n already ran

    def protocol_state(self) -> dict | None:
        pr = self.protocol
        if pr is None:
            return None
        msg = {"waiting": f"Trial {pr['i']}/{pr['n']}: {pr['what']}",
               "judging": f"Trial {pr['i']}/{pr['n']}: push recorded, watching the outcome",
               "settling": f"Trial {pr['i']}/{pr['n']}: resetting the robot",
               "done": f"Block {pr['block']} done: {pr['registered']}/{pr['n']} pushes registered",
               "aborted": f"Block {pr['block']} stopped after {len(self.protocol_trials)} trials"}.get(pr["phase"], "")
        return {"block": pr["block"], "source": pr["source"], "i": pr["i"], "n": pr["n"], "phase": pr["phase"],
                "registered": pr["registered"], "message": msg}

    # ---- the authoritative step ---------------------------------------------------------
    def step(self) -> None:
        now = time.time()
        targets = None
        if self.latch is not None:
            targets, events = self.latch.latch(now, self._distance_to_robots)
            for ev in events:
                self._event(ev)
            tj = [None if t is None else _r(t, 6) for t in targets]
            targets = [None if t is None else np.array(t, dtype=float) for t in tj]     # physics uses exactly what is journalled
            if tj != self._last_targets_journalled and (any(t is not None for t in tj) or self._last_targets_journalled is not None):
                self.journal.append({"step": self.step_n, "type": "proxy_targets", "targets_m": tj})
                self._last_targets_journalled = tj if any(t is not None for t in tj) else None
            # targets are re-sent each step only when they change; replay holds the last journalled value
            self.ack_seq, self.ack_t_xr_ms = (self.xr["last_seq"], self.xr["last_t_xr_ms"]) if self.xr["received"] else (None, None)
        forces = []
        for i, r in enumerate(self.robots):
            f = np.zeros(3)
            dg = self.drag[i]
            if dg is not None:
                if now - dg[1] > STALE_INPUT_S:
                    self.drag[i] = None
                    self.drag_impulse[i] = 0.0
                    self.journal.append({"step": self.step_n, "type": "drag_dropped_stale", "robot": i})
                elif self.drag_impulse[i] + float(np.linalg.norm(dg[0])) * CONTROL_DT <= self.max_impulse + 1e-9:
                    f = f + dg[0]
                    self.drag_impulse[i] += float(np.linalg.norm(dg[0])) * CONTROL_DT
            for p in self.pulses:
                if p["robot"] == i and p["steps_left"] > 0:
                    f = f + p["force"]
            n = float(np.linalg.norm(f))
            if n > self.max_force:
                f = f * (self.max_force / n)
            forces.append(f)
            if n > 0:
                self.journal.append({"step": self.step_n, "type": "force", "robot": i, "force_world_n": [float(x) for x in f]})
        for p in self.pulses:
            p["steps_left"] -= 1
        self.pulses = [p for p in self.pulses if p["steps_left"] > 0]
        self.connectors.watchdog()
        self.env.before_step(self.step_n)
        self.motion.before_step(self.step_n)
        if self.objects is not None:
            self.objects.before_step(self.step_n, now)
        for r, f in zip(self.robots, forces):
            r.step(f, self.command, targets)
        if self.objects is not None:
            self.objects.after_step(self.step_n, CONTROL_DT)
        self.last_forces = forces
        for r in self.robots:
            if r.bank is not None and r.bank.events:
                for ev in r.bank.events:
                    self._event(ev)
                r.bank.events.clear()
        self._track_pushes()
        if self.capture_followups:
            self.flush_capture_pushes(final=False)
        if self.protocol is not None:
            self._protocol_tick()
        self.step_n += 1
        if self.capture is not None:
            self.capture.add_step(self.step_n)
            if self.capture.seconds > cap.MAX_SECONDS:
                self.capture_stop("time_limit")

    def flush_capture_pushes(self, final: bool) -> None:
        """Rewrite a saved recording's pushes.json once every push in its window has an outcome (or at session end)."""
        keep = []
        for fu in self.capture_followups:
            win = [q for q in self.pushes if fu["start"] <= q["start_step"] <= fu["end"]]
            if final or all(q.get("outcome") in ("knocked_down", "stayed_up") for q in win):
                try:
                    cap.write_pushes(fu["capture_id"], self.session_id, win, None)
                except FileNotFoundError:
                    pass                                   # deleted meanwhile
            else:
                keep.append(fu)
        self.capture_followups = keep

    def headset_in_vr(self) -> bool:
        """A Quest is sending poses to this session now (last sample under 3 s ago)."""
        return self.xr.get("source_device") == "quest3" and time.time() - self.xr.get("last_rx_s", 0.0) < 3.0

    def _distance_to_robots(self, point: np.ndarray) -> float:
        return min(r.bank.coarse_distance(point) for r in self.robots if r.bank is not None)

    def snapshot(self) -> dict:
        snap = {"type": "state", "session_id": self.session_id, "step": self.step_n, "sim_time_s": round(self.step_n * CONTROL_DT, 3),
                "data_mode": "LIVE_SIMULATION", "input": self.input_label(), "t_host_ms": round(time.monotonic() * 1000, 2),
                "paused": self.paused, "command": list(self.command), "overruns": self.overruns, "snapshot_hz": self.snapshot_hz,
                "drag_impulse_n_s": [round(x, 3) for x in self.drag_impulse], "max_impulse_n_s": self.max_impulse,
                "robots": [dict(r.snapshot(), force_world_n=_r(f, 3)) for r, f in zip(self.robots, self.last_forces)]}
        if self.mapping:
            snap["embodied"] = {"contact_mapping": mapping_ref(self.mapping), "force_label": "ESTIMATED", "ack_seq": self.ack_seq,
                                "ack_t_xr_ms": self.ack_t_xr_ms, "source_device": self.xr["source_device"],
                                "xr_received": self.xr["received"], "xr_rejected": self.xr["rejected"],
                                "schema_checked": self.xr["schema_checked"], "schema_failed": self.xr["schema_failed"],
                                "proxy_state": list(self.latch.state), "events": self.pending_events[-20:],
                                "event_counts": self.event_counts, "pushes": self.push_summaries(),
                                "protocol": self.protocol_state()}
            self.pending_events = []
        if self.objects is not None:
            snap["objects"] = self.objects.snapshot()
        snap["env"] = self.env.snapshot()
        snap["panels"] = self.connectors.snapshot()
        snap["proposal"] = self.last_proposal
        a = self.motion.active
        wp = bool(a) and (self._path_plan != a["plan_id"] or self.step_n - self._path_step >= 50)
        if wp:
            self._path_plan, self._path_step = a["plan_id"], self.step_n
        snap["motion"] = self.motion.snapshot(with_path=wp)
        if self.loop.test or self.loop.retrain:
            snap["loop"] = self.loop.snapshot()
        c = self.capture
        snap["capture"] = {"recording": c is not None, "capture_id": c.capture_id if c else None, "seconds": round(c.seconds, 1) if c else 0,
                           "scopes": c.scopes if c else None, "samples": len(c.head) or len(c.hands) or len(c.ctrl) if c else 0,
                           "last_saved": self.last_capture, "offered": list(cap.SCOPES_OFFERED), "notice_version": cap.NOTICE_VERSION}
        if c is not None:                                  # pushes so far in this recording (outcome judged 2 s after each)
            win = [q for q in self.pushes if q["start_step"] >= c.start_step]
            snap["capture"].update(pushes=len(win), knocked_down=sum(1 for q in win if q.get("outcome") == "knocked_down"))
        return snap

    def input_label(self) -> str:
        dev = self.xr["source_device"] if self.xr["received"] else None
        if dev == "quest3":
            return f"Quest hands/controllers: pose tracking; contact forces ESTIMATED ({mapping_ref(self.mapping)})"
        if dev == "desktop_emulator":
            return f"desktop headset emulator: MOCK input; contact forces ESTIMATED ({mapping_ref(self.mapping)})"
        return "desktop pointer (exact capped force, MOCK for embodied purposes)"

    def save(self) -> dict:
        rd = RUNS / "sandbox" / self.session_id
        rd.mkdir(parents=True, exist_ok=True)
        self._close_all_pushes(reason="session_saved")
        digests = [r.duck.state_digest() for r in self.robots]
        rec = {"session_id": self.session_id, "robot_model_id": self.robot_model_id, "policies": self.policies, "steps": self.step_n, "control_dt_s": CONTROL_DT,
               "model_variant": self.model_variant, "contact_mapping": mapping_ref(self.mapping) if self.mapping else None,
               "final_state_digests": digests, "overruns": self.overruns, "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "xr_input": {k: v for k, v in self.xr.items() if k != "calibration_id"}, "interaction_event_counts": self.event_counts,
               "pushes": len(self.pushes), "link_stats": self.link_stats, "link_stats_history": self.link_history,
               "protocol_trials": self.protocol_trials,
               "object_impacts": self.objects.impacts if self.objects is not None else [], "bench_anchor": self.anchor,
               "note": "Inputs latched per control step; re-execute with replay_session() to verify."}
        (rd / "session.json").write_text(json.dumps(rec, indent=2) + "\n")
        (rd / "journal.jsonl").write_text("\n".join(json.dumps(e, separators=(",", ":")) for e in self.journal) + "\n")
        if self.pushes:
            (rd / "pushes.json").write_text(json.dumps(self.pushes, indent=1) + "\n")
        return {k: rec[k] for k in ("session_id", "policies", "steps", "model_variant", "final_state_digests", "pushes")}


def replay_session(session_id: str) -> dict:
    """Re-execute a saved live-bench session headless from its journal; compare final states bit for bit."""
    rd = RUNS / "sandbox" / session_id
    rec = json.loads((rd / "session.json").read_text())
    journal = [json.loads(line) for line in (rd / "journal.jsonl").read_text().splitlines() if line.strip()]
    from ..robots import registry
    pair = registry.for_policy(rec["policies"][0]).PAIR_OFFSET
    offsets = [0.0] if len(rec["policies"]) == 1 else [pair, -pair]
    mapping = None
    if str(rec.get("model_variant", "live-bench")).startswith("live-bench+proxies:"):
        mapping = load_mapping_ref(str(rec.get("contact_mapping")))
        if mapping is None:
            return {"session_id": session_id, "identical": False, "steps": rec["steps"],
                    "reason": f"session used contact mapping {rec.get('contact_mapping')}, which this build does not have"}
    mv = str(rec.get("model_variant", ""))
    objects_version = mv.split("+objects:bench-objects@", 1)[1] if "+objects:bench-objects@" in mv else None
    robots = [SandboxRobot(p, o, mapping, objects_version) for p, o in zip(rec["policies"], offsets)]
    by_step: dict[int, list[dict]] = {}
    for e in journal:
        by_step.setdefault(e["step"], []).append(e)
    command = tuple(journal[0]["command"])
    n_prox = robots[0].bank.n if robots[0].bank else 0
    targets: list = [None] * n_prox
    for k in range(rec["steps"]):
        forces = [np.zeros(3) for _ in robots]
        for e in by_step.get(k, []):
            t = e["type"]
            if t == "command":
                command = tuple(e["command"])
            elif t == "reset":
                for r in robots:
                    r.reset()
                targets = [None] * n_prox
            elif t in ("estop", "pause"):
                targets = [None] * n_prox
                for r in robots:
                    if r.bank is not None:
                        r.bank.set_targets([None] * n_prox)
            elif t == "force":
                forces[e["robot"]] = np.array(e["force_world_n"])
            elif t == "proxy_targets":
                targets = [None if p is None else np.array(p, dtype=float) for p in e["targets_m"]]
            elif t in ("object_spawn", "object_despawn", "grab", "release") and robots[0].objects is not None:
                apply_object_entry(robots[0].objects, e)
            elif t == "env_changed":
                env_control.apply_entry(robots, e)
        for r, f in zip(robots, forces):
            r.step(f, command, targets if mapping else None)
    got = [r.duck.state_digest() for r in robots]
    return {"session_id": session_id, "identical": got == rec["final_state_digests"], "steps": rec["steps"],
            "model_variant": rec.get("model_variant", "live-bench")}


def load_pushes(session_id: str) -> list[dict]:
    p = RUNS / "sandbox" / session_id / "pushes.json"
    return json.loads(p.read_text()) if p.exists() else []


CAPTURE_LEAD_S, CAPTURE_TAIL_S = 2.0, 4.0


def capture_spec(session_id: str, push: dict) -> dict:
    """Push capture (M-05, ADR-0005): turn one recorded embodied push into a scenario with a force_profile perturbation.

    The samples are the ESTIMATED contact forces the robot received, expressed in the robot-heading frame at the start
    of the push and re-applied to the trunk at the recorded contact point (trunk frame). Contacts on legs or head are
    re-applied to the trunk at the same point, which is exact only for trunk contacts. Replayed open-loop, the profile
    applies the same force history whatever the robot now does: it is "the same force history", not "the same person
    pushing again"."""
    from ..robots import registry
    R = registry.for_policy(push["policy_id"])
    h = float(push["heading_rad"])
    c, sn = np.cos(-h), np.sin(-h)
    samples = []
    for smp in push["samples"]:
        f = smp["force_world_n"]
        samples.append({"force_n": [round(c * f[0] - sn * f[1], 4), round(sn * f[0] + c * f[1], 4), round(f[2], 4)],
                        "point_body_m": smp["point_trunk_m"]})
    who = push["proxy_id"].replace("-", " ")
    dur = round(CAPTURE_LEAD_S + len(samples) * CONTROL_DT + CAPTURE_TAIL_S, 2)
    mid, ver = push["contact_mapping"].split("@")
    cmd = push.get("command", [0.0, 0.0, 0.0])
    return {
        "schema_version": "1.0.0", "scenario_id": f"captured-push-{push['push_id'][-8:]}",
        "title": f"Captured push: {who}, {push['peak_force_est_n']:.1f} N peak (estimated)",
        "intent_text": f"Replay of a {push['duration_s']:.2f} s {push['source']} push from the live bench "
                       f"(session {session_id[:8]}), open-loop, as estimated contact forces ({push['contact_mapping']}).",
        "generated_by": {"author_kind": "captured_interaction", "author_id": "live-bench/push-capture-1.0.0",
                         "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
        "robot": {"robot_model_id": R.ROBOT_ID, "policy_id": push["policy_id"], "task": "walk",
                  "command": {"forward_mps": float(cmd[0]), "lateral_mps": float(cmd[1]), "yaw_rate_radps": float(cmd[2])}},
        "environment": {"ground": {"friction_mu": 1.0}},
        "perturbations": [{"id": "captured-push", "type": "force_profile", "label": f"captured {who} push (estimated forces)",
                           "body": R.TRUNK, "direction_frame": "robot_heading", "start_s": CAPTURE_LEAD_S,
                           "sample_period_s": CONTROL_DT, "samples": samples,
                           "origin": {"source_run_id": session_id, "source_event_id": push["push_id"],
                                      "contact_mapping_id": mid, "contact_mapping_version": ver}}],
        "duration_s": dur,
        "randomization": {"initial_yaw_rad_range": [-3.1416, 3.1416]},
        "outcome": {"stop_on_fall": False},
    }


LIVE: dict[str, SandboxSession] = {}            # open sessions, so pushes can be captured before the socket closes
OBSERVERS: dict[str, set] = {}                   # session_id -> queues of read-only observer sockets (M-21 observer view)
OBSERVE_HZ = 10


async def observe(ws, hello: dict) -> None:
    """Read-only observer (M-21, DATA-11): a phone or second screen watches an open live-bench session. It receives
    state at 10 Hz and can change nothing: every message other than time_sync is refused. Over the LAN the same
    pairing as the headset applies (lan.py)."""
    from starlette.websockets import WebSocketDisconnect
    sid = hello.get("session_id")
    sess = LIVE.get(sid) if isinstance(sid, str) else (list(LIVE.values())[-1] if LIVE else None)
    if sess is None:
        await ws.send_json({"type": "error", "code": "no_session", "message": "No live bench session is open. Start one on the PC or in the headset; this page retries."})
        await ws.close()
        return
    q: asyncio.Queue = asyncio.Queue(maxsize=2)
    OBSERVERS.setdefault(sess.session_id, set()).add(q)
    await ws.send_json({"type": "observing", "session_id": sess.session_id, "robot_model_id": sess.robot_model_id,
                        "policies": [r.policy_id for r in sess.robots], "max_force_n": sess.max_force, "read_only": True,
                        "data_mode": "LIVE_SIMULATION", "snapshot_hz": OBSERVE_HZ})
    alive = True

    async def reader():
        nonlocal alive
        try:
            while alive:
                msg = json.loads(await ws.receive_text())
                if isinstance(msg, dict) and msg.get("type") == "time_sync":
                    await ws.send_json({"type": "time_sync", "t_client_ms": msg.get("t_client_ms"), "t_host_ms": round(time.monotonic() * 1000, 3)})
                else:
                    await ws.send_json({"type": "refused", "message": "this is a read-only observer view"})
        except (WebSocketDisconnect, RuntimeError, ValueError):
            alive = False
            if not q.full():
                q.put_nowait(None)                        # wake the sender so it can finish

    task = asyncio.create_task(reader())
    try:
        while alive:
            text = await q.get()
            if text is None:
                if sess.session_id not in LIVE:
                    await ws.send_json({"type": "ended", "session_id": sess.session_id})
                break
            await ws.send_text(text)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        alive = False
        task.cancel()
        OBSERVERS.get(sess.session_id, set()).discard(q)


def _to_observers(session_id: str, text: str | None) -> None:
    for q in list(OBSERVERS.get(session_id, ())):
        if q.full():
            try:
                q.get_nowait()                          # a slow phone gets the newest frame, never a backlog
            except asyncio.QueueEmpty:
                pass
        q.put_nowait(text)


async def run_socket(ws) -> None:
    """WebSocket protocol: client sends {"type":"start","policies":[...]} then inputs; server streams state."""
    from starlette.websockets import WebSocketDisconnect

    await ws.accept()
    hello = await ws.receive_json()
    if isinstance(hello, dict) and hello.get("type") == "observe":
        await observe(ws, hello)
        return
    from ..policies import upstream_ids
    known = set(upstream_ids())
    try:
        from ..policies import registry
        known |= {p["policy_id"] for p in registry()["policies"]}
    except Exception:
        pass
    policies = [p for p in hello.get("policies", ["velstand"]) if p in known][:2] or ["velstand"]
    loop = asyncio.get_running_loop()
    sess = await loop.run_in_executor(None, SandboxSession, policies)
    if hello.get("snapshot_hz") in SNAPSHOT_RATES_HZ:
        sess.snapshot_hz = int(hello["snapshot_hz"])
    LIVE[sess.session_id] = sess
    await ws.send_json({"type": "welcome", "session_id": sess.session_id, "policies": policies, "max_force_n": sess.max_force,
                        "control_dt_s": CONTROL_DT, "data_mode": "LIVE_SIMULATION", "snapshot_hz": sess.snapshot_hz,
                        "contact_mapping": mapping_ref(sess.mapping) if sess.mapping else None,
                        "contact_mapping_doc": sess.mapping, "model_variant": sess.model_variant})
    alive = True

    async def reader():
        nonlocal alive
        try:
            while alive:
                raw = await ws.receive_text()
                if len(raw) > 64_000:
                    await ws.send_json({"type": "error", "code": "too_large", "message": "message over 64 kB"})
                    continue
                try:
                    msg = json.loads(raw)
                except ValueError:
                    await ws.send_json({"type": "error", "code": "bad_json", "message": "not JSON"})
                    continue
                if not isinstance(msg, dict):
                    continue
                mt = msg.get("type")
                if mt == "time_sync":                 # NTP-style: answered immediately, outside the step loop
                    await ws.send_json({"type": "time_sync", "t_client_ms": msg.get("t_client_ms"), "t_host_ms": round(time.monotonic() * 1000, 3)})
                    continue
                if mt == "save":
                    await ws.send_json({"type": "saved", **sess.save()})
                    continue
                reply = sess.on_message(msg)
                if reply:
                    await ws.send_json(reply)
        except (WebSocketDisconnect, RuntimeError):
            alive = False

    task = asyncio.create_task(reader())
    next_t = time.perf_counter()
    try:
        while alive:
            every = max(1, round(1 / (sess.snapshot_hz * CONTROL_DT)))
            if not sess.paused:
                sess.step()
            obs_due = sess.session_id in OBSERVERS and OBSERVERS[sess.session_id] and sess.step_n % round(1 / (OBSERVE_HZ * CONTROL_DT)) == 0
            if sess.step_n % every == 0 or sess.paused or obs_due:
                text = json.dumps(sess.snapshot())
                if sess.step_n % every == 0 or sess.paused:
                    await ws.send_text(text)
                if obs_due:
                    _to_observers(sess.session_id, text)
            next_t += CONTROL_DT
            delay = next_t - time.perf_counter()
            if delay < 0:
                sess.overruns += 1
                next_t = time.perf_counter()
            await asyncio.sleep(max(0.0, delay))
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        alive = False
        task.cancel()
        if sess.capture is not None:                             # a recording in progress is kept up to the disconnect
            sess.capture_stop("disconnect")
        if sess.latch is not None and sess.xr["received"]:      # socket loss = estop for this participant (ADR-0004 §7)
            sess.on_message({"type": "estop", "reason": "client_disconnect"})
        if sess.capture_followups:
            sess.flush_capture_pushes(final=True)
        if sess.step_n > 0:
            sess.save()
        sess.loop.start_retrain("live session closed")
        LIVE.pop(sess.session_id, None)
        _to_observers(sess.session_id, None)                     # observers are told the session ended
        OBSERVERS.pop(sess.session_id, None)
