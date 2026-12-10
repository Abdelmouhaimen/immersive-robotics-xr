"""M-19 spatial controls (specs/connectors): declarative bindings to declared driver actions, dry run, human arming,
rate limit, watchdog, global stop, audit log; refusals for undeclared actions, out-of-range mappings, devices."""
import json

import pytest

pytest.importorskip("mujoco")


@pytest.fixture
def sess(tmp_path, monkeypatch):
    from irsp.interaction import connectors
    from irsp.server import sandbox
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    monkeypatch.setattr(connectors, "AUDIT", tmp_path / "audit.jsonl")
    s = sandbox.SandboxSession(["velstand"])
    s.step()
    return sandbox, connectors, s


def test_panel_lifecycle_drives_validated_paths(sess):
    sandbox, connectors, s = sess
    v = s.on_message({"type": "panel_propose", "text": "a slider for walking speed and a button to push it from the left"})
    assert v["state"] == "proposed" and not v["problems"]
    cid = v["connector_id"]
    kinds = {c["action"]: c["input"] for c in v["controls"]}
    assert kinds == {"set_walk_speed": "spatial_slider", "push_left": "spatial_button"}
    assert s.on_message({"type": "panel_input", "connector_id": cid, "binding": 0, "value": 1.0})["type"] == "refused"   # not armed
    assert s.on_message({"type": "panel_arm", "connector_id": cid})["type"] == "refused"                                  # no dry run yet
    d = s.on_message({"type": "panel_dry_run", "connector_id": cid})
    assert d["state"] == "dry_run_passed" and d["dry_run"][0]["outputs"] == [-0.4, 0.4]
    assert s.on_message({"type": "panel_arm", "connector_id": cid})["type"] == "refused"                                  # prompt not confirmed
    assert d["prompt"].startswith("Allow this panel to control the simulated robot") and "walk speed, -0.4 to 0.4 m/s" in d["prompt"]
    a = s.on_message({"type": "panel_arm", "connector_id": cid, "confirm": "button", "prompt_digest": d["prompt_digest"]})
    assert a["state"] == "armed" and a["permission"]["granted_by"] == "human"
    i_walk = next(c["binding"] for c in v["controls"] if c["action"] == "set_walk_speed")
    i_push = next(c["binding"] for c in v["controls"] if c["action"] == "push_left")
    s.on_message({"type": "panel_input", "connector_id": cid, "binding": i_walk, "value": 0.75})
    assert s.command[0] == pytest.approx(0.2)
    s.on_message({"type": "panel_input", "connector_id": cid, "binding": i_push})
    assert s.pulses and s.pulses[0]["steps_left"] == 10
    s.on_message({"type": "estop", "reason": "user_button"})
    assert s.connectors.panels[cid]["doc"]["state"] == "disarmed" and s.command[0] == 0.0          # global stop: disarmed, at rest
    log = [json.loads(x) for x in connectors.AUDIT.read_text().splitlines()]
    assert [e["event"] for e in log][:6] == ["proposed", "dry_run", "permission_refused", "permission_granted", "armed", "action"]
    assert log[-1]["event"] in ("disarmed", "action") and all(e["schema"] == connectors.AUDIT_SCHEMA and e["binding_digest"] for e in log)
    for _ in range(20):
        s.step()
    rec = s.save()
    assert sandbox.replay_session(rec["session_id"])["identical"]


def test_refusals(sess):
    sandbox, connectors, s = sess
    doc = connectors.propose_from_text("gravity slider")
    bad = json.loads(json.dumps(doc))
    bad["bindings"][0]["action"]["mapping"]["output_range"] = [1.0, 40.0]
    assert "outside the action's 1.0-15.0" in connectors.check(bad)[0]
    bad = json.loads(json.dumps(doc)); bad["bindings"][0]["action"]["action_id"] = "launch_missiles"
    assert "not declared" in connectors.check(bad)[0]
    bad = json.loads(json.dumps(doc)); bad["target"]["kind"] = "external_device"
    assert "no installed driver" in connectors.check(bad)[0]
    bad["target"]["driver_id"] = "midi-out"
    assert "owner's approval" in connectors.check(bad)[0]
    bad["target"]["kind"] = "physical_robot"
    assert "physical robot actuation" in connectors.check(bad)[0]
    bad = json.loads(json.dumps(doc)); bad["bindings"][0]["action"]["code"] = "import os"
    assert connectors.check(bad)[0].startswith("schema")
    v = s.on_message({"type": "panel_propose", "doc": bad})
    assert v["problems"] and s.on_message({"type": "panel_dry_run", "connector_id": v["connector_id"]})["type"] == "refused"


