"""REQ-AGT: authors produce data only; stated numbers are never capped; the compiler refuses out-of-bounds values."""
import pytest
import irsp.authors as A
from irsp.scenario import ScenarioRejected, validate_scenario

@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(A.config, "has", lambda name: False)   # never call a provider in tests

def test_template_author_push_and_wet_floor():
    r = A.author("Push it from the left with 6 newtons while it walks on a wet floor")
    assert r["status"] == "valid" and r["author"] == "template"
    p = r["spec"]["perturbations"][0]
    assert p["magnitude_n"] == 6.0 and p["direction"] == [0, -1, 0] and p["direction_frame"] == "robot_heading"
    assert r["spec"]["environment"]["ground"]["friction_mu"] == 0.3
    assert r["spec"]["generated_by"]["author_kind"] == "template"

def test_stated_number_is_kept_and_refused_not_capped():
    r = A.author("shove it with 900 N from the right")
    assert r["status"] == "rejected"
    m = [x for x in r["messages"] if x["path"].endswith("magnitude_n")][0]
    assert (m["limit"], m["value"]) == (15.0, 900.0)
    assert r["spec"]["perturbations"][0]["magnitude_n"] == 900.0

def test_unstated_force_is_marked_assumed():
    r = A.author("give it a push from behind")
    assert r["status"] == "valid"
    assert any(a["path"] == "/perturbations/0/magnitude_n" for a in r["spec"]["assumed_defaults"])

def test_not_understood_is_honest():
    r = A.author("write me a poem")
    assert r["status"] == "not_understood" and "only understands" in r["message"]

def test_draft_with_absurd_value_is_refused_by_compiler():
    d = A._template_draft("push from the right with 3 N")
    d["pushes"][0]["force_n"] = 1e10
    with pytest.raises(ScenarioRejected) as e:
        validate_scenario(A.draft_to_spec(d, "x", "llm", "test-model"))
    assert "greater than the maximum" in e.value.messages[0]["message"]
