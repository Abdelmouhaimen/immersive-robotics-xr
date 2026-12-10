"""Fall / recovery detector from simulator state (REQ-EVL-001, REQ-EVL-002).

States: stable, disturbed, fallen. Knockdown = fall criteria (tilt > max_tilt OR base height < min height)
held for confirm_time_s; non-finite state = immediate fall and abort. A robot whose policy gets up (Microduck)
leaves `fallen` when the recovery criteria hold for recovery_stable_time_s ("got up").
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DetectorProfile:
    detector_id: str
    max_tilt_rad: float
    min_base_height_m: float
    confirm_time_s: float
    recovery_tilt_rad: float
    recovery_min_base_height_m: float
    recovery_stable_time_s: float

    @classmethod
    def from_manifest(cls, fd: dict) -> "DetectorProfile":
        return cls(fd["fall_detector_id"], fd["max_tilt_rad"], fd["min_base_height_m"], fd["confirm_time_s"],
                   fd.get("recovery_tilt_rad", fd["max_tilt_rad"] * 0.6),
                   fd.get("recovery_min_base_height_m", fd["min_base_height_m"]), fd["recovery_stable_time_s"])


@dataclass
class Detector:
    p: DetectorProfile
    status: str = "stable"
    knockdowns: int = 0
    first_fall_t: float | None = None
    first_fall_cause: str | None = None
    got_up: bool = False
    get_up_time_s: float | None = None
    time_down_s: float = 0.0
    max_tilt: float = 0.0
    min_height: float = 1e9
    non_finite: bool = False
    recovery_times: list[float] = field(default_factory=list)
    changes: list[tuple[float, str, str]] = field(default_factory=list)   # (t, from, to)
    _bad_since: float | None = None
    _good_since: float | None = None
    _force_end_t: float | None = None
    _fall_t: float | None = None

    def update(self, t: float, tilt: float, height: float, finite: bool, external_force: bool, dt: float) -> None:
        """Call once per control step with the post-step state."""
        if not finite:
            self.non_finite = True
            self._set(t, "fallen")
            if self.first_fall_t is None:
                self.first_fall_t, self.first_fall_cause = t, "non_finite_state"
            self.knockdowns += 1
            return
        self.max_tilt, self.min_height = max(self.max_tilt, tilt), min(self.min_height, height)
        bad = tilt > self.p.max_tilt_rad or height < self.p.min_base_height_m
        good = tilt <= self.p.recovery_tilt_rad and height >= self.p.recovery_min_base_height_m
        if self.status == "fallen":
            self.time_down_s += dt
            if good:
                self._good_since = t if self._good_since is None else self._good_since
                if t - self._good_since >= self.p.recovery_stable_time_s - 1e-9:
                    if not self.got_up:
                        self.got_up, self.get_up_time_s = True, self._good_since - self._fall_t
                    self._set(t, "stable")
                    self._good_since = None
            else:
                self._good_since = None
            return
        if bad:
            self._bad_since = t if self._bad_since is None else self._bad_since
            if t - self._bad_since >= self.p.confirm_time_s - 1e-9:
                self.knockdowns += 1
                self._fall_t = self._bad_since
                if self.first_fall_t is None:
                    self.first_fall_t = self._bad_since
                    self.first_fall_cause = "tilt" if tilt > self.p.max_tilt_rad else "base_height"
                self._set(t, "fallen")
                self._bad_since, self._good_since = None, None
                return
        else:
            self._bad_since = None
        if external_force:
            self._force_end_t = None
            self._set(t, "disturbed")
            self._good_since = None
            return
        if self.status == "disturbed":
            if self._force_end_t is None:
                self._force_end_t = t
            if good:
                self._good_since = t if self._good_since is None else self._good_since
                if t - self._good_since >= self.p.recovery_stable_time_s - 1e-9:
                    self.recovery_times.append(max(0.0, self._good_since - self._force_end_t))
                    self._set(t, "stable")
                    self._good_since = None
            else:
                self._good_since = None
                if tilt > self.p.recovery_tilt_rad or height < self.p.recovery_min_base_height_m:
                    pass  # still disturbed
        elif not good:
            self._set(t, "disturbed")

    def _set(self, t: float, new: str) -> None:
        if new != self.status:
            self.changes.append((round(t, 6), self.status, new))
            self.status = new

    def upright(self, tilt: float, height: float) -> bool:
        return tilt <= self.p.recovery_tilt_rad and height >= self.p.recovery_min_base_height_m
