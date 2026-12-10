"""2026-12-05: motion plans by voice or text (live bench and authored scenarios), "test this" and "retrain on this" from
the live bench, and sticks. Plans are rejected (never clamped) when outside the robot's limits; a live plan is
journalled as ordinary commands and replays bit for bit; the walked path is measured, not assumed."""
import math

import pytest

pytest.importorskip("mujoco")

from irsp import motion as M  # noqa: E402

MC = {"forward_mps": 0.4, "lateral_mps": 0.3, "yaw_rate_radps": 1.0}      # the Microduck's command limits


def test_circle_compiles_to_the_turn_rate_of_the_stated_size():
    p = M.propose("make the robot moves in a circle of 1 diameter", MC, 0.2)
    assert p["status"] == "valid" and p["loops"]
    vx, vy, wz = p["segments"][0]["command"]
    assert vx == pytest.approx(0.2) and vy == 0 and wz == pytest.approx(0.4)             # 2v/d
    assert p["segments"][0]["duration_s"] == pytest.approx(math.pi * 1.0 / 0.2, abs=1e-3)
    assert any("taken as metres" in n for n in p["notes"])                               # the missing unit is stated
    cw = M.propose("walk a 1 m circle clockwise", MC, 0.2)
    assert cw["segments"][0]["command"][2] < 0


def test_out_of_range_is_rejected_with_the_reason_never_clamped():
    p = M.propose("circle radius 20 cm at 0.3 m/s", MC, 0.2)
    assert p["status"] == "rejected" and "1.50 rad/s" in p["problems"][0] and "at most 0.20 m/s" in p["problems"][0]
    assert M.propose("walk in a circle of 50 diameter", MC, 0.2)["status"] == "rejected"
    assert M.propose("walk forward at 2 m/s", MC, 0.2)["status"] == "rejected"
    tight = M.propose("a circle of 5 cm diameter", MC, 0.2)                              # no speed stated: lowered to fit, or refused
    assert tight["status"] == "valid" and tight["segments"][0]["command"][2] <= MC["yaw_rate_radps"] + 1e-9 or tight["status"] == "rejected"


def test_other_motions():
    t = M.propose("turn 90 degrees right", MC, 0.2)
    assert t["status"] == "valid" and not t["loops"] and t["segments"][0]["command"][2] == pytest.approx(-0.5)
    assert t["segments"][0]["duration_s"] == pytest.approx(math.pi / 2 / 0.5, abs=1e-3)
    sq = M.propose("a square of 50 cm", MC, 0.2)
    assert sq["status"] == "valid" and len(sq["segments"]) == 8
    assert M.propose("walk forward 1 m", MC, 0.2)["segments"] == [{"command": [0.2, 0.0, 0.0], "duration_s": 5.0}]
    assert M.propose("stand still", MC, 0.2)["plan"]["kind"] == "stop"
    assert M.propose("walk in a circle twice", MC, 0.2)["segments"].__len__() == 2
    assert not M.is_motion_text("a stick in my right hand") and not M.is_motion_text("moon gravity")
    assert M.propose("os.system('rm -rf /')", MC, 0.2)["status"] == "rejected"


def test_fit_circle_and_ideal_path():
    pts = [(0.3 + 0.5 * math.cos(a / 20), -0.1 + 0.5 * math.sin(a / 20)) for a in range(100)]
    cx, cy, r = M.fit_circle(pts)
    assert (cx, cy, r) == pytest.approx((0.3, -0.1, 0.5), abs=1e-6)
    segs = M.propose("walk a 1 m circle", MC, 0.2)["segments"]
    path = M.path(segs, 0.0, 0.0, 0.0)
    assert math.dist(path[0], path[-1]) < 0.02 and max(abs(q[1]) for q in path) == pytest.approx(1.0, abs=0.02)


