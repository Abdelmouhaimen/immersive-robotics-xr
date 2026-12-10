"""2026-12-05 demo path: one sentence sets the floor and the walk; REC records pushes; "use these recordings to retrain"
proposes retraining on the strongest recorded push that knocked the robot down (queued until the headset leaves VR);
the desktop list shows the recording with a "Retrain on this recording" button. Pushes here are injected records with
the same fields as live ones (the contact model is tested elsewhere); nothing here runs training."""
from __future__ import annotations

import json
import time

import pytest

pytest.importorskip("mujoco")

SCOPES = ["head_pose", "hand_joints", "controller_pose", "sim_events"]


@pytest.fixture
def sess(tmp_path, monkeypatch):
    from irsp.interaction import capture as cap
    from irsp.server import sandbox
    import irsp.training.retrain as RT
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    monkeypatch.setattr(cap, "CAPTURES", tmp_path / "captures")
    monkeypatch.setattr(RT, "available", lambda: (True, ""))           # the optional training environment is not needed here
    s = sandbox.SandboxSession(["velstand"])
    for _ in range(3):
        s.step()
    return sandbox, cap, s


def _push(s, outcome: str, fy: float, n: int = 10) -> dict:
    from irsp.interaction.proxies import mapping_ref
    from irsp.sim.runtime import uuid7
    st = s.step_n
    p = {"push_id": uuid7(), "robot": 0, "policy_id": s.robots[0].policy_id, "proxy_id": "right-index-tip", "source": "hand",
         "start_step": st, "heading_rad": 0.0, "command": list(s.command), "knockdowns_before": 0,
         "samples": [{"step": st + k, "force_world_n": [0.0, fy, 0.0], "point_trunk_m": [0.0, 0.03, 0.0]} for k in range(n)],
         "end_step": st + n, "duration_s": n * 0.02, "peak_force_est_n": fy, "impulse_est_n_s": round(fy * n * 0.02, 4),
         "contact_mapping": mapping_ref(s.mapping), "label": "ESTIMATED", "outcome": outcome}
    s.pushes.append(p)
    return p


def _steps(s, n):
    for _ in range(n):
        s.step()


def test_one_sentence_sets_floor_and_walk(sess):
    _, _, s = sess
    r = s.on_message({"type": "say", "text": "walk in a circle of 50 centimetres on a slippery floor with friction 0.3"})
    assert r["type"] == "combo_proposal" and r["status"] == "valid", r
    assert "floor friction 0.3" in r["summary"] and "circle 0.5 m" in r["summary"]
    assert s.snapshot()["proposal"]["summary"] == r["summary"]           # what the headset panel shows
    assert s.on_message({"type": "proposal_accept"})["type"] == "combo_queued"
    _steps(s, 3)
    assert s.env.state["friction_mu"] == 0.3 and s.motion.active and s.motion.active["plan"]["kind"] == "circle"
    plain = s.on_message({"type": "say", "text": "walk in a circle of half a metre on a slippery floor"})      # no number needed
    assert plain["status"] == "valid" and "floor friction 0.3" in plain["summary"] and "circle 0.5 m" in plain["summary"]
    bad = s.on_message({"type": "say", "text": "walk in a circle of 20 centimetres radius at 0.3 metres per second on a slippery floor"})
    assert bad["status"] == "rejected" and any(p.startswith("walk:") for p in bad["problems"])      # one part rejected -> both


def test_retrain_on_the_recordings_from_the_headset(sess, monkeypatch):
    sandbox, cap, s = sess
    s.on_message({"type": "say", "text": "walk a 50 cm circle on a slippery floor with friction 0.3"})
    s.on_message({"type": "proposal_accept"})
    _steps(s, 5)
    assert s.on_message({"type": "capture_start", "scopes": SCOPES, "subject_ref": "p1"})["type"] == "capture_started"
    _steps(s, 5)
    _push(s, "stayed_up", 3.0)
    _steps(s, 5)
    strong = _push(s, "knocked_down", 9.0)
    _push(s, "knocked_down", 6.0)
    _steps(s, 2)
    snap = s.snapshot()["capture"]
    assert snap["recording"] and snap["pushes"] == 3 and snap["knocked_down"] == 2

    r = s.on_message({"type": "say", "text": "we can use these recordings to retrain"})
    assert r["type"] == "retrain_proposal" and r["status"] == "valid", r
    assert "2 of 3 recorded pushes knocked it down" in r["summary"] and "estimated" in r["summary"]
    assert "starts when you leave VR" in r["summary"] and "stops the recording" in r["summary"]
    assert s.snapshot()["proposal"]["summary"].startswith("Retrain on this recording: 2 of 3")
    spec = s.loop.proposals[r["proposal_id"]]["spec"]
    assert spec["environment"]["ground"]["friction_mu"] == 0.3 and "validation" in spec
    kinds = [p["type"] for p in spec["perturbations"]]
    assert "path_follow" in kinds and kinds.count("force_profile") == 1
    prof = [p for p in spec["perturbations"] if p["type"] == "force_profile"][0]
    assert prof["origin"]["source_event_id"] == strong["push_id"]                      # the strongest knock-down push
    assert spec["generated_by"]["author_id"] == "live-bench/recording-retrain-1.0.0"

    q = s.on_message({"type": "proposal_accept"})
    assert q["type"] == "retrain_queued" and q["capture_saved"] and s.capture is None
    cid = q["capture_id"]
    d = cap.capture_dir(cid)
    pj = json.loads((d / "pushes.json").read_text())
    assert pj["label"] == "ESTIMATED" and len(pj["pushes"]) == 3
    assert json.loads((d / "bench.json").read_text())["has_plan"] is True
    assert json.loads((d / "retrain.json").read_text())["state"] == "queued"
    listed = [c for c in cap.list_captures() if c["capture_id"] == cid][0]
    assert listed["pushes"]["n"] == 3 and listed["pushes"]["knocked_down"] == 2 and listed["retrain"]["state"] == "queued"
    assert any(e["type"] == "retrain_queued" and e.get("capture_id") == cid for e in s.journal)
    assert s.snapshot()["loop"]["retrain"] == {"state": "queued", "from_recording": True}

    from irsp.server.jobs import Job
    started = {}

    def fake_train_job(manager, spec_, iterations, envs):
        started.update(spec=spec_, it=iterations, envs=envs)
        return Job("train-1", "train", "t", spec_)
    import irsp.server.jobs as J
    import irsp.server.app as A

    class FakeJobs:
        jobs = {}
    monkeypatch.setattr(J, "train_job", fake_train_job)
    monkeypatch.setattr(A, "jobs", FakeJobs())
    assert s.on_message({"type": "xr_ended"})["type"] == "retrain_started"
    assert started["it"] == 40 and started["envs"] == 128 and started["spec"]["scenario_id"] == spec["scenario_id"]
    assert json.loads((d / "retrain.json").read_text())["job_id"] == "train-1"


