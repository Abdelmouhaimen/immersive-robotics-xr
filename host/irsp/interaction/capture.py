"""Opt-in motion capture (M-13, specs/dataset-recording, owner decision DEC-024).

Records, only between an explicit REC and STOP, the scopes the participant granted from the approved set: head pose,
hand joints, controller poses and buttons, and simulation events (plus the robot's state per control step). Video and
audio are not offered. Everything stays on this computer under runs/captures/<capture_id>/ until deleted.

Samples are the XR inputs the live bench already accepted (frame W, metres, quaternions w-x-y-z). Each keeps three
clocks: the headset's t_xr_ms, the host's receive time t_host_ns and the control step current at receipt. Gaps are kept
as gaps: a missing joint or pose is NaN in the data and False in the mask; nothing is interpolated.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import time
import zipfile

import numpy as np

from ..contracts import validate
from ..paths import RUNS
from ..sim.runtime import uuid7

NOTICE_VERSION = "capture-notice@1.0"
SCOPES_OFFERED = ("head_pose", "hand_joints", "controller_pose", "sim_events")      # DEC-024: no video, no audio
CAPTURES = RUNS / "captures"
MAX_SECONDS = 1800                                    # proof of concept: one recording holds at most 30 min in memory
SUBJECT_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")      # pseudonymous code; never a name or an email
STATUS_CODE = {"stable": 0, "disturbed": 1, "fallen": 2, "unstable_reset": 3}
RETARGETING = ("Raw human motion. Not robot actions. Using it to train a robot requires embodiment-specific retargeting "
               "that this dataset does not include.")


def _nan(n: int) -> list[float]:
    return [float("nan")] * n


def _vec(v, n: int) -> list[float]:
    return [float(x) for x in v] if v is not None else _nan(n)


class Capture:
    def __init__(self, session, scopes: list[str], subject_ref: str):
        self.s = session
        self.capture_id = uuid7()
        self.scopes = list(scopes)
        self.subject_ref = subject_ref
        self.granted_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.t0 = time.time()
        self.start_step = session.step_n
        self.journal_start = len(session.journal)
        self.device = None
        self.head: list = []
        self.hands: list = []
        self.ctrl: list = []
        self.state: list = []

    @property
    def seconds(self) -> float:
        return time.time() - self.t0

    # ---- inputs -----------------------------------------------------------------------------------------------
    def add_sample(self, s: dict, t_host_ns: int, step: int) -> None:
        self.device = self.device or s.get("source_device")
        t = (float(s["t_xr_ms"]), int(t_host_ns), int(step))
        if "head_pose" in self.scopes:
            h = s.get("head") or {}
            ok = h.get("tracking") == "tracked" and h.get("pose") is not None
            p = h.get("pose") or {}
            self.head.append((*t, _vec(p.get("position_m") if ok else None, 3), _vec(p.get("orientation_wxyz") if ok else None, 4), ok))
        if "hand_joints" in self.scopes:
            row = [*t]
            for side in ("left", "right"):
                si = s.get(side) or {}
                hd = si.get("hand") if si.get("mode") == "hand" else None
                tracked = bool(hd) and hd.get("tracking") == "tracked"
                jp = (hd or {}).get("joint_positions_m") or [None] * 25
                jo = (hd or {}).get("joint_orientations_wxyz") or [None] * 25
                jr = (hd or {}).get("joint_radii_m") or [None] * 25
                pos = [_vec(x if tracked else None, 3) for x in jp]
                ori = [_vec(x if tracked else None, 4) for x in jo]
                rad = [float(x) if (tracked and x is not None) else float("nan") for x in jr]
                mask = [tracked and x is not None for x in jp]
                row += [pos, ori, rad, mask, bool(tracked and (hd or {}).get("pinch"))]
            self.hands.append(row)
        if "controller_pose" in self.scopes:
            row = [*t]
            for side in ("left", "right"):
                si = s.get(side) or {}
                c = si.get("controller") if si.get("mode") == "controller" else None
                ok = bool(c) and c.get("tracking") in ("tracked", "emulated")
                g, a = (c or {}).get("grip"), (c or {}).get("aim")
                b = list((c or {}).get("buttons") or [])[:16]
                ax = list((c or {}).get("axes") or [])[:8]
                row += [_vec(g["position_m"] if ok and g else None, 3), _vec(g["orientation_wxyz"] if ok and g else None, 4),
                        _vec(a["position_m"] if ok and a else None, 3), _vec(a["orientation_wxyz"] if ok and a else None, 4),
                        [float(x) for x in b] + _nan(16 - len(b)) if ok else _nan(16),
                        [float(x) for x in ax] + _nan(8 - len(ax)) if ok else _nan(8), ok,
                        (c or {}).get("tracking", "none") == "emulated"]
            self.ctrl.append(row)

    def add_step(self, step: int) -> None:
        if "sim_events" not in self.scopes:
            return
        row = [int(step)]
        for r in self.s.robots:
            d = r.sim.data
            row += [[float(x) for x in d.xpos[r.duck.trunk]], [float(x) for x in d.xquat[r.duck.trunk]], STATUS_CODE.get(r.status, 9)]
        self.state.append(row)

    # ---- write ------------------------------------------------------------------------------------------------
    def stop(self, ended_by: str) -> dict:
        out = CAPTURES / self.capture_id
        out.mkdir(parents=True, exist_ok=False)
        streams, digests = [], {}

        def save_npz(name: str, **arrays) -> str:
            f = out / f"{name}.npz"
            np.savez_compressed(f, **arrays)
            digests[f.name] = "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest()
            return f.name

        def rate(t_ms: np.ndarray) -> float:
            return float((len(t_ms) - 1) / ((t_ms[-1] - t_ms[0]) / 1000)) if len(t_ms) > 1 and t_ms[-1] > t_ms[0] else 0.0

        ls = self.s.link_stats or {}
        nominal = float(ls.get("frame_rate_reported") or 72.0)
        sync = (f"Each pose sample carries the headset clock t_xr_ms, the host receive time t_host_ns and the control step "
                f"current at receipt (sim_step, 20 ms). Host-headset clock offset {ls.get('clock_offset_ms')} ms, uncertainty "
                f"±{ls.get('clock_uncertainty_ms')} ms (NTP-style time sync, last reported). Inputs act on the robot at the next step boundary.")
        times = lambda rows: (np.array([r[0] for r in rows], dtype=np.float64), np.array([r[1] for r in rows], dtype=np.int64),
                              np.array([r[2] for r in rows], dtype=np.int64))
        if self.head:
            tx, th, st = times(self.head)
            valid = np.array([r[5] for r in self.head], dtype=bool)
            f = save_npz("head_pose", t_xr_ms=tx, t_host_ns=th, sim_step=st, position_m=np.array([r[3] for r in self.head], dtype=np.float32),
                         orientation_wxyz=np.array([r[4] for r in self.head], dtype=np.float32))
            m = save_npz("head_pose.mask", valid=valid)
            streams.append({"name": "head-pose", "scope": "head_pose", "file": f, "digest": digests[f], "format": "npz (numpy), float32, frame W",
                            "sample_count": len(self.head), "nominal_rate_hz": nominal, "measured_rate_hz": round(rate(tx), 2), "time_base": "t_xr_ms",
                            "gap_mask": m, "missing_fraction": round(float(1 - valid.mean()), 4), "sync_note": sync})
        if self.hands:
            tx, th, st = times(self.hands)
            arr = {}
            masks = {}
            for k, side in enumerate(("left", "right")):
                o = 3 + 5 * k
                arr[f"{side}_joint_positions_m"] = np.array([r[o] for r in self.hands], dtype=np.float32)
                arr[f"{side}_joint_orientations_wxyz"] = np.array([r[o + 1] for r in self.hands], dtype=np.float32)
                arr[f"{side}_joint_radii_m"] = np.array([r[o + 2] for r in self.hands], dtype=np.float32)
                arr[f"{side}_pinch"] = np.array([r[o + 4] for r in self.hands], dtype=bool)
                masks[side] = np.array([r[o + 3] for r in self.hands], dtype=bool)
            f = save_npz("hand_joints", t_xr_ms=tx, t_host_ns=th, sim_step=st, **arr)
            m = save_npz("hand_joints.mask", **masks)
            any_valid = masks["left"].any(axis=1) | masks["right"].any(axis=1)
            streams.append({"name": "hand-joints", "scope": "hand_joints", "file": f, "digest": digests[f],
                            "format": "npz (numpy), float32, 25 joints in WebXR order per hand, frame W", "sample_count": len(self.hands),
                            "nominal_rate_hz": nominal, "measured_rate_hz": round(rate(tx), 2), "time_base": "t_xr_ms", "gap_mask": m,
                            "missing_fraction": round(float(1 - any_valid.mean()), 4),
                            "sync_note": sync + " missing_fraction = samples with no tracked joint on either hand; per-joint validity is in the mask."})
        if self.ctrl:
            tx, th, st = times(self.ctrl)
            arr, masks = {}, {}
            for k, side in enumerate(("left", "right")):
                o = 3 + 8 * k
                for j, key in enumerate(("grip_position_m", "grip_orientation_wxyz", "aim_position_m", "aim_orientation_wxyz", "buttons", "axes")):
                    arr[f"{side}_{key}"] = np.array([r[o + j] for r in self.ctrl], dtype=np.float32)
                masks[side] = np.array([r[o + 6] for r in self.ctrl], dtype=bool)
                arr[f"{side}_emulated_position"] = np.array([r[o + 7] for r in self.ctrl], dtype=bool)
            f = save_npz("controller_pose", t_xr_ms=tx, t_host_ns=th, sim_step=st, **arr)
            m = save_npz("controller_pose.mask", **masks)
            any_valid = masks["left"] | masks["right"]
            streams.append({"name": "controller-pose", "scope": "controller_pose", "file": f, "digest": digests[f],
                            "format": "npz (numpy), float32, grip and aim poses, xr-standard buttons (16) and axes (8), frame W",
                            "sample_count": len(self.ctrl), "nominal_rate_hz": nominal, "measured_rate_hz": round(rate(tx), 2),
                            "time_base": "t_xr_ms", "gap_mask": m, "missing_fraction": round(float(1 - any_valid.mean()), 4), "sync_note": sync})
        if "sim_events" in self.scopes:
            ev = self.s.journal[self.journal_start:]
            f = out / "sim_events.jsonl"
            f.write_text("".join(json.dumps(e, separators=(",", ":")) + "\n" for e in ev))
            digests[f.name] = "sha256:" + hashlib.sha256(f.read_bytes()).hexdigest()
            m = save_npz("sim_events.mask", valid=np.ones(len(ev), dtype=bool))
            streams.append({"name": "sim-events", "scope": "sim_events", "file": f.name, "digest": digests[f.name],
                            "format": "jsonl, the live-bench journal entries of the capture window (pushes, objects, resets, events)",
                            "sample_count": len(ev), "nominal_rate_hz": 0, "measured_rate_hz": 0, "time_base": "sim_step", "gap_mask": m,
                            "missing_fraction": 0.0, "sync_note": "Simulation time base: step k is at k x 0.02 s of session time."})
            if self.state:
                cols = {"sim_step": np.array([r[0] for r in self.state], dtype=np.int64)}
                for i in range(len(self.s.robots)):
                    cols[f"robot{i}_trunk_position_m"] = np.array([r[1 + 3 * i] for r in self.state], dtype=np.float32)
                    cols[f"robot{i}_trunk_orientation_wxyz"] = np.array([r[2 + 3 * i] for r in self.state], dtype=np.float32)
                    cols[f"robot{i}_status"] = np.array([r[3 + 3 * i] for r in self.state], dtype=np.int8)
                f2 = save_npz("robot_state", **cols)
                m2 = save_npz("robot_state.mask", valid=np.ones(len(self.state), dtype=bool))
                streams.append({"name": "robot-state", "scope": "sim_events", "file": f2, "digest": digests[f2],
                                "format": "npz (numpy): trunk pose and status per control step (status 0 stable, 1 disturbed, 2 knocked down, 3 unstable reset)",
                                "sample_count": len(self.state), "nominal_rate_hz": 50.0,
                                "measured_rate_hz": round(len(self.state) / max(self.seconds, 1e-9), 2), "time_base": "sim_step",
                                "gap_mask": m2, "missing_fraction": 0.0,
                                "sync_note": "One row per executed control step (50 Hz of simulation time; wall time can lag when the host falls behind)."})
        cal = [e for e in self.s.journal if e.get("type") == "calibration_changed"]
        before = [e for e in cal if e["step"] <= self.start_step][-1:]
        (out / "calibration.json").write_text(json.dumps(before + [e for e in cal if e["step"] > self.start_step], indent=1) + "\n")
        manifest = {
            "schema_version": "1.0.0", "capture_id": self.capture_id, "session_id": self.s.session_id, "run_ids": [],
            "created_at": self.granted_at,
            "consent": {"granted_at": self.granted_at, "scopes": self.scopes, "subject_ref": self.subject_ref, "notice_version": NOTICE_VERSION},
            "device": {"kind": "quest3" if self.device == "quest3" else "desktop_emulator",
                       "client": str(ls.get("user_agent") or "unknown")[:300]},
            "calibration": {"frame": "W", "interaction_scale": 1.0, "t_w_x_history": "calibration.json"},
            "streams": streams or [{"name": "empty", "scope": self.scopes[0], "file": "none", "format": "none", "sample_count": 0,
                                    "nominal_rate_hz": 0, "measured_rate_hz": 0, "time_base": "t_xr_ms", "gap_mask": "none"}],
            "retention": {"storage": "local_only", "delete_after": "manual"},
            "retargeting_notice": RETARGETING,
        }
        validate(manifest, "motion-capture-session")
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        (out / "capture_info.json").write_text(json.dumps({"ended_by": ended_by, "duration_s": round(self.seconds, 2), "session_id": self.s.session_id,
                                                           "start_step": self.start_step, "end_step": self.s.step_n,
                                                           "bytes": sum(f.stat().st_size for f in out.iterdir())}, indent=1) + "\n")
        return manifest


def check_request(scopes, subject_ref) -> str | None:
    if not isinstance(scopes, list) or not scopes:
        return "choose at least one thing to record"
    bad = [x for x in scopes if x not in SCOPES_OFFERED]
    if bad:
        return f"not offered in this build: {', '.join(map(str, bad))} (video and audio are not recorded)"
    if len(set(scopes)) != len(scopes):
        return "duplicate scope"
    if not isinstance(subject_ref, str) or not SUBJECT_RE.match(subject_ref):
        return "participant code: 1-32 letters, digits, - or _ (a code, not a name or an email)"
    return None


def list_captures() -> list[dict]:
    out = []
    for d in sorted(CAPTURES.glob("*/manifest.json"), reverse=True):
        m = json.loads(d.read_text())
        info = json.loads((d.parent / "capture_info.json").read_text()) if (d.parent / "capture_info.json").is_file() else {}
        out.append({"capture_id": m["capture_id"], "created_at": m["created_at"], "scopes": m["consent"]["scopes"],
                    "subject_ref": m["consent"]["subject_ref"], "device": m["device"]["kind"], "duration_s": info.get("duration_s"),
                    "bytes": info.get("bytes"), "streams": [{"name": s["name"], "samples": s["sample_count"], "missing_fraction": s.get("missing_fraction")}
                                                            for s in m["streams"]]})
        pf = d.parent / "pushes.json"
        if pf.is_file():
            ps = json.loads(pf.read_text())["pushes"]
            out[-1]["pushes"] = {"n": len(ps), "knocked_down": sum(1 for x in ps if x.get("outcome") == "knocked_down"),
                                 "pending": sum(1 for x in ps if x.get("outcome") not in ("knocked_down", "stayed_up")),
                                 "peak_est_n": max((x["peak_force_est_n"] for x in ps), default=None)}
        rf = d.parent / "retrain.json"
        if rf.is_file():
            out[-1]["retrain"] = json.loads(rf.read_text())
    return out


def write_pushes(capture_id: str, session_id: str, pushes: list[dict], bench: dict | None) -> None:
    """Derived files for "retrain on this recording" (2026-12-05): the pushes of the capture window (ESTIMATED contact
    forces, as on the push list) and the bench settings at its end. Written only when the sim_events scope was granted.
    Not streams of the manifest: they are re-derivable from sim_events.jsonl and the session file. Rewritten once the
    outcome of the last push is judged (2 s after it ends)."""
    d = capture_dir(capture_id)
    (d / "pushes.json").write_text(json.dumps({"session_id": session_id, "label": "ESTIMATED", "pushes": pushes}, separators=(",", ":")) + "\n")
    if bench is not None:
        (d / "bench.json").write_text(json.dumps(bench, indent=1) + "\n")


def mark_retrain(capture_id: str, info: dict) -> None:
    """Remember on the recording that retraining was requested from it (and which job), for the desktop list."""
    try:
        d = capture_dir(capture_id)
    except FileNotFoundError:
        return
    f = d / "retrain.json"
    cur = json.loads(f.read_text()) if f.is_file() else {}
    cur.update(info, updated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    f.write_text(json.dumps(cur, indent=1) + "\n")


def _dir(capture_id: str):
    d = (CAPTURES / capture_id).resolve()
    if d.parent != CAPTURES.resolve() or not (d / "manifest.json").is_file():
        raise FileNotFoundError(capture_id)
    return d


capture_dir = _dir


def export_zip(capture_id: str) -> bytes:
    d = _dir(capture_id)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(d.iterdir()):
            z.write(f, f"{capture_id}/{f.name}")
    return buf.getvalue()


def delete(capture_id: str) -> dict:
    d = _dir(capture_id)
    n = sum(1 for _ in d.iterdir())
    shutil.rmtree(d)
    return {"deleted": capture_id, "files": n}
