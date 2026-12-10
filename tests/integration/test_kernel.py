"""REQ-RBT / REQ-PHY / REQ-EVL on the real robot model (needs fetched assets; ~20 s)."""
import json
from pathlib import Path
import numpy as np
import pytest
from irsp.contracts import validate
from irsp.robots import microduck as R
from irsp.scenario import compile_plan, load_scenario
from irsp.sim.runtime import run_trial
from irsp.evaluation.runs import replay, write_run

EX = Path(__file__).resolve().parents[2] / "scenarios" / "examples"
pytestmark = pytest.mark.skipif(not R.policy_file("velstand").exists(), reason="assets not fetched (scripts/fetch_assets.py)")

def test_assets_and_manifests_verify():
    assert R.verify_assets().startswith("sha256:") and R.verify_policy("velstand").startswith("sha256:")

def test_feet_priority_is_an_identity_when_friction_unchanged():
    out = []
    for prio in (True, False):
        sim = R.build_sim(R.EVAL_SCENE, "bam", feet_priority=prio); d = R.Microduck(sim, "velstand"); d.reset(); d.set_command(0.2, 0, 0)
        for k in range(150):
            d.policy_step()
            for _ in range(4):
                sim.data.xfrc_applied[d.trunk, :3] = [0, 3.0, 0] if 50 <= k < 60 else 0
                d.physics_step()
        out.append(d.state_digest())
    assert out[0] == out[1]

def test_nominal_walk_does_not_fall_and_moves_forward():
    s = load_scenario(json.loads((EX / "nominal-walk.json").read_text()))
    s2 = dict(s); s2["duration_s"] = 10.0
    res = run_trial(compile_plan(load_scenario({k: v for k, v in s2.items() if k != "validation"}), 0))
    assert not res.outcome["fell"] and res.outcome["upright_at_end"]
    xy = res.trace["body_xpos"][:, 1, :2]
    assert np.linalg.norm(xy[-1] - xy[0]) > 0.3            # walks (M-01: ~0.08 m/s at 0.2 m/s command)

def test_force_pulse_applied_exactly_as_specified_and_journalled():
    s = load_scenario(json.loads((EX / "side-push.json").read_text()))
    res = run_trial(compile_plan(s, 3))
    begin = [j for j in res.journal if j["type"] == "perturbation_begin"][0]
    end = [j for j in res.journal if j["type"] == "perturbation_end"][0]
    assert abs(np.linalg.norm(begin["force_world_n"]) - 3.0) < 1e-6
    assert end["sim_step"] - begin["sim_step"] == 40                # 0.2 s at 5 ms
    assert abs(end["impulse_n_s"] - 0.6) < 1e-9

def test_run_directory_validates_and_replays_bitwise(tmp_path):
    s = load_scenario(json.loads((EX / "side-push.json").read_text()))
    res = run_trial(compile_plan(s, 5))
    m = write_run(s, 5, res, runs_dir=tmp_path)
    validate(m, "evaluation-run")
    for f in ("manifest.json", "scenario.json", "journal.jsonl", "trace.npz"):
        assert (tmp_path / m["run_id"] / f).is_file()
    assert replay(m["run_id"], runs_dir=tmp_path, write=False)["replay_verified"] == "bitwise_match"