def test_recording_retrain_refusals(sess):
    _, _, s = sess
    r = s.on_message({"type": "say", "text": "retrain on the recordings"})
    assert r["status"] == "rejected" and "nothing recorded yet" in r["problems"][0]
    s.on_message({"type": "capture_start", "scopes": ["head_pose"], "subject_ref": "p1"})
    _steps(s, 2)
    _push(s, "knocked_down", 9.0)
    r = s.on_message({"type": "say", "text": "use these recordings to retrain"})
    assert r["status"] == "rejected" and "simulation events" in r["problems"][0]
    _steps(s, 2)
    s.on_message({"type": "capture_stop"})
    _steps(s, 2)
    s.on_message({"type": "capture_start", "scopes": SCOPES, "subject_ref": "p1"})
    _steps(s, 2)
    _push(s, "stayed_up", 2.0)
    p = _push(s, "pending", 4.0)
    r = s.on_message({"type": "say", "text": "use these recordings to retrain"})
    assert r["status"] == "rejected" and "none of the 1 recorded pushes knocked the robot down" in r["problems"][0]
    assert "still being judged" in r["problems"][0]
    assert s.on_message({"type": "proposal_accept"})["type"] == "refused"
    # saved with a push still being judged: pushes.json is rewritten once its outcome is known
    s.on_message({"type": "capture_stop"})
    cid = s.last_capture["capture_id"]
    from irsp.interaction import capture as cap
    assert [x["outcome"] for x in json.loads((cap.capture_dir(cid) / "pushes.json").read_text())["pushes"]] == ["stayed_up", "pending"]
    p["outcome"] = "knocked_down"
    s.step()
    assert [x["outcome"] for x in json.loads((cap.capture_dir(cid) / "pushes.json").read_text())["pushes"]] == ["stayed_up", "knocked_down"]
    assert not s.capture_followups
    r = s.on_message({"type": "say", "text": "retrain on the recording"})            # after REC stopped: the saved one
    assert r["status"] == "valid" and r["capture_id"] == cid, r


def test_desktop_retrain_button_endpoint(sess, monkeypatch):
    sandbox, cap, s = sess
    from fastapi.testclient import TestClient
    import irsp.server.app as A
    import irsp.server.jobs as J
    s.on_message({"type": "capture_start", "scopes": SCOPES, "subject_ref": "p1"})
    _steps(s, 2)
    _push(s, "knocked_down", 8.0)
    s.on_message({"type": "capture_stop"})
    cid = s.last_capture["capture_id"]
    c = TestClient(A.app)
    pv = c.get(f"/api/captures/{cid}/retrain").json()
    assert pv["problems"] == [] and pv["title"].startswith(f"Recording {cid[:8]}") and "1 of 1" in pv["summary"]
    started = []

    def fake_train_job(manager, spec_, iterations, envs):
        started.append((spec_["scenario_id"], iterations, envs))
        j = J.Job("train-2", "train", "t", spec_)
        manager.jobs[j.job_id] = j
        return j
    monkeypatch.setattr(J, "train_job", fake_train_job)
    monkeypatch.setitem(sandbox.LIVE, s.session_id, s)
    s.xr.update(source_device="quest3", last_rx_s=time.time())
    r = c.post(f"/api/captures/{cid}/retrain")
    assert r.status_code == 409 and "VR" in r.json()["detail"] and not started          # not while the headset is in VR
    s.xr["last_rx_s"] = time.time() - 10
    r = c.post(f"/api/captures/{cid}/retrain")
    assert r.status_code == 200 and started == [(pv["scenario_id"], 40, 128)]
    listed = [x for x in c.get("/api/captures").json()["captures"] if x["capture_id"] == cid][0]
    assert listed["retrain"]["job_id"] == "train-2" and listed["retrain"]["source"] == "desktop"
    assert c.post(f"/api/captures/{cid}/retrain").status_code == 409                    # one retraining at a time
    A.jobs.jobs.pop("train-2", None)
    none = cap.capture_dir(cid).parent / "nope"
    assert c.get(f"/api/captures/{none.name}/retrain").status_code == 404