def test_watchdog_returns_walk_to_rest(sess, monkeypatch):
    sandbox, connectors, s = sess
    v = s.on_message({"type": "panel_propose", "text": "walk speed slider"})
    cid = v["connector_id"]
    d = s.on_message({"type": "panel_dry_run", "connector_id": cid})
    s.on_message({"type": "panel_arm", "connector_id": cid, "confirm": "button", "prompt_digest": d["prompt_digest"]})
    s.on_message({"type": "panel_input", "connector_id": cid, "binding": 0, "value": 1.0})
    assert s.command[0] == pytest.approx(0.4)
    t = connectors.time.monotonic()
    monkeypatch.setattr(connectors.time, "monotonic", lambda: t + 5.0)
    s.step()
    assert s.command[0] == 0.0


def _arm(s, cid):
    d = s.on_message({"type": "panel_dry_run", "connector_id": cid})
    return s.on_message({"type": "panel_arm", "connector_id": cid, "confirm": "button", "prompt_digest": d["prompt_digest"]})


def test_simulated_instrument_receipts_and_safe_state(sess, monkeypatch):
    """M-20 against the MOCK instrument: sent vs confirmed, a failed check disarms, STOP leaves it silent and confirmed."""
    sandbox, connectors, s = sess
    from irsp.contracts import problems
    v = s.on_message({"type": "panel_propose", "text": "a little keyboard instrument to play notes"})
    cid = v["connector_id"]
    assert not v["problems"] and v["target"]["kind"] == "external_device" and v["mock"] and v["risk"]["class"] == "low"
    d = s.on_message({"type": "panel_dry_run", "connector_id": cid})
    assert d["device"]["notes_played"] == 0 and "SIMULATED instrument" in d["prompt"] and "Device risk: low" in d["prompt"]
    assert s.on_message({"type": "panel_arm", "connector_id": cid, "confirm": "button", "prompt_digest": "sha256:other"})["type"] == "refused"
    assert _arm(s, cid)["state"] == "armed"
    ctl = {c["action"]: c["binding"] for c in s.connectors.view(cid)["controls"]}
    r = s.on_message({"type": "panel_input", "connector_id": cid, "binding": ctl["play_e4"]})
    assert r["type"] == "device_ack" and r["confirmed"] and r["message"] == "sent and confirmed"
    view = s.connectors.view(cid)
    assert view["device"]["notes_played"] == 1 and view["device"]["events"][-1]["note"] == 64
    assert [x["result"] for x in view["verification"][-2:]] == ["pass", "pass"]
    assert not problems(s.connectors.panels[cid]["doc"], "generated-connector")          # still a valid document
    # a device that does not do what it acknowledged: the observation fails and the panel disarms
    dev = s.connectors.devices["virtual-instrument"]
    real_apply = dev.apply
    monkeypatch.setattr(dev, "apply", lambda a, spec, val: {"seq": 99, "action": a, "ack": True, "latency_s": 0.0})
    connectors.time.sleep(0.13)                                                           # past the 8 Hz rate limit
    r = s.on_message({"type": "panel_input", "connector_id": cid, "binding": ctl["play_c4"]})
    assert not r["confirmed"] and r["message"] == "sent, not confirmed"
    assert s.connectors.panels[cid]["doc"]["state"] == "disarmed"
    safe = [e for e in map(json.loads, connectors.AUDIT.read_text().splitlines()) if e["event"] == "safe_state"][-1]
    assert safe["confirmed"] is False                   # the faulty device ignored "all notes off" too
    monkeypatch.setattr(dev, "apply", real_apply)
    # re-armed, a note sounds, STOP: the safe state (all notes off) is sent and confirmed
    assert _arm(s, cid)["state"] == "armed"
    s.on_message({"type": "panel_input", "connector_id": cid, "binding": ctl["play_g4"]})
    assert 67 in dev.observe()["sounding"]
    s.on_message({"type": "estop", "reason": "user_button"})
    assert dev.observe()["sounding"] == [] and s.connectors.panels[cid]["doc"]["state"] == "disarmed"
    log = [json.loads(x) for x in connectors.AUDIT.read_text().splitlines()]
    assert log[-1]["event"] == "safe_state" and log[-1]["confirmed"] is True


