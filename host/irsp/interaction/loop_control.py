"""Talk -> scenario -> test -> retrain from the live bench (2026-12-05).

"test this" turns what is on the bench now into a validated scenario: the robot and policy, gravity, floor friction
and slope, the running motion plan (as command changes) or the current walking command, and the most recent push (as
its estimated force profile). It runs on 16 seeds as an ordinary evaluation job (run directories, replay check,
Wilson interval), on a few low-priority worker processes so the live bench keeps its 50 Hz; the live bench's overruns
while the test ran are reported with the result.

"retrain on this" takes the last test that knocked the robot down and queues the CPU retraining job (Microduck only;
the same job, 4-part gate and human promotion as the desktop Retrain view). Training takes most of an hour on this PC
and uses every core, so it does not start while the headset is in use: it starts when the headset leaves VR or the
live session closes. Nothing here promotes a policy.
"""
from __future__ import annotations

import time

from ..sim.runtime import uuid7
from .. import motion as M

TEST_SEEDS = 16
TEST_WORKERS = 3                 # of 14 cores on the development PC; the live bench needs one core in real time
RETRAIN_ITERATIONS, RETRAIN_ENVS = 40, 128     # the M-18 setting: 122,880 env steps, about 49 min on this PC
PUSH_RECENT_S = 120.0            # "this push" = a push recorded in the last two minutes of the session
TEST_WORDS = r"\b(test (it|this|that|the robot|now)|run (a |the )?test|evaluate (it|this|that)|how (often|many times) (does|will|would) it fall|try (it|this) (\d+|sixteen|many) times)\b"
RETRAIN_WORDS = r"\b(re-?train|train (it|the robot|the policy|on (this|that|it|these|the recordings?))|learn (from )?(this|that|it|these|the recordings?)|fix (it|this) with training)\b"
RECORDING_WORDS = r"\b(records?|recordings?|recorded|captures?|captured)\b"
RECORDING_AUTHOR = "live-bench/recording-retrain-1.0.0"


