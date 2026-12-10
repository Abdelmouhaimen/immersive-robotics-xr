"""REQ-EVL-001/002/007: detector semantics on synthetic traces; Wilson interval."""
import numpy as np
from irsp.evaluation.detector import Detector, DetectorProfile
from irsp.evaluation.report import wilson

P = DetectorProfile("t", max_tilt_rad=np.deg2rad(40), min_base_height_m=0.08, confirm_time_s=0.1,
                    recovery_tilt_rad=np.deg2rad(25), recovery_min_base_height_m=0.09, recovery_stable_time_s=0.5)
DT = 0.02

def feed(tilts_deg, z=0.115, force=None):
    d = Detector(P)
    for i, a in enumerate(tilts_deg):
        d.update((i + 1) * DT, np.deg2rad(a), z if np.isscalar(z) else z[i], True, bool(force and force[i]), DT)
    return d

def test_brief_excursion_is_not_a_fall():
    d = feed([5] * 50 + [45] * 4 + [5] * 50)          # 0.08 s above the limit < 0.1 s confirm
    assert d.knockdowns == 0 and not d.got_up

def test_held_excursion_is_a_fall_timed_at_its_start():
    d = feed([5] * 50 + [60] * 20)
    assert d.knockdowns == 1 and d.first_fall_cause == "tilt" and abs(d.first_fall_t - 51 * DT) < 1e-9

def test_get_up_after_fall():
    d = feed([5] * 10 + [90] * 30 + [10] * 40)
    assert d.knockdowns == 1 and d.got_up and abs(d.get_up_time_s - 30 * DT) < 1e-9 and d.status == "stable"

def test_low_base_is_a_fall():
    d = feed([5] * 30, z=[0.115] * 10 + [0.07] * 20)
    assert d.knockdowns == 1 and d.first_fall_cause == "base_height"

def test_non_finite_is_immediate():
    d = Detector(P); d.update(0.02, 0.0, 0.1, False, False, DT)
    assert d.knockdowns == 1 and d.first_fall_cause == "non_finite_state"

def test_recovery_time_after_disturbance():
    force = [False] * 10 + [True] * 10 + [False] * 60
    tilt = [5] * 10 + [30] * 10 + [30] * 5 + [10] * 55
    d = feed(tilt, force=force)
    assert d.knockdowns == 0 and len(d.recovery_times) == 1 and abs(d.recovery_times[0] - 5 * DT) < 1e-9

def test_wilson_matches_published_values():
    lo, hi = wilson(7, 20)
    assert (round(lo, 3), round(hi, 3)) == (0.181, 0.567)
    assert wilson(0, 16)[0] == 0.0 and round(wilson(0, 16)[1], 3) == 0.194
