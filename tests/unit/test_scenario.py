"""REQ-SCN / REQ-PHY-013: validation layers, reject-not-clamp, digests, seeded plans."""
import copy, json
from pathlib import Path
import pytest
from irsp.scenario import ScenarioRejected, compile_plan, load_scenario, spec_digest

EX = Path(__file__).resolve().parents[2] / "scenarios" / "examples"
def doc(name): return json.loads((EX / f"{name}.json").read_text())

@pytest.mark.parametrize("name", sorted(p.stem for p in EX.glob("*.json")))
def test_examples_validate(name):
    s = load_scenario(doc(name))
    assert s["validation"]["status"] == "valid" and s["validation"]["spec_digest"].startswith("sha256:")

def test_absurd_force_rejected_with_limit_not_clamped():
    d = doc("side-push"); d["perturbations"][0]["magnitude_n"] = 500.0
    with pytest.raises(ScenarioRejected) as e:
        load_scenario(d)
    m = [x for x in e.value.messages if x["path"] == "/perturbations/0/magnitude_n"][0]
    assert m["limit"] == 15.0 and m["value"] == 500.0
    assert d["perturbations"][0]["magnitude_n"] == 500.0          # input untouched, nothing clamped

def test_unknown_field_and_code_like_content_rejected_at_schema_layer():
    d = doc("nominal-walk"); d["script"] = "import os; os.system('rm -rf /')"
    with pytest.raises(ScenarioRejected) as e:
        load_scenario(d)
    assert all(x["code"] == "schema" for x in e.value.messages)

def test_author_supplied_validation_is_discarded():
    d = doc("nominal-walk"); d["validation"] = {"status": "valid", "compiler_version": "fake", "bounds_profile_digest": "sha256:" + "0"*64, "spec_digest": "sha256:" + "1"*64}
    s = load_scenario(d)
    assert s["validation"]["compiler_version"] != "fake" and s["validation"]["spec_digest"] != "sha256:" + "1"*64

def test_digest_ignores_key_order_and_validation_block():
    a = doc("side-push"); b = json.loads(json.dumps(a, sort_keys=True))
    assert spec_digest(a) == spec_digest(b) == load_scenario(a)["validation"]["spec_digest"]

def test_unsupported_features_are_refused_honestly():
    d = doc("nominal-walk"); d["environment"]["objects"] = [{"id": "ball", "shape": "sphere", "size_m": [0.03], "mass_kg": 0.05, "placement": {"kind": "in_hand", "side": "right"}}]
    with pytest.raises(ScenarioRejected, match="in-hand objects need the live bench"):
        load_scenario(d)


def test_scripted_objects_drop_journal_and_bounds():
    """M-09 in batch runs: a world-placed ball dropped on the robot is simulated, its contact is journalled with the
    solver force, the run is deterministic; an overweight object is rejected, not clamped."""
    from irsp.sim.runtime import run_trial
    d = doc("nominal-walk"); d["duration_s"] = 2.0
    d["environment"]["objects"] = [{"id": "ball", "shape": "sphere", "size_m": [0.04], "mass_kg": 0.3,
                                    "placement": {"kind": "world", "pose": {"position_m": [0.0, 0.0, 0.6], "orientation_wxyz": [1, 0, 0, 0]}}}]
    d.get("randomization", {}).pop("initial_yaw_rad_range", None)
    s = load_scenario(d)
    a, b = run_trial(compile_plan(s, 1)), run_trial(compile_plan(s, 1))
    assert a.final_state_digest == b.final_state_digest
    end = [e for e in a.journal if e["type"] == "object_contact_end"]
    assert end and end[0]["object_id"] == "ball" and end[0]["peak_force_n"] > 1.0 and end[0]["method"] == "solver_contact_force"
    assert any(n == "sobj:ball" for n in a.body_names)
    d["environment"]["objects"][0]["mass_kg"] = 3.0
    with pytest.raises(ScenarioRejected, match="mass_kg = 3.0 is outside"):
        load_scenario(d)

def test_too_many_pushes():
    d = doc("side-push"); p = d["perturbations"][0]
    d["perturbations"] = [dict(p, id=f"p{i}", magnitude_n=1.0) for i in range(3)]
    with pytest.raises(ScenarioRejected, match="at most 2 pushes"):
        load_scenario(d)

def test_seeds_vary_only_declared_randomisation():
    s = load_scenario(doc("side-push"))
    a, b, c = compile_plan(s, 1), compile_plan(s, 1), compile_plan(s, 2)
    assert (a.initial_yaw, a.events[0].start_step) == (b.initial_yaw, b.events[0].start_step)
    assert a.initial_yaw != c.initial_yaw
    d = doc("side-push"); d.pop("randomization")
    p1, p2 = compile_plan(load_scenario(d), 1), compile_plan(load_scenario(d), 2)
    assert (p1.initial_yaw, p1.events[0].start_step) == (p2.initial_yaw, p2.events[0].start_step) == (0.0, 600)
