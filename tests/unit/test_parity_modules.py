"""Offline tests for the parity modules: adversary helpers, CMA-ES, terrain, suites, registry rules, sandbox replay."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest

from irsp.adversary.challenge import score
from irsp.adversary.common import grounded, perturbation_size, scenario_size
from irsp.adversary.search import CMAES, objective
from irsp.scenario import ScenarioRejected, load_scenario
from irsp.sim import terrain

EX = Path(__file__).resolve().parents[2] / "scenarios" / "examples"


def doc(name):
    return json.loads((EX / f"{name}.json").read_text())


def test_cmaes_finds_quadratic_minimum():
    es = CMAES(2, 8, 0)
    for _ in range(40):
        X = es.ask()
        es.tell(X, ((X - np.array([1.0, -2.0])) ** 2).sum(1))
    assert np.allclose(es.mean, [1.0, -2.0], atol=1e-2)


def test_objective_prefers_small_failures():
    small, big = {"rate": 0.9, "mean_score": -0.5}, {"rate": 0.9, "mean_score": -0.9}
    assert objective(small, 0.2) < objective(big, 0.6)
    assert objective({"rate": 0.5, "mean_score": 0.2}, 0.1) > objective(small, 0.9)   # any failure beats no failure


def test_disturbance_size_is_published_and_bounded():
    assert perturbation_size({"type": "force_pulse", "magnitude_n": 5, "duration_s": 0.2}) == pytest.approx(1 / 3)
    assert perturbation_size({"type": "payload", "mass_kg": 0.6}) == 1.0
    s = load_scenario(doc("slippery-push"))
    assert scenario_size(s) == pytest.approx((1 - 0.3) / 0.95, abs=1e-3)


def test_challenge_score_rule():
    assert score(1.0, 0.0) == 100 and score(0.5, 0.5) == 25 and score(0.0, 0.1) == 0


def test_grounding_rejects_invented_numbers():
    facts = {"k": 12, "n": 16, "rate": 0.75}
    assert grounded("Knocked down in 12 of 16 runs (75%).", facts)[0]
    ok, bad = grounded("It fell 90% of the time under 9 N.", facts)
    assert not ok and "90" in bad


def test_terrain_limits_scaled_to_microduck():
    assert terrain.check({"segments": [{"kind": "stairs_up", "count": 3, "height_m": 0.02, "depth_m": 0.15}]}) == []
    bad = terrain.check({"segments": [{"kind": "stairs_up", "count": 3, "height_m": 0.17, "depth_m": 0.28}]})
    assert bad and bad[0][2] == terrain.MAX_RISER_M
    assert terrain.check({"segments": [{"kind": "stairs_down", "count": 2, "height_m": 0.01, "depth_m": 0.15}]})   # cannot go below the floor


def test_terrain_layout_follows_start_heading():
    t = {"start_ahead_m": 0.5, "segments": [{"kind": "curb", "height_m": 0.01, "depth_m": 0.4}]}
    g0, _ = terrain.layout(t, np.zeros(2), 0.0)
    g90, _ = terrain.layout(t, np.zeros(2), np.pi / 2)
    assert g0[0]["pos"][0] == pytest.approx(0.7) and abs(g0[0]["pos"][1]) < 1e-9
    assert g90[0]["pos"][1] == pytest.approx(0.7) and abs(g90[0]["pos"][0]) < 1e-9
    assert terrain.route_length(t) == pytest.approx(0.9)


def test_real_stairs_refused_by_compiler():
    d = doc("nominal-walk")
    d["environment"]["terrain"] = {"segments": [{"kind": "stairs_up", "count": 3, "height_m": 0.17, "depth_m": 0.28}]}
    with pytest.raises(ScenarioRejected) as e:
        load_scenario(d)
    assert any(m.get("limit") == 0.03 for m in e.value.messages)


def test_new_perturbation_limits():
    for p, lim in [({"id": "i", "type": "imu_bias", "roll_rad": 0.5, "pitch_rad": 0}, 0.08),
                   ({"id": "e", "type": "encoder_offset", "joints": ["all"], "offset_rad": 0.2}, 0.05),
                   ({"id": "j", "type": "joint_friction", "scale": 9.0}, 4.0)]:
        d = doc("nominal-walk"); d["perturbations"] = [p]
        with pytest.raises(ScenarioRejected) as e:
            load_scenario(d)
        assert e.value.messages[0]["limit"] == lim


def test_suites_are_locked():
    from irsp.evaluation import suites
    doc_ = suites.load("regression")
    assert doc_["role"] == "regression" and len(doc_["scenarios"]) == 14
    tampered = copy.deepcopy(doc_)
    tampered["seeds"] = tampered["seeds"] + [999]
    assert suites.suite_digest(tampered) != doc_["digest"]


def test_trained_policy_cannot_be_promoted_without_gate(tmp_path, monkeypatch):
    import irsp.policies as P
    monkeypatch.setattr(P, "STORE", tmp_path)
    monkeypatch.setattr(P, "REG", tmp_path / "registry.json")
    (tmp_path / "ft-x").mkdir()
    man = json.loads(P.manifest_path("velstand_665ae4eb").read_text())
    man.update({"policy_id": "ft-x", "origin": {"kind": "trained_here", "training_job_id": "01a20000-0000-7000-8000-000000000000", "parent_policy_id": "velstand_665ae4eb"}})
    (tmp_path / "ft-x" / "ft-x.policy.json").write_text(json.dumps(man))
    with pytest.raises(ValueError, match="gate"):
        P.promote("ft-x", "human", "test")
    assert P.promote("alpha_walking", "human", "test")["live"] == "alpha_walking"


def test_sandbox_session_reexecutes_bit_for_bit(tmp_path, monkeypatch):
    import irsp.server.sandbox as S
    monkeypatch.setattr(S, "RUNS", tmp_path)
    s = S.SandboxSession(["velstand"])
    for k in range(120):
        if k == 40:
            s.on_message({"type": "quick_push", "side": "right", "magnitude_n": 6.0, "duration_s": 0.2})
        if 60 <= k < 80:
            s.on_message({"type": "drag", "robot": 0, "force": [0, -40]})
        s.step()
    assert s._cap([0, -40])[1] is True
    applied = [e for e in s.journal if e["type"] == "force" and 60 <= e["step"] < 80]
    assert len(applied) == 10                       # 3 N*s budget / (15 N x 0.02 s)
    rec = s.save()
    assert S.replay_session(rec["session_id"])["identical"]


def test_suite_summary_matches_runs_after_policy_binding():
    """Regression: binding a policy changes the spec digest; the summary must still find every run."""
    from irsp.evaluation import suites
    doc_ = suites.load("nominal")
    sc = doc_["scenarios"][0]
    def m(pid, seed, fell):
        return {"scenario": {"scenario_id": sc["scenario_id"], "spec_digest": "sha256:" + "f" * 64}, "policy": {"policy_id": pid},
                "seed": seed, "outcome": {"fell": fell, "upright_at_end": True, "status": "completed"}, "artifacts": {"replay_verified": "bitwise_match"}}
    ms = [m("a", s, s < 4) for s in doc_["seeds"]] + [m("b", s, False) for s in doc_["seeds"]]
    out = suites.summarize(ms, doc_, ["a", "b"])
    assert out["overall"]["a"]["knocked_down"] == 4 and out["overall"]["a"]["n"] == 16 and out["overall"]["b"]["n"] == 16
    with pytest.raises(RuntimeError):
        suites.summarize(ms[:5], doc_, ["a", "b"])


def test_batched_candidates_keep_their_own_results():
    """evaluate_many runs candidates in one pool batch; each must get exactly its own seeds' results (order preserved)."""
    from types import SimpleNamespace
    from irsp.adversary.common import evaluate, evaluate_many
    calm, hard = doc("nominal-walk"), doc("side-push")
    for d in (calm, hard):
        d["duration_s"] = 3.0
    hard["perturbations"][0].update(magnitude_n=12.0, start_s=1.0, duration_s=0.2)
    calm, hard = load_scenario(calm), load_scenario(hard)
    job = SimpleNamespace(done=0, phase="")
    both = evaluate_many(job, [hard, calm, hard], [0, 1])
    assert both[0] == both[2]
    for got, spec in zip(both, (hard, calm)):
        alone = evaluate(job, spec, [0, 1])
        assert (got["knocked_down"], got["mean_score"]) == (alone["knocked_down"], alone["mean_score"])
    assert both[0]["knocked_down"] == 2 and both[1]["knocked_down"] == 0


