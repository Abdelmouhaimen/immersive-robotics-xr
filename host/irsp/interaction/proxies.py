"""Embodied push (ADR-0005): force-limited, virtual-coupled proxies inside the authoritative simulation.

A headset reports where a fingertip or controller is, never how hard it pushes. Each tracked point therefore drives a
small simulated body (a proxy) through a spring-damper whose force is clamped; the proxy touches the robot through
MuJoCo's ordinary contact solver, and the force the robot receives is read back from the solver and reported as
ESTIMATED with the contact mapping id and version. Nothing here measures a human hand.

Physics-affecting decisions are made once per control step from latched targets, so a session re-executed from its
journal reproduces the same proxy motion bit for bit (ADR-0008).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import mujoco
import numpy as np

from ..contracts import validate

MAPPING_PATH = Path(__file__).with_name("bench_push.contact-mapping.json")
PARK_Z = -3.0                 # parked proxies wait below the floor
PARK_SPACING_M = 0.3
PROXY_BIT = 8                 # collision bit used ONLY by proxies and push targets (robot hulls and floor use bits 1, 2)
FORCE_EPS_N = 0.05            # contact force below this is "no contact" for push bookkeeping
SHRINK = 0.95

# Push targets (ADR-0005 "the robot must have something to touch"): the upstream collision hulls are much smaller than
# the visible shell (trunk hull ~2 x 4 x 7 cm inside an 8 x 6 x 9 cm shell), so a fingertip would sink into the shell
# before touching anything. One box per body, the axis-aligned bounds (body frame) of that body's VISUAL meshes at the
# pinned upstream revision, scaled by SHRINK. They collide with proxies only (contype 0, conaffinity PROXY_BIT), never
# with the floor or the robot, and add no mass (every body has an explicit <inertial>). Identity tested.
# body: (centre_m, half_extents_m), measured with scratch script shell.py on 2026-11-27.
PUSH_TARGETS = {
    "trunk_base": ((-0.0062, -0.0003, -0.0010), (0.0407, 0.0320, 0.0430)),
    "jaw_soft": ((0.0122, 0.0, -0.0228), (0.0296, 0.0459, 0.0613)),
    "upper_leg_left": ((0.0104, 0.0183, 0.0120), (0.0238, 0.0305, 0.0160)),
    "upper_leg_right": ((0.0104, -0.0183, 0.0120), (0.0238, 0.0305, 0.0160)),
    "leg": ((0.0, 0.0208, -0.0100), (0.0100, 0.0307, 0.0160)),
    "leg_2": ((0.0, -0.0208, -0.0100), (0.0100, 0.0307, 0.0160)),
}


ARCHIVE = Path(__file__).with_name("mappings")      # earlier versions, kept so sessions recorded under them still replay


@lru_cache(maxsize=None)
def load_mapping(path: str | None = None) -> dict:
    doc = json.loads(Path(path or MAPPING_PATH).read_text(encoding="utf-8"))
    validate(doc, "contact-mapping")
    return doc


CURRENT = {"bench-push": MAPPING_PATH, "floor-push-g1": Path(__file__).with_name("floor_push_g1.contact-mapping.json"),
           "floor-push-go2": Path(__file__).with_name("floor_push_go2.contact-mapping.json")}
ROBOT_MAPPING = {"microduck": "bench-push", "unitree_g1": "floor-push-g1", "unitree_go2": "floor-push-go2"}


def mapping_for_robot(robot_id: str) -> dict:
    return load_mapping(str(CURRENT[ROBOT_MAPPING[robot_id]]))


def load_mapping_ref(ref: str) -> dict | None:
    """The mapping document for 'id@version': a current one, or an archived earlier version; None if unknown."""
    mid = ref.split("@")[0]
    if mid in CURRENT and CURRENT[mid].is_file():
        cur = load_mapping(str(CURRENT[mid])) if mid != "bench-push" else load_mapping()
        if mapping_ref(cur) == ref:
            return cur
    f = ARCHIVE / f"{ref}.json"
    if "/" in ref or "\\" in ref or not f.is_file():
        return None
    doc = load_mapping(str(f))
    return doc if mapping_ref(doc) == ref else None


def mapping_ref(mapping: dict) -> str:
    return f"{mapping['contact_mapping_id']}@{mapping['version']}"


def measure_push_targets(mjcf: Path, timestep: float, visual_group: int, bodies: list[str] | None = None) -> dict:
    """Push targets for any robot (M-21): per body, the axis-aligned bounds (body frame) of its VISUAL geoms, measured
    from the compiled model, as the Microduck's were by hand. {body: (centre_m, half_extents_m)}."""
    m = mujoco.MjModel.from_xml_path(str(mjcf))
    out: dict[str, tuple] = {}
    for b in range(1, m.nbody):
        name = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, b)
        if bodies is not None and name not in bodies:
            continue
        pts = []
        for g in range(m.ngeom):
            if m.geom_bodyid[g] != b or int(m.geom_group[g]) != visual_group:
                continue
            R = np.zeros(9)
            mujoco.mju_quat2Mat(R, m.geom_quat[g])
            R = R.reshape(3, 3)
            if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
                mid = m.geom_dataid[g]
                v = m.mesh_vert[m.mesh_vertadr[mid]:m.mesh_vertadr[mid] + m.mesh_vertnum[mid]]
                pts.append(v @ R.T + m.geom_pos[g])
            else:
                r = float(m.geom_rbound[g])
                pts.append(np.array([m.geom_pos[g] - r, m.geom_pos[g] + r]))
        if pts:
            a = np.vstack(pts)
            lo, hi = a.min(axis=0), a.max(axis=0)
            if float(np.max(hi - lo)) > 0.01:
                out[name] = (tuple(float(x) for x in (lo + hi) / 2), tuple(float(x) for x in (hi - lo) / 2))
    return out