def test_scenario_author_compiles_motion():
    from irsp.authors import _apply_motion, _template_draft, draft_to_spec
    from irsp.scenario import validate_scenario
    text = "walk in a circle of 1 m diameter and push it from the left with 3 N"
    d = _template_draft(text)
    spec = draft_to_spec(d, text, "template", None)
    assert _apply_motion(spec, d, "microduck") == []
    v = validate_scenario(spec)
    pf = [p for p in v["perturbations"] if p["type"] == "path_follow"]       # closed loop, as on the live bench
    assert len(pf) == 1 and pf[0]["kind"] == "circle" and pf[0]["segments"][0]["command"][2] == pytest.approx(0.4)
    assert pf[0]["follower"] == "pure-pursuit@1.0.0" and any(p["type"] == "force_pulse" for p in v["perturbations"])
    d2 = _template_draft("step to the left 30 cm")                                # not followable: open-loop commands ending standing
    sp2 = draft_to_spec(d2, "step to the left 30 cm", "template", None)
    assert _apply_motion(sp2, d2, "microduck") == []
    cc = [p for p in validate_scenario(sp2)["perturbations"] if p["type"] == "command_change"]
    assert cc[0]["command"]["lateral_mps"] > 0 and cc[-1]["command"] == {"forward_mps": 0.0, "lateral_mps": 0.0, "yaw_rate_radps": 0.0}
    text = "circle radius 20 cm at 0.3 m/s"
    d = _template_draft(text)
    probs = _apply_motion(draft_to_spec(d, text, "template", None), d, "microduck")
    assert probs and probs[0]["code"] == "motion_out_of_bounds"
    d = _template_draft("push it hard from the left while it walks")            # "while it walks" is not a path
    assert d["motion"]["kind"] == "none"


def _session(tmp_path, monkeypatch):
    from irsp.server import sandbox
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    return sandbox, sandbox.SandboxSession(["velstand"])


def test_live_motion_plan_runs_is_measured_and_replays(tmp_path, monkeypatch):
    sandbox, s = _session(tmp_path, monkeypatch)
    for _ in range(25):
        s.step()
    p = s.on_message({"type": "say", "text": "walk in a circle of 0.6 m diameter"})
    assert p["type"] == "motion_proposal" and p["status"] == "valid" and s.snapshot()["proposal"]["kind"] == "motion"
    assert s.command == (0.0, 0.0, 0.0)                                       # sessions start standing; nothing changes before ACCEPT
    pos0 = s.robots[0].sim.data.xpos[s.robots[0].duck.trunk].copy()
    assert abs(pos0[0]) < 0.05 and abs(pos0[1]) < 0.05                       # ... so it has not walked off
    assert s.on_message({"type": "proposal_accept"})["type"] == "motion_queued"
    s.step()
    assert s.command[0] > 0 and s.command[2] > 0                              # the path follower steers left onto the circle
    snap = s.snapshot()
    assert snap["motion"]["active"] and len(snap["motion"]["path_m"]) > 10    # the path goes out with the first snapshot
    assert "path_m" not in s.snapshot()["motion"]                             # ... then about once a second
    for _ in range(300):
        s.step()
    early = s.snapshot()["motion"]["measured"]
    assert early["laps"] == 1 and "of the first lap" in early["text"]       # laps count the angle really turned, not the clock
    while abs(s.motion.active["turned"]) < 1.6 * math.pi and s.step_n < 6000:
        s.step()
    meas = s.snapshot()["motion"]["measured"]
    assert "measured" in meas["text"] and meas.get("diameter_m") and 0.3 < meas["diameter_m"] < 1.2
    assert meas["speed_mps"] < 0.2 and "commanded 0.20" in meas["text"]       # the policy walks slower than commanded: shown
    assert meas["off_path_m"] < 0.08 and "from the path" in meas["text"]      # closed loop: it stays on the drawn path
    assert next(e for e in s.journal if e["type"] == "motion_started")["follower"] == "pure-pursuit@1.0.0"
    s.on_message({"type": "command", "forward_mps": 0.1, "yaw_rate_radps": 0.0})   # the thumbstick ends the plan
    s.step()
    assert not s.snapshot()["motion"]["active"] and s.command == (0.1, 0.0, 0.0)
    assert any(e["type"] == "command" and e.get("source") == "motion" for e in s.journal)
    rec = s.save()
    assert sandbox.replay_session(rec["session_id"])["identical"]


def test_finite_plan_stops_and_estop_cancels(tmp_path, monkeypatch):
    sandbox, s = _session(tmp_path, monkeypatch)
    for _ in range(25):
        s.step()
    h0 = s.robots[0].duck.heading()
    s.on_message({"type": "say", "text": "turn 30 degrees left"})
    s.on_message({"type": "proposal_accept"})
    for _ in range(500):
        s.step()
        if not s.motion.active:
            break
    assert s.command == (0.0, 0.0, 0.0) and not s.snapshot()["motion"]["active"]
    turned = math.degrees(math.atan2(math.sin(s.robots[0].duck.heading() - h0), math.cos(s.robots[0].duck.heading() - h0)))
    assert 22 < turned < 38                                                   # heading control, measured on the robot
    s.on_message({"type": "say", "text": "spin right"})
    s.on_message({"type": "proposal_accept"})
    s.step()
    assert s.command[2] < 0
    s.on_message({"type": "estop"})
    assert s.command == (0.0, 0.0, 0.0) and not s.snapshot()["motion"]["active"]