def test_retrain_push_mapping_respects_upstream_recipe():
    """Only the walking push range is widened (to the failure's velocity change, capped); interval and topple push untouched."""
    from irsp.training.retrain import PUSH_DR_CAP, overrides_for
    s = load_scenario(doc("side-push"))
    s["perturbations"][0].update(magnitude_n=3.0, duration_s=0.2)              # 0.6 N*s / 0.737 kg = 0.814 m/s
    ov, why = overrides_for(s)
    assert "--env.events.push-robot.interval-range-s" not in ov and not any("topple" in o for o in ov)
    assert ov[ov.index("--env.events.push-robot.params.velocity-range.x") + 1] == "(-0.814,0.814)"
    s["perturbations"][0].update(magnitude_n=10.0, duration_s=0.3)             # 4.07 m/s -> capped
    ov, _ = overrides_for(s)
    assert ov[ov.index("--env.events.push-robot.params.velocity-range.y") + 1] == f"(-{PUSH_DR_CAP},{PUSH_DR_CAP})"


def test_probe_ranges_are_oriented_by_our_size_measure():
    """A model may give the 'least disturbing' end backwards (e.g. friction 0.3); the probe must flip it."""
    from irsp.adversary.search import orient
    base = load_scenario(doc("slippery-push"))
    out = orient(base, [{"pointer": "/environment/ground/friction_mu", "lo": 0.3, "hi": 1.0, "label": "mu"},
                        {"pointer": "/perturbations/0/magnitude_n", "lo": 2.0, "hi": 6.0, "label": "push"}])
    assert (out[0]["lo"], out[0]["hi"]) == (1.0, 0.3) and "oriented" in out[0]
    assert (out[1]["lo"], out[1]["hi"]) == (2.0, 6.0) and "oriented" not in out[1]