def add_proxies(spec: mujoco.MjSpec, mapping: dict, targets: dict | None = None) -> None:
    """Add the push targets, then one gravity-compensated slide-jointed body per proxy (parked below the floor at
    qpos = 0). Simulate the result with the SPARSE Jacobian (see configure_model): with the dense path, the extra idle
    degrees of freedom change floating-point summation order and the robot's motion drifts from the unmodified model."""
    bodies = {b.name: b for b in spec.bodies}
    for bname, (centre, half) in (targets if targets is not None else PUSH_TARGETS).items():
        if bname not in bodies:
            raise ValueError(f"push target body {bname!r} not in the robot model")
        g = bodies[bname].add_geom()
        g.name = f"push_target:{bname}"
        g.type = mujoco.mjtGeom.mjGEOM_BOX
        g.pos = list(centre)
        g.size = [h * SHRINK for h in half]
        g.contype, g.conaffinity = 0, PROXY_BIT
        g.condim = 3
        g.friction = [0.8, 0.005, 0.0001]
        g.group = 5
        g.rgba = [0.2, 0.6, 1.0, 0.0]
        g.mass = 0.0
    names = []
    for i, p in enumerate(mapping["proxies"]):
        if p["shape"] != "sphere":
            raise ValueError(f"proxy shape {p['shape']!r} not supported in this build")
        name = f"proxy:{p['proxy_id']}"
        b = spec.worldbody.add_body()
        b.name = name
        b.pos = [0.0, 0.0, PARK_Z - PARK_SPACING_M * i]
        b.gravcomp = 1.0
        b.explicitinertial = True             # NOTE: ipos is left as MjSpec sets it (= the park position, metres away). A
        b.mass = p["mass_kg"]                 # slide-only proxy has no rotational dof, so its dynamics do not depend on it;
                                              # changing it would change the model of every recorded session. Objects set ipos.
        b.inertia = [1e-6, 1e-6, 1e-6]
        for ax, axis in zip("xyz", np.eye(3)):
            j = b.add_joint()
            j.name = f"{name}:{ax}"
            j.type = mujoco.mjtJoint.mjJNT_SLIDE
            j.axis = axis
        g = b.add_geom()
        g.name = f"{name}:geom"
        g.type = mujoco.mjtGeom.mjGEOM_SPHERE
        g.size = [p["size_m"][0], 0.0, 0.0]
        g.contype, g.conaffinity = PROXY_BIT, 0       # touches push targets only: not floor, terrain, hulls, proxies
        g.condim = 3
        g.friction = [p.get("friction_mu", 0.8), 0.005, 0.0001]
        g.group = 5                     # not drawn by the host's mesh export; the client draws proxies itself
        g.rgba = [0.9, 0.3, 0.3, 0.0]
        names.append(name)


def configure_model(model: mujoco.MjModel) -> None:
    """Simulation options for a model carrying proxies (tested bitwise-identical to the unmodified robot when idle)."""
    model.opt.jacobian = mujoco.mjtJacobian.mjJAC_SPARSE


