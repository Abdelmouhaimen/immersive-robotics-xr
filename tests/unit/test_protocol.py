"""First-demonstration protocol logic (TEST_STRATEGY section 5): fixed scenario set, graded rule, 50 % fit, block F pick."""
import pytest

pytest.importorskip("mujoco")

from irsp.evaluation import protocol as proto  # noqa: E402


def test_scripted_specs_are_the_fixed_set_and_validate():
    specs = proto.scripted_specs()
    blocks = [b for b, _, _ in specs]
    P = proto.PROTOCOL
    assert blocks.count("A") == 1
    assert blocks.count("B") == sum(len(v) for v in P["magnitudes_n"].values()) == 12
    assert blocks.count("C") == len(P["low_friction"]["magnitudes_n"]) == 3
    assert all(s["validation"]["status"] == "valid" for _, _, s in specs)
    assert len({s["scenario_id"] for _, _, s in specs}) == len(specs)
    assert set(P["seeds"]).isdisjoint(range(60)), "protocol seeds must not be the pilot's"
    b = next(s for blk, m, s in specs if blk == "B" and m["side"] == "left" and m["magnitude_n"] == 2.0)
    assert b["perturbations"][0]["direction"] == [0, -1, 0] and b["randomization"]["perturbation_start_jitter_s"] == 0.25


def _row(m, k, n=20):
    lo, hi = proto.wilson(k, n)
    return {"magnitude_n": m, "fall_rate": k / n, "ci95": [lo, hi]}


def test_graded_rule():
    ok, _ = proto.graded([_row(1, 0), _row(3, 1), _row(4, 11), _row(5, 10), _row(8, 20)])     # dip within overlap
    assert ok
    bad, why = proto.graded([_row(1, 1), _row(8, 20)])
    assert not bad and "lowest" in why
    bad, why = proto.graded([_row(1, 0), _row(3, 18), _row(4, 2), _row(8, 20)])              # dip beyond overlap
    assert not bad and "beyond interval overlap" in why


def test_fit_x50_recovers_the_midpoint_and_reports_separation():
    pts = [(x, int(i < round(20 * p))) for x, p in [(2, 0.0), (3, 0.1), (4, 0.4), (5, 0.6), (6, 0.9), (8, 1.0)] for i in range(20)]
    f = proto.fit_x50(pts)
    assert 4.2 < f["x50_n"] < 5.0 and f["ci95_n"][0] < f["x50_n"] < f["ci95_n"][1] and not f["complete_separation"]
    sep = proto.fit_x50([(1, 0)] * 10 + [(2, 1)] * 10)
    assert sep["complete_separation"] and 1.0 < sep["x50_n"] < 2.0
    assert proto.fit_x50([(1, 0)] * 5)["x50_n"] is None


def test_block_f_prefers_the_strongest_non_saturated_push():
    t = lambda pid, peak, sat: {"push_id": pid, "peak_force_est_n": peak, "saturated_steps": sat}
    D = {"trials": [dict(t("a", 6.0, 3), session_id="s"), dict(t("b", 4.0, 0), session_id="s")]}
    E = {"trials": [dict(t("c", 4.5, 0), session_id="s"), {"push_id": None, "session_id": "s"}]}
    sid, row, note = proto.pick_captured([D, E])
    assert row["push_id"] == "c" and "non-saturated" in note
    sid, row, note = proto.pick_captured([{"trials": [dict(t("a", 6.0, 3), session_id="s")]}])
    assert row["push_id"] == "a" and "saturated" in note
    assert proto.pick_captured([{"trials": []}]) is None


def test_only_the_last_completed_attempt_is_scored():
    """A block stopped after one trial is listed, not scored; the complete run that follows is scored."""
    t = lambda n, step, reg: {"block": "E", "trial": n, "start_step": step, "registered": reg, "push_id": None}
    rec = {"session_id": "s", "_pushes": [], "steps": 9000,
           "protocol_trials": [t(1, 100, False)] + [t(i, 2000 + 100 * i, i > 4) for i in range(1, 11)],
           "_attempts": [{"block": "E", "start_step": 90, "end_step": 1500, "status": "aborted"},
                         {"block": "E", "start_step": 1900, "end_step": 4000, "status": "completed"}]}
    b = proto.embodied_block([rec], "E")
    assert b["n_trials"] == 10 and b["registered"] == 6
    assert b["unscored_trials"] == [{"session_id": "s", "trial": 1, "registered": False, "attempt_status": "aborted", "attempt_start_step": 90}]