def bench_spec(sess, plan: dict | None = None, author_id: str = "live-bench/test-this-1.0.0") -> dict:
    """The bench settings now, without any push: policy, gravity, floor, slope and the motion plan (default: the running
    one) or the walking command. Returns {"spec", "parts", "notes", "t_end", "has_plan"}; the spec has no title yet."""
    from ..robots import registry
    from .env_control import G0
    R = registry.get(sess.robot_model_id)
    pol = sess.robots[0].policy_id
    env = sess.env.state
    notes = []
    spec = {"schema_version": "1.0.0", "scenario_id": f"live-{sess.session_id[-8:]}-{uuid7()[-6:]}", "title": "",
            "intent_text": "", "generated_by": {"author_kind": "captured_interaction", "author_id": author_id,
                                                 "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
            "robot": {"robot_model_id": R.ROBOT_ID, "policy_id": pol, "task": "walk"},
            "environment": {"ground": {"friction_mu": float(env["friction_mu"])}},
            "perturbations": [], "duration_s": 8.0,
            "randomization": {"initial_yaw_rad_range": [-3.1416, 3.1416]}, "outcome": {"stop_on_fall": False}}
    parts = []
    if abs(env["gravity_mps2"] - G0) > 1e-9:
        spec["environment"]["gravity_mps2"] = [0.0, 0.0, round(-env["gravity_mps2"], 4)]
        parts.append(f"gravity {env['gravity_mps2']:g} m/s²")
    if env["slope_pitch_rad"]:
        spec["environment"]["ground"]["slope_pitch_rad"] = env["slope_pitch_rad"]
    if env["slope_roll_rad"]:
        spec["environment"]["ground"]["slope_roll_rad"] = env["slope_roll_rad"]
    if env["slope_pitch_rad"] or env["slope_roll_rad"]:
        parts.append("slope")
    if abs(env["friction_mu"] - 1.0) > 1e-9:
        parts.append(f"floor friction {env['friction_mu']:g}")
    plan = plan if plan is not None else sess.motion.active
    plan = plan and {k: plan[k] for k in ("summary", "segments", "loops", "plan")}
    t_end = 0.0
    if plan:
        from ..authors import ROBOT_DEFAULTS
        walk = ROBOT_DEFAULTS.get(sess.robot_model_id, ROBOT_DEFAULTS["microduck"])[1]
        if M.followable(plan["plan"], plan["segments"]):      # one pass of the path, steered as on the bench
            cmd, changes, t_end = M.to_scenario_plan(plan["plan"], plan["segments"], False, walk)
            t_end = 0.5 + 3.0 * (t_end - 0.5)                # the policy walks at about 40 % of the commanded speed
        else:
            cmd, changes, t_end = M.to_scenario(plan["segments"], start_s=0.5)
        spec["robot"]["command"] = cmd
        spec["perturbations"] += changes
        spec["duration_s"] = round(min(90.0, max(8.0, t_end + 1.5)), 2)
        parts.append(plan["summary"] + (" (one cycle)" if plan["loops"] else ""))
    else:
        c = sess.command
        spec["robot"]["command"] = {"forward_mps": float(c[0]), "lateral_mps": float(c[1]), "yaw_rate_radps": float(c[2])}
        parts.append(f"walking command {c[0]:g} m/s, turn {c[2]:g} rad/s")
    if sess.objects is not None and sess.objects.listing():
        notes.append("objects on the bench are not carried into the test")
    return {"spec": spec, "parts": parts, "notes": notes, "t_end": t_end, "has_plan": bool(plan)}


def add_push(spec: dict, parts: list[str], push: dict, session_id: str, t_end: float, has_plan: bool, label: str) -> None:
    """Append one recorded push (its ESTIMATED force profile) to a bench spec, part-way through the motion plan."""
    from ..server.sandbox import CAPTURE_LEAD_S, capture_spec
    prof = capture_spec(session_id, push)["perturbations"][0]
    prof["start_s"] = max(CAPTURE_LEAD_S, round(min(t_end, 30.0) * 0.4, 2)) if has_plan else CAPTURE_LEAD_S
    spec["perturbations"].append(prof)
    spec["duration_s"] = round(max(spec["duration_s"], prof["start_s"] + len(prof["samples"]) * prof["sample_period_s"] + 4.0), 2)
    parts.append(label)


def net_impulse(push: dict) -> float:
    """Net horizontal impulse of a recorded push (N*s, ESTIMATED): what the retraining push range is sized from."""
    from ..server.sandbox import CONTROL_DT
    ix = sum(s_["force_world_n"][0] for s_ in push["samples"]) * CONTROL_DT
    iy = sum(s_["force_world_n"][1] for s_ in push["samples"]) * CONTROL_DT
    return (ix * ix + iy * iy) ** 0.5


def live_spec(sess, use_push: bool = True) -> tuple[dict, list[str]]:
    """The bench as it is now -> a ScenarioSpec (not yet validated) and notes on what was and was not carried over."""
    b = bench_spec(sess)
    spec, parts, notes = b["spec"], b["parts"], b["notes"]
    push = None
    if use_push and sess.pushes:
        p = sess.pushes[-1]
        from ..server.sandbox import CONTROL_DT
        if (sess.step_n - p.get("start_step", sess.step_n)) * CONTROL_DT <= PUSH_RECENT_S:
            push = p
    if push:
        add_push(spec, parts, push, sess.session_id, b["t_end"], b["has_plan"], f"your last push ({push['peak_force_est_n']:.1f} N peak, estimated)")
    elif use_push:
        notes.insert(0, "no recent push to include")
    spec["title"] = ("Live bench: " + ", ".join(parts))[:120]
    spec["intent_text"] = (f"Captured from live session {sess.session_id[:8]} when the user said 'test this': " + "; ".join(parts) + ".")[:2000]
    return spec, notes


def recording_target(bench: dict, pushes: list[dict], session_id: str, capture_id: str) -> tuple[dict | None, dict, str | None]:
    """A recording (its pushes and the bench at its end) -> the failure scenario to retrain on.

    Only pushes whose outcome is known count (judged 2 s after each push ends). The target is the push that knocked the
    robot down with the largest net horizontal impulse; the retraining push range is sized from it, so it covers every
    smaller recorded push. Returns (spec or None, stats, problem or None)."""
    import copy
    resolved = [p for p in pushes if p.get("outcome") in ("knocked_down", "stayed_up")]
    kd = [p for p in resolved if p["outcome"] == "knocked_down"]
    stats = {"pushes": len(pushes), "resolved": len(resolved), "knocked_down": len(kd), "pending": len(pushes) - len(resolved),
             "strongest_impulse_est_n_s": round(max((net_impulse(p) for p in pushes), default=0.0), 3)}
    if not pushes:
        return None, stats, "this recording has no pushes: push the robot while REC is on, then ask again"
    if not kd:
        wait = f" ({stats['pending']} still being judged: ask again in 2 s)" if stats["pending"] else ""
        return None, stats, f"none of the {len(resolved)} recorded pushes knocked the robot down{wait}: there is nothing for training to fix"
    target = max(kd, key=net_impulse)
    stats.update(target_push_id=target["push_id"], target_peak_est_n=target["peak_force_est_n"], target_impulse_est_n_s=round(net_impulse(target), 3))
    spec, parts = copy.deepcopy(bench["spec"]), list(bench["parts"])
    spec["scenario_id"] = f"rec-{capture_id[-8:]}-{target['push_id'][-6:]}"
    spec["generated_by"]["author_id"] = RECORDING_AUTHOR
    add_push(spec, parts, target, session_id, bench["t_end"], bench["has_plan"],
             f"strongest knock-down push ({target['peak_force_est_n']:.1f} N peak, estimated)")
    spec["title"] = (f"Recording {capture_id[:8]}: " + ", ".join(parts))[:120]
    spec["intent_text"] = (f"From recording {capture_id[:8]} of live session {session_id[:8]}: {len(kd)} of {len(resolved)} recorded pushes "
                           f"knocked the robot down on the live bench. This scenario re-applies the strongest of them "
                           f"({stats['target_impulse_est_n_s']:.2f} N*s net horizontal, estimated contact forces, open loop) with the bench "
                           f"settings at the end of the recording: " + "; ".join(bench["parts"]) + ".")[:2000]
    return spec, stats, None


def retrain_plan(spec: dict) -> tuple[list[str], str]:
    """Check a failure scenario can be retrained on now; returns (problems, short description of the training change)."""
    from ..training.retrain import available, overrides_for
    ok, detail = available()
    if not ok:
        return [detail], ""
    try:
        ov, _ = overrides_for(spec)
    except ValueError as e:
        return [str(e)], ""
    arg = {ov[i]: ov[i + 1] for i in range(0, len(ov) - 1, 2)}
    bits = []
    v = arg.get("--env.events.push-robot.params.velocity-range.x")
    if v:
        bits.append(f"pushes up to ±{v.strip('()').split(',')[1]} m/s")
    f = arg.get("--env.events.foot-friction.params.ranges")
    if f:
        bits.append(f"foot friction {f.strip('()').replace(',', '–')}")
    return [], "training randomises " + " and ".join(bits)


def capture_retrain_plan(capture_id: str) -> dict:
    """The desktop "Retrain on this recording" button: the saved recording -> the failure scenario and what training does."""
    import json
    from ..interaction.capture import capture_dir
    from ..scenario import ScenarioRejected, load_scenario
    d = capture_dir(capture_id)
    info = json.loads((d / "capture_info.json").read_text()) if (d / "capture_info.json").is_file() else {}
    if not (d / "pushes.json").is_file() or not (d / "bench.json").is_file():
        return {"problems": ["this recording holds no simulation events (recorded before 2026-12-05, or the scope was not granted)"], "stats": {}}
    pushes = json.loads((d / "pushes.json").read_text())["pushes"]
    bench = json.loads((d / "bench.json").read_text())
    if bench.get("robot_model_id", "microduck") != "microduck":
        return {"problems": ["retraining runs for the Microduck only on this PC (the G1 and Go2 need a GPU trainer)"], "stats": {}}
    spec, stats, problem = recording_target(bench, pushes, info.get("session_id") or bench.get("session_id", ""), capture_id)
    if problem:
        return {"problems": [problem], "stats": stats}
    try:
        spec = load_scenario(spec)
    except ScenarioRejected as e:
        return {"problems": [m["message"] for m in e.messages[:3]], "stats": stats}
    problems, training = retrain_plan(spec)
    return {"problems": problems, "stats": stats, "spec": spec, "training": training,
            "summary": recording_summary(capture_id, stats, training, bench["has_plan"])}


def recording_summary(capture_id: str, stats: dict, training: str, has_plan: bool) -> str:
    return (f"retrain on recording {capture_id[:8]}: {stats['knocked_down']} of {stats['resolved']} recorded pushes knocked it down "
            f"(forces estimated); {training}; {RETRAIN_ITERATIONS} iterations × {RETRAIN_ENVS} envs, about 50 min on this PC's CPU; "
            f"then the 4-part gate (your strongest push{' during the walk' if has_plan else ''}, normal walking, regression and "
            f"held-out suites); promotion stays your decision")


class LoopControl:
    def __init__(self, session):
        self.s = session
        self.proposals: dict[str, dict] = {}
        self.test: dict | None = None          # {"job_id", "spec", "overruns_at_start"}
        self.retrain: dict | None = None       # {"state": queued|running|done|error, "spec", "job_id"?}

    def _keep(self, p: dict) -> dict:
        self.proposals = dict(list(self.proposals.items())[-4:])
        self.proposals[p["proposal_id"]] = p
        return p

    def propose_test(self, text: str) -> dict:
        from ..scenario import ScenarioRejected, load_scenario
        spec, notes = live_spec(self.s)
        problems = []
        try:
            spec = load_scenario(spec)
        except ScenarioRejected as e:
            problems = [m["message"] for m in e.messages[:3]]
        p = self._keep({"proposal_id": uuid7(), "kind": "test", "text": text[:200], "status": "rejected" if problems else "valid",
                        "problems": problems, "spec": spec,
                        "summary": f"test on {TEST_SEEDS} seeds: {spec['title'].removeprefix('Live bench: ')}"
                                   + (f" · {'; '.join(notes)}" if notes else "") + f" · runs on {TEST_WORKERS} background cores"})
        return {"type": "test_proposal", **{k: v for k, v in p.items() if k != "spec"}}

    def propose_retrain(self, text: str) -> dict:
        import re
        recorded = self.s.capture is not None or self.s.last_capture is not None
        if re.search(RECORDING_WORDS, text.lower()) or (recorded and not self.test):
            return self._propose_retrain_recording(text)
        why = []
        res = self.test_result()
        if self.s.robot_model_id != "microduck":
            why.append("retraining runs for the Microduck only on this PC (the G1 and Go2 need a GPU trainer)")
        elif res is None or res.get("status") != "done":
            why.append("test it first: say \"test this\" and retrain once a test has knocked the robot down, or poke REC, push the "
                       "robot and say \"retrain on the recordings\"")
        elif res["knocked_down"] == 0:
            why.append(f"the last test had no knock-downs (0/{res['n']}): there is nothing for training to fix")
        spec = self.test["spec"] if self.test else None
        if not why:
            from ..training.retrain import available, overrides_for
            ok, detail = available()
            if not ok:
                why.append(detail)
            else:
                try:
                    _, mapping = overrides_for(spec)
                except ValueError as e:
                    why.append(str(e))
        if self.retrain and self.retrain["state"] in ("queued", "running"):
            why.append(f"a retraining job is already {self.retrain['state']}")
        summary = (f"retrain on \"{spec['title'][:60]}\" ({res['knocked_down']}/{res['n']} knocked down): {RETRAIN_ITERATIONS} iterations × "
                   f"{RETRAIN_ENVS} envs, about 50 min on this PC's CPU, then the 4-part gate; starts when you leave VR; "
                   "promotion stays your decision on the desktop") if not why else "retrain"
        p = self._keep({"proposal_id": uuid7(), "kind": "retrain", "text": text[:200], "status": "rejected" if why else "valid",
                        "problems": why, "spec": spec, "summary": summary})
        return {"type": "retrain_proposal", **{k: v for k, v in p.items() if k != "spec"}}

    def accept(self, proposal_id: str) -> dict:
        p = self.proposals.pop(str(proposal_id), None)
        if p is None:
            return {"type": "refused", "message": "unknown or expired proposal"}
        if p["status"] != "valid":
            return {"type": "refused", "message": "this proposal was rejected: " + "; ".join(p["problems"])}
        if p["kind"] == "test":
            from ..server.app import jobs
            job = jobs.submit(p["spec"], list(range(TEST_SEEDS)), True, workers=TEST_WORKERS, low_priority=True)
            self.test = {"job_id": job.job_id, "spec": p["spec"], "overruns_at_start": self.s.overruns}
            self.s.journal.append({"step": self.s.step_n, "type": "test_started", "job_id": job.job_id, "scenario_id": p["spec"]["scenario_id"]})
            self.s._event({"event": "test_started", "summary": p["summary"]})
            return {"type": "test_started", "job_id": job.job_id}
        cid = p.get("capture_id")
        saved = None
        if cid and self.s.capture is not None and self.s.capture.capture_id == cid:
            saved = self.s.capture_stop("retrain_request")             # the recording is saved before training is queued
        self.retrain = {"state": "queued", "spec": p["spec"], "test_job_id": self.test["job_id"] if self.test and not cid else None,
                        "capture_id": cid}
        self.s.journal.append({"step": self.s.step_n, "type": "retrain_queued", "scenario_id": p["spec"]["scenario_id"],
                               **({"capture_id": cid, "push_id": p["stats"]["target_push_id"]} if cid else {})})
        self.s._event({"event": "retrain_queued", "summary": p["summary"]})
        if cid:
            from .capture import mark_retrain
            mark_retrain(cid, {"state": "queued", "source": "headset", "scenario_id": p["spec"]["scenario_id"],
                               "spec_digest": p["spec"]["validation"]["spec_digest"], "stats": p["stats"]})
        return {"type": "retrain_queued", **({"capture_id": cid, "capture_saved": bool(saved)} if cid else {})}

    def _recording_source(self) -> dict | None:
        """The recording in progress, or this session's last saved one: its pushes (from the session, so outcomes judged
        after REC stopped count) and the bench settings (now, or as saved at its end)."""
        import json
        from .capture import capture_dir
        s = self.s
        if s.capture is not None:
            c = s.capture
            plan = s.motion.active or (s.motion.last if any(any(p.get("command", [0])) for p in s.pushes if p["start_step"] >= c.start_step) else None)
            return {"capture_id": c.capture_id, "active": True, "scopes": c.scopes,
                    "pushes": [p for p in s.pushes if p["start_step"] >= c.start_step], "bench": bench_spec(s, plan, RECORDING_AUTHOR)}
        lc = s.last_capture
        if lc is None:
            return None
        src = {"capture_id": lc["capture_id"], "active": False, "scopes": lc.get("scopes", []),
               "pushes": [p for p in s.pushes if lc["start_step"] <= p["start_step"] <= lc["end_step"]], "bench": None}
        try:
            src["bench"] = json.loads((capture_dir(lc["capture_id"]) / "bench.json").read_text())
        except (FileNotFoundError, OSError, ValueError):
            pass
        return src

    def _propose_retrain_recording(self, text: str) -> dict:
        from ..scenario import ScenarioRejected, load_scenario
        why, spec, stats, training = [], None, {}, ""
        src = self._recording_source()
        if self.s.robot_model_id != "microduck":
            why.append("retraining runs for the Microduck only on this PC (the G1 and Go2 need a GPU trainer)")
        elif src is None:
            why.append("nothing recorded yet: poke REC, push the robot, then say \"retrain on the recordings\"")
        elif "sim_events" not in src["scopes"] or src["bench"] is None:
            why.append("this recording did not include simulation events, so it holds no pushes to train on")
        else:
            spec, stats, problem = recording_target(src["bench"], src["pushes"], self.s.session_id, src["capture_id"])
            if problem:
                why.append(problem)
        if not why:
            try:
                spec = load_scenario(spec)
            except ScenarioRejected as e:
                why += [m["message"] for m in e.messages[:3]]
        if not why:
            problems, training = retrain_plan(spec)
            why += problems
        if self.retrain and self.retrain["state"] in ("queued", "running"):
            why.append(f"a retraining job is already {self.retrain['state']}")
        summary = "retrain on the recording"
        if not why:
            summary = recording_summary(src["capture_id"], stats, training, src["bench"]["has_plan"]) \
                + ("; accepting stops the recording and saves it" if src["active"] else "") + "; starts when you leave VR"
        p = self._keep({"proposal_id": uuid7(), "kind": "retrain", "text": text[:200], "status": "rejected" if why else "valid",
                        "problems": why, "spec": spec, "summary": summary, "stats": stats,
                        "capture_id": src["capture_id"] if src else None,
                        "short": (f"Retrain on this recording: {stats.get('knocked_down', 0)} of {stats.get('resolved', 0)} pushes knocked it down "
                                  "(forces estimated) · about 50 min, starts when you leave VR · a gate checks the result") if not why else None})
        return {"type": "retrain_proposal", **{k: v for k, v in p.items() if k != "spec"}}

    def start_retrain(self, why: str) -> dict | None:
        """Called when the headset leaves VR or the session closes (or from the desktop)."""
        if not self.retrain or self.retrain["state"] != "queued":
            return None
        from ..server.app import jobs
        if any(j.kind == "train" and j.status not in ("done", "error") for j in jobs.jobs.values()):
            return {"type": "refused", "message": "another retraining job is running; this one stays queued (Start now later)"}
        from ..server.jobs import train_job
        job = train_job(jobs, self.retrain["spec"], RETRAIN_ITERATIONS, RETRAIN_ENVS)
        self.retrain.update({"state": "running", "job_id": job.job_id, "started_because": why})
        if self.retrain.get("capture_id"):
            from .capture import mark_retrain
            mark_retrain(self.retrain["capture_id"], {"state": "running", "job_id": job.job_id, "started_because": why})
        return {"type": "retrain_started", "job_id": job.job_id}

    def test_result(self) -> dict | None:
        if not self.test:
            return None
        from ..evaluation.report import wilson
        from ..server.app import jobs
        j = jobs.jobs.get(self.test["job_id"])
        if j is None:
            return {"status": "error", "error": "job lost (server restarted)"}
        out = {"job_id": j.job_id, "status": j.status, "phase": j.phase, "done": j.done, "total": j.total, "title": self.test["spec"]["title"]}
        if j.status == "done":
            ms = j.manifests
            k = sum(1 for m in ms if m["outcome"]["fell"])
            lo, hi = wilson(k, len(ms))
            if self.test.get("overruns_at_end") is None:
                self.test["overruns_at_end"] = self.s.overruns
            out.update({"n": len(ms), "knocked_down": k, "ci": [round(lo, 3), round(hi, 3)],
                        "upright_at_end": sum(1 for m in ms if m["outcome"]["upright_at_end"]),
                        "replay_identical": sum(1 for m in ms if m["artifacts"].get("replay_verified") == "bitwise_match"),
                        "live_overruns_during_test": self.test["overruns_at_end"] - self.test["overruns_at_start"]})
        elif j.status == "error":
            out["error"] = j.error
        return out

    def retrain_status(self) -> dict | None:
        r = self.retrain
        if not r:
            return None
        out = {"state": r["state"], "from_recording": bool(r.get("capture_id"))}
        if r.get("job_id"):
            from ..server.app import jobs
            j = jobs.jobs.get(r["job_id"])
            if j is not None:
                out.update({"job_id": j.job_id, "status": j.status, "phase": j.phase})
                g = (j.result or {}).get("gate")
                if g is not None:
                    out["gate_passed"] = bool(g.get("passed"))
                if j.status in ("done", "error"):
                    r["state"] = j.status
        return out

    def snapshot(self) -> dict:
        return {"test": self.test_result(), "retrain": self.retrain_status()}

