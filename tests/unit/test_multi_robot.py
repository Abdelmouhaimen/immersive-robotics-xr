"""M-21 beyond the adapter: the tools around a test (authors, sizes, photo scenarios, suites, compare, promotion) use
the chosen robot's own limits and policies, and refuse to mix robots. Skipped for robots whose assets are not fetched."""
from __future__ import annotations

import json

import pytest

pytest.importorskip("mujoco")

from fastapi import HTTPException  # noqa: E402

from irsp.adversary.common import perturbation_size, scenario_size  # noqa: E402
from irsp.authors import author  # noqa: E402
from irsp.robots import registry  # noqa: E402
from irsp.scenario import validate_scenario  # noqa: E402

OTHERS = ["unitree_g1", "unitree_go2"]


def _need(rid):
    R = registry.get(rid)
    try:
        R.verify_assets()
        R.verify_policy(R.DEFAULT_POLICY)
    except (RuntimeError, FileNotFoundError, OSError) as e:
        pytest.skip(f"{rid} not fetched: {e}")
    return R


@pytest.mark.parametrize("rid", OTHERS)
def test_offline_author_drafts_for_the_chosen_robot(rid):
    R = _need(rid)
    out = author("push it hard from the left while it walks", rid)
    assert out["status"] == "valid", out
    spec = out["spec"]
    assert spec["robot"]["robot_model_id"] == rid and registry.robot_of_policy(spec["robot"]["policy_id"]) == rid
    pushes = [p for p in spec["perturbations"] if p["type"] == "force_pulse"]
    assert pushes and all(p["body"] == R.TRUNK for p in pushes)
    assert max(p["magnitude_n"] for p in pushes) > 15.0          # scaled to the robot, not the Microduck's 15 N ceiling


@pytest.mark.parametrize("rid", OTHERS)
def test_disturbance_size_is_relative_to_the_robots_limits(rid):
    R = _need(rid)
    b = R.robot_manifest()["bounds_profile"]
    p = {"type": "force_pulse", "magnitude_n": b["max_impulse_n_s"] / 0.2 / 2, "duration_s": 0.2}
    assert perturbation_size(p, b) == pytest.approx(0.5)
    assert perturbation_size({"type": "payload", "mass_kg": b["max_payload_kg"] / 4}, b) == pytest.approx(0.25)
    spec = author("push it from the right", rid)["spec"]
    assert 0.0 < scenario_size(spec) < 1.0
    # the Microduck scale is unchanged: 5 N for 0.2 s is a third of its 3 N*s
    assert perturbation_size({"type": "force_pulse", "magnitude_n": 5, "duration_s": 0.2}) == pytest.approx(1 / 3)


@pytest.mark.parametrize("rid", OTHERS)
def test_photo_reading_builds_a_scenario_for_the_robot(rid):
    from irsp.authors.places import reading_to_spec
    R = _need(rid)
    rd = {"is_a_place": True, "place": "office corridor", "surface": "vinyl", "friction_range": [0.5, 0.8], "friction_reason": "smooth floor",
          "slope_deg_range": [0, 0], "steps": {"count": 1, "riser_height_m_range": [0.15, 0.17], "going_up": True},
          "curb_height_m_range": [0, 0], "slippery_patches": [], "people_or_pets_nearby": True, "hazards": [], "scale_note": "", "confidence": "low"}
    spec, not_testable = reading_to_spec(rd, "sha256:" + "0" * 64, "test", rid)
    ok = validate_scenario(spec)
    assert ok["robot"]["robot_model_id"] == rid and ok["perturbations"][0]["body"] == R.TRUNK
    assert any("step" in x for x in not_testable)                  # a real stair stays refused, with this robot's height


@pytest.mark.parametrize("rid", OTHERS)
def test_compare_suites_and_promotion_refuse_mixed_robots(rid, tmp_path, monkeypatch):
    R = _need(rid)
    from irsp.server import app as A
    spec = author("push it from the right", rid)["spec"]
    with pytest.raises(HTTPException, match="another robot"):
        A.compare(A.CompareIn(spec=spec, baseline=R.DEFAULT_POLICY, candidate="velstand", seeds=2))
    with pytest.raises(HTTPException, match="another robot"):
        A.suites_run("nominal", A.SuiteRunIn(policies=[R.DEFAULT_POLICY]))
    import irsp.policies as P
    monkeypatch.setattr(P, "STORE", tmp_path)
    monkeypatch.setattr(P, "REG", tmp_path / "registry.json")
    with pytest.raises(ValueError, match="only Microduck"):
        P.promote(R.DEFAULT_POLICY, "human", "test")


def test_robot_info_lists_each_robots_own_policies():
    from irsp.server import app as A
    for rid in registry.MODULES:
        R = registry.get(rid)
        try:
            info = A.robot_info(rid)
        except HTTPException:
            continue                                                # not fetched
        assert info["default_policy"] in info["policies"] and info["trunk"] == R.TRUNK
        assert all(registry.robot_of_policy(p) == rid for p in info["policies"])
    assert json.dumps(A.robots_list())                              # serialisable


@pytest.mark.parametrize("rid", OTHERS)
def test_panels_use_the_robots_own_ranges(rid, tmp_path, monkeypatch):
    R = _need(rid)
    from irsp.interaction import connectors
    from irsp.server import sandbox
    monkeypatch.setattr(sandbox, "RUNS", tmp_path)
    monkeypatch.setattr(connectors, "AUDIT", tmp_path / "audit.jsonl")
    b = R.robot_manifest()["bounds_profile"]
    drv = connectors.drivers_for(rid)["sim-robot"]["actions"]
    assert drv["set_walk_speed"]["range"] == [-b["max_command"]["forward_mps"], b["max_command"]["forward_mps"]]
    assert drv["push_left"]["magnitude_n"] == pytest.approx(0.2 * b["max_external_force_n"])
    assert connectors.drivers_for("microduck")["sim-robot"]["actions"]["push_left"]["magnitude_n"] == 3.0
    s = sandbox.SandboxSession([R.DEFAULT_POLICY])
    p = s.on_message({"type": "panel_propose", "text": "walk speed and push left"})
    cid = p["connector_id"]
    assert not p["problems"], p["problems"]
    d = s.on_message({"type": "panel_dry_run", "connector_id": cid})
    s.on_message({"type": "panel_arm", "connector_id": cid, "confirm": "button", "prompt_digest": d["prompt_digest"]})
    push = next(c["binding"] for c in s.connectors.view(cid)["controls"] if c["action"] == "push_left")
    s.on_message({"type": "panel_input", "connector_id": cid, "binding": push})
    assert s.pulses and abs(float((s.pulses[0]["force"] ** 2).sum()) ** 0.5 - drv["push_left"]["magnitude_n"]) < 1e-6
    walk = next(c["binding"] for c in s.connectors.view(cid)["controls"] if c["action"] == "set_walk_speed")
    s.on_message({"type": "panel_input", "connector_id": cid, "binding": walk, "value": 1.0})
    assert s.command[0] == pytest.approx(b["max_command"]["forward_mps"])     # the robot's range, not the Microduck's 0.4