def test_test_this_builds_a_valid_scenario_from_the_bench(tmp_path, monkeypatch):
    sandbox, s = _session(tmp_path, monkeypatch)
    s.on_message({"type": "say", "text": "make the floor slippery"})
    s.on_message({"type": "proposal_accept"})
    s.on_message({"type": "say", "text": "walk in a circle of 1 m diameter"})
    s.on_message({"type": "proposal_accept"})
    for _ in range(5):
        s.step()
    t = s.on_message({"type": "say", "text": "test this"})
    assert t["type"] == "test_proposal" and t["status"] == "valid", t
    spec = s.loop.proposals[t["proposal_id"]]["spec"]
    assert spec["environment"]["ground"]["friction_mu"] == 0.3 and "validation" in spec
    pf = [p for p in spec["perturbations"] if p["type"] == "path_follow"]
    assert pf and pf[0]["kind"] == "circle" and pf[0]["loops"] is False       # one pass of the path, steered
    submitted = {}

    class FakeJobs:
        jobs = {}

        def submit(self, spec, seeds, replay_check, workers=None, low_priority=False):
            submitted.update(spec=spec, seeds=seeds, workers=workers, low=low_priority)
            from irsp.server.jobs import Job
            j = Job("job-1", "eval", spec["title"], spec)
            self.jobs[j.job_id] = j
            return j
    import irsp.server.app as A
    monkeypatch.setattr(A, "jobs", FakeJobs())
    assert s.on_message({"type": "proposal_accept"})["type"] == "test_started"
    assert submitted["seeds"] == list(range(16)) and submitted["workers"] == 3 and submitted["low"]
    assert s.snapshot()["loop"]["test"]["status"] == "queued"


def test_retrain_needs_a_failing_test_first(tmp_path, monkeypatch):
    sandbox, s = _session(tmp_path, monkeypatch)
    r = s.on_message({"type": "say", "text": "retrain on this"})
    assert r["type"] == "retrain_proposal" and r["status"] == "rejected" and "test it first" in r["problems"][0]
    assert s.on_message({"type": "proposal_accept"})["type"] == "refused"


def test_retrain_maps_a_captured_push_profile():
    from irsp.training.retrain import overrides_for
    spec = {"environment": {"ground": {"friction_mu": 1.0}},
            "perturbations": [{"type": "force_profile", "sample_period_s": 0.02, "samples": [{"force_n": [0.0, 6.0, 0.0]}] * 10}]}
    ov, why = overrides_for(spec)
    assert "pushes" in why and any("velocity-range" in o for o in ov)


def test_sticks():
    from irsp.authors.objects import propose
    from irsp.interaction.objects import check_object
    robot = {"position_m": [0.0, 0.0, 0.15], "heading_rad": 0.0}
    o = propose("a stick in front of the robot", [], robot)["object"]
    assert o["shape"] == "capsule" and o["size_m"] == [0.01, 0.15] and check_object(o) == []
    q = o["placement"]["pose"]["orientation_wxyz"]
    assert q[0] == pytest.approx(math.sqrt(0.5)) and o["placement"]["pose"]["position_m"][2] == pytest.approx(0.012)   # lying down
    assert check_object(propose("a 40 cm stick", [], robot)["object"]) == []
    assert any("outside" in w for w in check_object(propose("a 60 cm stick", [], robot)["object"]))   # refused, not cut down


def test_path_follow_scenario_runs_deterministically_and_stays_on_the_path():
    from irsp.authors import _apply_motion, _template_draft, draft_to_spec
    from irsp.scenario import compile_plan, validate_scenario
    from irsp.sim.runtime import run_trial
    text = "walk forward 1 m"
    d = _template_draft(text)
    sp = draft_to_spec(d, text, "template", None)
    assert _apply_motion(sp, d, "microduck") == []
    v = validate_scenario(sp)
    a = run_trial(compile_plan(v, 3), record_trace=False)
    b = run_trial(compile_plan(v, 3), record_trace=False)
    assert a.final_state_digest == b.final_state_digest
    end = next(e for e in a.journal if e["type"] == "perturbation_end" and e.get("kind") == "path_follow")
    assert end["reason"] == "arrived" and end["off_path_max_m"] < 0.05
    bad = dict(v, perturbations=[dict(v["perturbations"][0], segments=[{"command": [0.9, 0.0, 0.0], "duration_s": 2.0}])])
    from irsp.scenario import ScenarioRejected
    with pytest.raises(ScenarioRejected):
        validate_scenario(bad)