class ProxyBank:
    """The proxies of one simulation (one robot). Targets are W-frame points or None (disengaged)."""

    def __init__(self, model: mujoco.MjModel, data: mujoco.MjData, mapping: dict, control_dt: float, substeps: int):
        self.m, self.d, self.mapping = model, data, mapping
        self.ids = [p["proxy_id"] for p in mapping["proxies"]]
        self.n = len(self.ids)
        self.body = np.array([mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, f"proxy:{i}") for i in self.ids])
        self.geom = np.array([mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, f"proxy:{i}:geom") for i in self.ids])
        jx = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, f"proxy:{i}:x") for i in self.ids]
        self.qadr = np.array([model.jnt_qposadr[j] for j in jx])
        self.dadr = np.array([model.jnt_dofadr[j] for j in jx])
        self.park = model.body_pos[self.body].copy()
        self.radius = model.geom_size[self.geom, 0].copy()
        c = mapping["coupling"]
        self.k, self.c, self.fmax = float(c["stiffness_n_per_m"]), float(c["damping_n_s_per_m"]), float(c["max_force_n"])
        self.control_dt, self.substeps = control_dt, substeps
        self.dt = control_dt / substeps
        proxy_bodies = set(self.body.tolist())
        self.robot_geoms = np.array([g for g in range(model.ngeom)
                                     if model.geom_bodyid[g] not in proxy_bodies and model.geom_conaffinity[g] & PROXY_BIT])
        self._is_proxy_geom = np.zeros(model.ngeom, dtype=bool)
        self._is_proxy_geom[self.geom] = True
        self._is_robot_geom = np.zeros(model.ngeom, dtype=bool)
        self._is_robot_geom[self.robot_geoms] = True
        self._geom_proxy = {int(g): k for k, g in enumerate(self.geom)}
        self.near_miss_m = float(mapping["safety"].get("near_miss_distance_m", 0.0))
        self.events: list[dict] = []                     # drained by the session (near_miss)
        self.reset()

    # ---- state ---------------------------------------------------------------------------------------------
    def reset(self) -> None:
        self.engaged = np.zeros(self.n, dtype=bool)
        self.prev_target = np.zeros((self.n, 3))
        self.target = np.zeros((self.n, 3))
        self.target_vel = np.zeros((self.n, 3))
        self.blocked = np.zeros(self.n, dtype=bool)       # wanted to engage but the target was inside the robot
        self.saturated = np.zeros(self.n, dtype=bool)
        self.coupling_force = np.zeros((self.n, 3))
        self.contact_force = np.zeros((self.n, 3))       # mean force ON THE ROBOT over the last control step, W
        self.contact_point = np.zeros((self.n, 3))
        self.contact_body = np.full(self.n, -1)
        self.near = np.zeros(self.n, dtype=bool)          # inside the near-miss distance, no contact yet this approach
        self.near_min = np.full(self.n, np.inf)
        self.touched = np.zeros(self.n, dtype=bool)
        self._park_all()

    def _park(self, k: int) -> None:
        a, v = self.qadr[k], self.dadr[k]
        self.d.qpos[a:a + 3] = 0.0
        self.d.qvel[v:v + 3] = 0.0
        self.d.xfrc_applied[self.body[k], :] = 0.0

    def _park_all(self) -> None:
        for k in range(self.n):
            self._park(k)

    def position(self, k: int) -> np.ndarray:
        a = self.qadr[k]
        return self.park[k] + self.d.qpos[a:a + 3]

    def _overlaps_robot(self, k: int) -> bool:
        mujoco.mj_kinematics(self.m, self.d)
        g = int(self.geom[k])
        for rg in self.robot_geoms:
            if mujoco.mj_geomDistance(self.m, self.d, g, int(rg), 0.01, None) < 0.0:
                return True
        return False

    # ---- once per control step, before the substeps --------------------------------------------------------
    def set_targets(self, targets: list[np.ndarray | None]) -> None:
        for k, t in enumerate(targets):
            if t is None:
                if self.engaged[k]:
                    self._park(k)
                self.engaged[k] = False
                self.blocked[k] = False
                continue
            t = np.asarray(t, dtype=float)
            if not self.engaged[k]:
                a = self.qadr[k]
                self.d.qpos[a:a + 3] = t - self.park[k]
                self.d.qvel[self.dadr[k]:self.dadr[k] + 3] = 0.0
                if self._overlaps_robot(k):           # never materialise a proxy inside the robot
                    self._park(k)
                    mujoco.mj_kinematics(self.m, self.d)
                    self.blocked[k] = True
                    continue
                self.engaged[k], self.blocked[k] = True, False
                self.prev_target[k] = t
            self.target[k] = t
            self.target_vel[k] = (t - self.prev_target[k]) / self.control_dt
        self.saturated[:] = False
        self.contact_force[:] = 0.0
        self.contact_body[:] = -1

    # ---- every physics substep -----------------------------------------------------------------------------
    def before_substep(self, j: int) -> None:
        d = self.d
        for k in range(self.n):
            if not self.engaged[k]:
                d.xfrc_applied[self.body[k], :] = 0.0
                continue
            frac = (j + 1) / self.substeps
            xt = self.prev_target[k] + (self.target[k] - self.prev_target[k]) * frac
            a, v = self.qadr[k], self.dadr[k]
            x = self.park[k] + d.qpos[a:a + 3]
            f = self.k * (xt - x) + self.c * (self.target_vel[k] - d.qvel[v:v + 3])
            n = float(np.linalg.norm(f))
            if n > self.fmax:
                f *= self.fmax / n
                self.saturated[k] = True
            self.coupling_force[k] = f
            d.xfrc_applied[self.body[k], :3] = f
            d.xfrc_applied[self.body[k], 3:] = 0.0

    def after_substep(self) -> None:
        m, d = self.m, self.d
        f6 = np.zeros(6)
        for i in range(d.ncon):
            con = d.contact[i]
            g1, g2 = int(con.geom1), int(con.geom2)
            if self._is_proxy_geom[g1] and self._is_robot_geom[g2]:
                k, rg, sign = self._geom_proxy[g1], g2, 1.0     # normal points geom1 -> geom2: force on geom2 is +
            elif self._is_proxy_geom[g2] and self._is_robot_geom[g1]:
                k, rg, sign = self._geom_proxy[g2], g1, -1.0
            else:
                continue
            mujoco.mj_contactForce(m, d, i, f6)
            frame = con.frame.reshape(3, 3)
            fw = sign * (frame.T @ f6[:3])
            self.contact_force[k] += fw / self.substeps
            self.contact_point[k] = con.pos
            self.contact_body[k] = m.geom_bodyid[rg]

    def after_control_step(self) -> None:
        self.prev_target[:] = np.where(self.engaged[:, None], self.target, self.prev_target)
        if self.near_miss_m > 0:
            self._near_miss()

    def coarse_distance(self, point: np.ndarray) -> float:
        """Distance from a W point to the nearest touchable surface's bounding sphere (cheap, conservative)."""
        if not len(self.robot_geoms):
            return float("inf")
        c = self.d.geom_xpos[self.robot_geoms]
        return float(np.min(np.linalg.norm(c - point, axis=1) - self.m.geom_rbound[self.robot_geoms]))

    def _surface_distance(self, k: int, limit: float) -> float:
        """Exact gap between proxy k's sphere and the nearest touchable surface, capped at `limit` (read-only)."""
        best = limit
        p = self.position(k)
        for rg in self.robot_geoms:
            if float(np.linalg.norm(self.d.geom_xpos[rg] - p)) - self.m.geom_rbound[rg] - self.radius[k] > limit:
                continue
            best = min(best, mujoco.mj_geomDistance(self.m, self.d, int(self.geom[k]), int(rg), limit, None))
        return best

    def _near_miss(self) -> None:
        """near_miss (TEST_STRATEGY section 7): came within near_miss_m of the robot and left without touching."""
        for k in range(self.n):
            if not self.engaged[k]:
                self.near[k], self.touched[k], self.near_min[k] = False, False, np.inf
                continue
            if self.contact_body[k] >= 0:
                self.touched[k] = True
            gap = self._surface_distance(k, 2 * self.near_miss_m)
            if gap <= self.near_miss_m:
                self.near[k] = True
                self.near_min[k] = min(self.near_min[k], gap)
            elif gap >= 1.5 * self.near_miss_m:
                if self.near[k] and not self.touched[k]:
                    self.events.append({"event": "near_miss", "proxy_id": self.ids[k], "min_gap_m": round(float(self.near_min[k]), 4)})
                self.near[k], self.touched[k], self.near_min[k] = False, False, np.inf

    def snapshot(self) -> list[dict]:
        out = []
        for k, pid in enumerate(self.ids):
            e = bool(self.engaged[k])
            out.append({"proxy_id": pid, "engaged": e, "blocked": bool(self.blocked[k]),
                        "position_m": [round(float(x), 5) for x in self.position(k)] if e else None,
                        "target_m": [round(float(x), 5) for x in self.target[k]] if e else None,
                        "contact_force_est_n": [round(float(x), 4) for x in self.contact_force[k]],
                        "saturated": bool(self.saturated[k])})
        return out