def test_permission_expires(sess, monkeypatch):
    sandbox, connectors, s = sess
    cid = s.on_message({"type": "panel_propose", "text": "push left button"})["connector_id"]
    assert _arm(s, cid)["expires_in_s"] == connectors.PERMISSION_TTL_S
    t = connectors.time.monotonic()
    monkeypatch.setattr(connectors.time, "monotonic", lambda: t + connectors.PERMISSION_TTL_S + 1)
    assert s.on_message({"type": "panel_input", "connector_id": cid, "binding": 0})["type"] == "refused"
    assert s.connectors.panels[cid]["doc"]["state"] == "disarmed" and "permission" not in s.connectors.panels[cid]["doc"]


def _hand_sample(sid, seq, centre, gap_m, tracking="tracked"):
    """A right hand far from any object; thumb tip (joint 4) and index tip (joint 9) gap_m apart."""
    import numpy as np
    from test_objects import CAL
    c = np.asarray(centre, dtype=float)
    jp = [list(c) for _ in range(25)]
    jp[9] = list(c + np.array([gap_m, 0.0, 0.0]))
    pose = lambda p: {"position_m": [float(x) for x in p], "orientation_wxyz": [1.0, 0.0, 0.0, 0.0]}
    return {"schema_version": "1.0.0", "session_id": sid, "seq": seq, "t_xr_ms": 1000.0 + seq * 16.7, "calibration_id": CAL,
            "source_device": "desktop_emulator", "head": {"tracking": "tracked", "pose": pose([0.5, 0.0, 0.45])},
            "left": {"mode": "none"}, "consent": {"capture": False},
            "right": {"mode": "hand", "hand": {"tracking": tracking, "joint_positions_m": jp,
                                               "joint_orientations_wxyz": [[1.0, 0.0, 0.0, 0.0]] * 25, "pinch": gap_m < 0.02}}}


def test_pinch_binding_sets_object_mass_and_stops_when_hand_lost(sess):
    """AC-CNX-004A/B: a synthetic pinch of 0.5 sets the mass per the mapping and is recorded; a lost hand applies nothing."""
    sandbox, connectors, s = sess
    p = s.on_message({"type": "object_propose", "text": "a 100 g ball 25 cm to the right of the robot"})
    s.on_message({"type": "object_accept", "proposal_id": p["proposal_id"]})
    s.step()
    v = s.on_message({"type": "panel_propose", "text": "pinch my right hand to set the mass", "object_id": "ball"})
    assert not v["problems"] and [(c["input"], c["side"], c["action"]) for c in v["controls"]] == [("pinch", "right", "set_mass")]
    _arm(s, v["connector_id"])
    far = [0.0, -0.6, 0.5]
    s.on_message({"type": "xr_input", "sample": _hand_sample(s.session_id, 1, far, 0.05)})      # pinch closure 0.5
    s.step()
    mass = lambda: next(o for o in s.objects.listing() if o["object_id"] == "ball")["spec"]["mass_kg"]
    assert mass() == pytest.approx(0.005 + (0.3 - 0.005) * 0.5, abs=1e-4)
    log = [json.loads(x) for x in connectors.AUDIT.read_text().splitlines()]
    act = [e for e in log if e["event"] == "action"][-1]
    assert act["action"] == "set_mass" and act["binding"] == 0 and isinstance(act["sim_step"], int)
    connectors.time.sleep(0.6)                                                                    # past the 2 Hz object rate limit
    s.on_message({"type": "xr_input", "sample": _hand_sample(s.session_id, 2, far, 0.015, tracking="lost")})
    s.step()
    assert mass() == pytest.approx(0.1525, abs=1e-4)                                              # lost hand: nothing applied


def test_unbuilt_gestures_are_refused(sess):
    sandbox, connectors, s = sess
    doc = connectors.propose_from_text("push left button")
    for kind in ("head_pose", "voice_phrase", "swipe", "palm_pose"):
        bad = json.loads(json.dumps(doc)); bad["bindings"][0]["input"]["kind"] = kind
        assert "not built" in connectors.check(bad)[0]
    inst = connectors.propose_from_text("instrument")
    inst["bindings"][0]["input"]["kind"] = "pinch"
    assert "only the simulated robot or a simulated object" in connectors.check(inst)[0]