class TargetLatch:
    """Session-level guard rails (ADR-0005): turns the newest tracked points into per-step proxy targets.

    Inputs: per proxy, the newest raw target (W) with its host receive time and tracking state. Output, once per control
    step: the target each proxy is driven toward (or None), plus interaction events. Only the output is journalled;
    replay re-applies it, so wall-clock decisions (stale input, tracking-loss hold) are fixed at live time.
    """

    def __init__(self, mapping: dict, control_dt: float):
        s = mapping["safety"]
        self.ids = [p["proxy_id"] for p in mapping["proxies"]]
        self.n = len(self.ids)
        self.dt = control_dt
        self.max_step = float(s["max_target_speed_mps"]) * control_dt
        self.zone = float(s["rate_limit_zone_m"]) if "rate_limit_zone_m" in s else None
        self.free_step = float(s.get("free_space_target_speed_mps", s["max_target_speed_mps"])) * control_dt
        self.teleport = float(s["teleport_distance_m"])
        self.hold = float(s["tracking_loss_hold_s"])
        self.stale = float(s["stale_input_s"])
        self.raw: list[tuple[np.ndarray, float] | None] = [None] * self.n      # (point, t_host_s)
        self.lost_since: list[float | None] = [None] * self.n
        self.out: list[np.ndarray | None] = [None] * self.n
        self.prev_raw: list[np.ndarray | None] = [None] * self.n
        self.limiting = np.zeros(self.n, dtype=bool)
        self.age_s = np.zeros(self.n)                     # age of the sample behind each latched target (host clock)
        self.state = ["idle"] * self.n

    def offer(self, k: int, point: np.ndarray | None, tracked: bool, t_host_s: float) -> None:
        if point is None or not tracked:
            if self.raw[k] is not None and self.lost_since[k] is None:
                self.lost_since[k] = t_host_s
            return
        self.raw[k] = (np.asarray(point, dtype=float), t_host_s)
        self.lost_since[k] = None

    def release(self, k: int) -> None:
        """The source is not active (e.g. that side switched from hand to controller): disengage without an event."""
        self.raw[k] = None
        self.lost_since[k] = None

    def latch(self, now_s: float, distance=None) -> tuple[list[np.ndarray | None], list[dict]]:
        """distance(point) -> metres to the robot's touchable surfaces; used only when the mapping has a zone."""
        events: list[dict] = []
        for k in range(self.n):
            pid = self.ids[k]
            raw = self.raw[k]
            if raw is None:
                if self.out[k] is not None:
                    self.state[k] = "idle"
                self.out[k], self.prev_raw[k] = None, None
                continue
            if self.lost_since[k] is not None and now_s - self.lost_since[k] > self.hold:
                if self.out[k] is not None:
                    events.append({"event": "disengaged_tracking_lost", "proxy_id": pid})
                self.raw[k] = self.out[k] = self.prev_raw[k] = None
                self.lost_since[k] = None
                self.state[k] = "tracking_lost"
                continue
            if now_s - raw[1] > self.stale:
                if self.out[k] is not None:
                    events.append({"event": "disengaged_stale_input", "proxy_id": pid, "age_s": round(now_s - raw[1], 3)})
                self.raw[k] = self.out[k] = self.prev_raw[k] = None
                self.state[k] = "stale_input"
                continue
            p = raw[0]
            self.age_s[k] = now_s - raw[1]
            if self.prev_raw[k] is not None and float(np.linalg.norm(p - self.prev_raw[k])) > self.teleport:
                events.append({"event": "disengaged_teleport", "proxy_id": pid,
                               "jump_m": round(float(np.linalg.norm(p - self.prev_raw[k])), 3)})
                self.out[k] = None
                self.prev_raw[k] = p                     # re-engages from here next step (outside the robot only)
                self.state[k] = "teleport"
                continue
            self.prev_raw[k] = p
            if self.out[k] is None:
                self.out[k] = p.copy()
                self.limiting[k] = False
                self.state[k] = "active"
                continue
            step = p - self.out[k]
            n = float(np.linalg.norm(step))
            near = self.zone is None or distance is None or min(distance(self.out[k]), distance(p)) <= self.zone
            lim = self.max_step if near else self.free_step
            if n > lim:
                if not self.limiting[k] and near:            # only limiting near the robot is reported (it shapes contact)
                    events.append({"event": "rate_limited", "proxy_id": pid, "target_speed_mps": round(n / self.dt, 3)})
                self.limiting[k] = near
                self.out[k] = self.out[k] + step * (lim / n)
            else:
                self.limiting[k] = False
                self.out[k] = p.copy()
            self.state[k] = "active"
        return [None if o is None else o.copy() for o in self.out], events

    def clear(self) -> None:
        for k in range(self.n):
            self.raw[k] = self.out[k] = self.prev_raw[k] = None
            self.lost_since[k] = None
            self.limiting[k] = False
            self.state[k] = "idle"
