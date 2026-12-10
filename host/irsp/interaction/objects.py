"""Physics objects on the live bench (M-09, specs/object-authoring): primitive shapes created only from validated
ObjectSpec entries, grasped through a force-limited spring held by a proxy, released with the simulated proxy's
velocity, and logged when they hit the robot (contact forces ESTIMATED, method solver_contact_force).

MuJoCo models are fixed after compilation, so the live-bench model carries a small pool of object slots: free bodies
parked below the floor with collisions off and gravity compensated. Spawning an object sets a slot's size, mass,
inertia and friction (model fields), enables its collisions and places it. Every spawn, edit, grasp, release and
despawn is journalled with explicit numbers at a control-step boundary, so a session re-executes bit for bit.
"""
from __future__ import annotations

import math

import mujoco
import numpy as np

from ..contracts import problems_at

# version of the limits below; journalled with every session that uses objects
OBJECT_LIMITS = {
    "object_limits_id": "bench-objects", "version": "1.2.0",
    # 1.2.0 (2026-12-05): sticks. Capsule and cylinder half-length up to 0.25 m (a 50 cm stick or rod; was 0.10 m) so
    # a held stick can poke the robot. Physics and spin damping unchanged from 1.1.0.
    # 1.1.0 (2026-11-28): the held object's spin damping uses the WORLD-frame angular velocity and is capped for
    # stability. 1.0.0 applied the body-frame velocity as a world torque, which can pump energy into a rotated object
    # (a held ball blew up in the first Quest session). Sessions recorded under 1.0.0 replay with 1.0.0 behaviour.
    "max_objects": 8,
    "size_m": {"sphere": [[0.01, 0.08]], "box": [[0.01, 0.08]] * 3, "capsule": [[0.005, 0.04], [0.01, 0.25]],
               "cylinder": [[0.005, 0.04], [0.01, 0.25]]},
    "mass_kg": [0.005, 0.3],                   # 0.3 kg = the robot profile's max payload; a held object must be liftable
    "friction_mu": [0.05, 1.5],
    "max_launch_speed_mps": 3.0,               # = the contact mapping's free-space proxy speed limit
    "max_kinetic_energy_j": 0.5,
    "grab_distance_m": 0.03,                   # gap between the proxy and the object's bounding sphere
    "release_rest_speed_mps": 0.15,            # slower than this, a release is a drop (no throw flag)
    "in_hand_timeout_s": 10.0,
    "rationale": ("M-09 placeholders (2026-11-28) scaled to a 25 cm, 1.2 kg robot on a bench: objects up to ball/box size, "
                  "liftable within the 5 N grasp ceiling, launch energy well below a person's toss. Re-measure on the device."),
}
SLOTS = {"sphere": 3, "box": 3, "capsule": 1, "cylinder": 1}
SHAPE_TYPE = {"sphere": mujoco.mjtGeom.mjGEOM_SPHERE, "box": mujoco.mjtGeom.mjGEOM_BOX,
              "capsule": mujoco.mjtGeom.mjGEOM_CAPSULE, "cylinder": mujoco.mjtGeom.mjGEOM_CYLINDER}
PARK_Z = -5.0
OBJ_CONTYPE, OBJ_CONAFFINITY = 1 | 8, 1        # floor, robot hulls, push targets, other objects; never proxies
FORCE_EPS_N = 0.05
IMPACT_GAP_STEPS = 5


def limits_ref() -> str:
    return f"{OBJECT_LIMITS['object_limits_id']}@{OBJECT_LIMITS['version']}"


def add_object_slots(spec: mujoco.MjSpec) -> None:
    """Append the parked slots (after the robot and the proxies)."""
    i = 0
    for shape, n in SLOTS.items():
        for k in range(n):
            b = spec.worldbody.add_body()
            b.name = f"obj:{shape}:{k}"
            b.pos = [1.0 + 0.3 * i, 0.0, PARK_Z]
            b.gravcomp = 1.0
            b.explicitinertial = True
            b.mass = 0.1
            b.inertia = [1e-4, 1e-4, 1e-4]
            b.ipos = [0.0, 0.0, 0.0]               # MjSpec otherwise copies b.pos into ipos: the centre of mass would sit
            b.iquat = [1.0, 0.0, 0.0, 0.0]         # metres away from the shape (found 2026-11-28; see the M-09 evidence)
            j = b.add_freejoint()
            j.name = f"obj:{shape}:{k}:free"
            g = b.add_geom()
            g.name = f"obj:{shape}:{k}:geom"
            g.type = SHAPE_TYPE[shape]
            g.size = [0.03, 0.03, 0.03]
            g.contype, g.conaffinity = 0, 0
            g.condim = 3
            g.friction = [1.0, 0.005, 0.0001]
            g.group = 5
            g.rgba = [0.9, 0.6, 0.2, 0.0]
            i += 1


def _inertia(shape: str, s: list[float], m: float) -> tuple[float, float, float]:
    if shape == "sphere":
        v = 0.4 * m * s[0] ** 2
        return v, v, v
    if shape == "box":
        hx, hy, hz = s
        return m / 3 * (hy * hy + hz * hz), m / 3 * (hx * hx + hz * hz), m / 3 * (hx * hx + hy * hy)
    r, hl = s[0], s[1]
    if shape == "capsule":                     # approximated as a cylinder of the capsule's total length
        hl = hl + 0.5 * r
    ix = m * (3 * r * r + (2 * hl) ** 2) / 12
    return ix, ix, 0.5 * m * r * r


def _rbound(shape: str, s: list[float]) -> float:
    return {"sphere": lambda: s[0], "box": lambda: math.sqrt(sum(x * x for x in s)),
            "capsule": lambda: s[0] + s[1], "cylinder": lambda: math.hypot(s[0], s[1])}[shape]()


def _aabb(shape: str, s: list[float]) -> list[float]:
    if shape == "sphere":
        return [0, 0, 0, s[0], s[0], s[0]]
    if shape == "box":
        return [0, 0, 0, *s]
    if shape == "capsule":
        return [0, 0, 0, s[0], s[0], s[0] + s[1]]
    return [0, 0, 0, s[0], s[0], s[1]]


def check_object(obj: dict) -> list[str]:
    """ObjectSpec schema + the live-bench limits. Out-of-bounds values are rejected, never clamped."""
    probs = problems_at(obj, "scenario", "ObjectSpec")
    if probs:
        return [f"schema {path}: {msg}" for path, msg in probs[:3]]
    L, why = OBJECT_LIMITS, []
    shape, size = obj["shape"], obj["size_m"]
    want = L["size_m"][shape]
    if len(size) != len(want):
        why.append(f"size_m for a {shape} needs {len(want)} number(s), got {len(size)}")
    else:
        for i, (v, (lo, hi)) in enumerate(zip(size, want)):
            if not lo <= v <= hi:
                why.append(f"size_m[{i}] = {v} m is outside {lo}-{hi} m for a {shape}")
    lo, hi = L["mass_kg"]
    if not lo <= obj["mass_kg"] <= hi:
        why.append(f"mass_kg = {obj['mass_kg']} is outside {lo}-{hi} kg")
    mu = obj.get("friction_mu", 1.0)
    lo, hi = L["friction_mu"]
    if not lo <= mu <= hi:
        why.append(f"friction_mu = {mu} is outside {lo}-{hi}")
    if obj.get("dynamic", True) is False:
        why.append("static objects are not supported on the live bench")
    return why


class ObjectBank:
    """The object slots of one simulation, their grasps, and object-to-robot contact bookkeeping."""

    def __init__(self, model: mujoco.MjModel, data: mujoco.MjData, mapping: dict, substeps: int, control_dt: float, proxy_bank,
                 limits_version: str = OBJECT_LIMITS["version"]):
        self.m, self.d, self.proxies = model, data, proxy_bank
        self.limits_version = limits_version
        self.legacy_spin = limits_version == "1.0.0"          # replay fidelity for sessions recorded under 1.0.0
        self.substeps, self.control_dt = substeps, control_dt
        g = mapping.get("grasp") or {}
        cpl = mapping["coupling"]
        self.k = float(g.get("stiffness_n_per_m", cpl["stiffness_n_per_m"]))
        self.c = float(g.get("damping_n_s_per_m", cpl["damping_n_s_per_m"]))
        self.fmax = min(float(g.get("max_force_n", cpl["max_force_n"])), float(cpl["max_force_n"]))   # never above the push ceiling
        self.rot_damping = float(g.get("rotational_damping_n_m_s", 0.002))
        self.slots: list[dict] = []
        for shape, n in SLOTS.items():
            for k in range(n):
                name = f"obj:{shape}:{k}"
                b = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, name)
                gid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, f"{name}:geom")
                j = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, f"{name}:free")
                self.slots.append({"shape": shape, "body": b, "geom": gid, "qadr": int(model.jnt_qposadr[j]),
                                   "dadr": int(model.jnt_dofadr[j]), "park": model.body_pos[b].copy(), "id": None})
        slot_bodies = {s["body"] for s in self.slots}
        proxy_bodies = set(proxy_bank.body.tolist()) if proxy_bank is not None else set()
        self._robot_geom = np.array([model.geom_bodyid[i] not in slot_bodies | proxy_bodies and model.geom_bodyid[i] != 0
                                     for i in range(model.ngeom)])
        self._slot_of_geom = {s["geom"]: n for n, s in enumerate(self.slots)}
        self._defaults = [{"geom_size": model.geom_size[s["geom"]].copy(), "geom_rbound": float(model.geom_rbound[s["geom"]]),
                           "geom_aabb": model.geom_aabb[s["geom"]].copy(), "geom_friction": model.geom_friction[s["geom"]].copy(),
                           "geom_rgba": model.geom_rgba[s["geom"]].copy(), "body_mass": float(model.body_mass[s["body"]]),
                           "body_inertia": model.body_inertia[s["body"]].copy()} for s in self.slots]
        self.reset()

    # ---- state -------------------------------------------------------------------------------------------
    def reset(self) -> None:
        for n in range(len(self.slots)):
            self._park(n)
        self.held: dict[int, dict] = {}                  # slot -> {proxy k, offset}
        self.contact_force = np.zeros((len(self.slots), 3))
        self.contact_point = np.zeros((len(self.slots), 3))
        self.contact_body = np.full(len(self.slots), -1)
        self.saturated = np.zeros(len(self.slots), dtype=bool)

    def _park(self, n: int) -> None:
        """Parking is canonical: every model field a spawn may change goes back to its compiled value, so a parked slot
        is identical however it got there (live, refused spawn, replay)."""
        s, m, d = self.slots[n], self.m, self.d
        s["id"], s["spec"] = None, None
        g, b = s["geom"], s["body"]
        for field, val in self._defaults[n].items():
            getattr(m, field)[g if field.startswith("geom") else b] = val
        m.geom_contype[s["geom"]] = m.geom_conaffinity[s["geom"]] = 0
        m.body_contype[s["body"]] = m.body_conaffinity[s["body"]] = 0     # MuJoCo's per-body broadphase filter (OR of its geoms)
        m.body_gravcomp[s["body"]] = 1.0
        d.qpos[s["qadr"]:s["qadr"] + 7] = [*s["park"], 1.0, 0.0, 0.0, 0.0]
        d.qvel[s["dadr"]:s["dadr"] + 6] = 0.0
        d.xfrc_applied[s["body"], :] = 0.0

    def slot_of(self, object_id: str) -> int | None:
        return next((n for n, s in enumerate(self.slots) if s["id"] == object_id), None)

    def active(self) -> list[int]:
        return [n for n, s in enumerate(self.slots) if s["id"] is not None]

    def free_slot(self, shape: str) -> int | None:
        return next((n for n, s in enumerate(self.slots) if s["shape"] == shape and s["id"] is None), None)

    def position(self, n: int) -> np.ndarray:
        a = self.slots[n]["qadr"]
        return self.d.qpos[a:a + 3].copy()

    def velocity(self, n: int) -> np.ndarray:
        a = self.slots[n]["dadr"]
        return self.d.qvel[a:a + 3].copy()

    # ---- spawn / despawn (applied at a step boundary from journalled numbers) -------------------------------
    def spawn(self, n: int, obj: dict, pos: list[float], quat_wxyz: list[float]) -> None:
        s, m, d = self.slots[n], self.m, self.d
        size = [float(x) for x in obj["size_m"]]
        mass = float(obj["mass_kg"])
        gsize = (size + [0.0, 0.0])[:3] if s["shape"] != "box" else size
        m.geom_size[s["geom"]] = gsize
        m.geom_rbound[s["geom"]] = _rbound(s["shape"], size)
        m.geom_aabb[s["geom"]] = _aabb(s["shape"], size)
        m.geom_friction[s["geom"]] = [float(obj.get("friction_mu", 1.0)), 0.005, 0.0001]
        m.body_mass[s["body"]] = mass
        m.body_inertia[s["body"]] = _inertia(s["shape"], size, mass)
        m.body_gravcomp[s["body"]] = 0.0
        m.geom_contype[s["geom"]], m.geom_conaffinity[s["geom"]] = OBJ_CONTYPE, OBJ_CONAFFINITY
        m.body_contype[s["body"]], m.body_conaffinity[s["body"]] = OBJ_CONTYPE, OBJ_CONAFFINITY
        m.geom_rgba[s["geom"]] = obj.get("rgba", [0.95, 0.55, 0.15, 1.0])
        d.qpos[s["qadr"]:s["qadr"] + 7] = [*pos, *quat_wxyz]
        d.qvel[s["dadr"]:s["dadr"] + 6] = 0.0
        s["id"], s["spec"] = obj["id"], dict(obj)

    def despawn(self, n: int) -> None:
        self.held.pop(n, None)
        self._park(n)

    def overlaps(self, n: int, obj: dict, pos, quat) -> str | None:
        """Would slot n, placed with `obj` at pos/quat, overlap the robot, the floor or another object? Evaluated on a
        scratch copy of the state with the slot's model fields set temporarily and restored: the live state is never
        touched, so a session replayed without this check stays bit-identical."""
        m, s = self.m, self.slots[n]
        g, b = s["geom"], s["body"]
        saved = {f: getattr(m, f)[g].copy() for f in ("geom_size", "geom_aabb")}
        saved_scalar = (float(m.geom_rbound[g]), int(m.geom_contype[g]), int(m.geom_conaffinity[g]))
        size = [float(x) for x in obj["size_m"]]
        try:
            m.geom_size[g] = (size + [0.0, 0.0])[:3] if s["shape"] != "box" else size
            m.geom_aabb[g] = _aabb(s["shape"], size)
            m.geom_rbound[g] = _rbound(s["shape"], size)
            m.geom_contype[g], m.geom_conaffinity[g] = OBJ_CONTYPE, OBJ_CONAFFINITY
            d2 = mujoco.MjData(m)
            d2.qpos[:] = self.d.qpos
            d2.qpos[s["qadr"]:s["qadr"] + 7] = [*pos, *quat]
            mujoco.mj_kinematics(m, d2)
            for other in range(m.ngeom):
                if other == g or other in self._slot_of_geom and self.slots[self._slot_of_geom[other]]["id"] is None:
                    continue
                if not ((OBJ_CONTYPE & m.geom_conaffinity[other]) or (m.geom_contype[other] & OBJ_CONAFFINITY)):
                    continue
                if mujoco.mj_geomDistance(m, d2, g, other, 0.01, None) < 0:
                    ob = int(m.geom_bodyid[other])
                    return "the floor" if ob == 0 else (mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, ob) or "a body")
            return None
        finally:
            for f, v in saved.items():
                getattr(m, f)[g] = v
            m.geom_rbound[g], m.geom_contype[g], m.geom_conaffinity[g] = saved_scalar

    # ---- grasp ------------------------------------------------------------------------------------------
    def nearest(self, point: np.ndarray, own_radius: float = 0.0) -> tuple[int | None, float]:
        """Nearest free object and the surface gap: centre distance minus the object's bounding radius and the proxy's."""
        best, bn = float("inf"), None
        for n in self.active():
            if n in self.held:
                continue
            gap = float(np.linalg.norm(self.position(n) - point)) - float(self.m.geom_rbound[self.slots[n]["geom"]]) - own_radius
            if gap < best:
                best, bn = gap, n
        return bn, best

    def nearest_in_reach(self, point: np.ndarray, reach: float, own_radius: float = 0.0) -> int | None:
        n, gap = self.nearest(point, own_radius)
        return n if gap <= reach else None

    def grab(self, n: int, k: int, offset: list[float]) -> None:
        self.held[n] = {"proxy": k, "offset": np.asarray(offset, dtype=float)}

    def release(self, n: int, velocity: list[float] | None) -> None:
        self.held.pop(n, None)
        if velocity is not None:
            a = self.slots[n]["dadr"]
            self.d.qvel[a:a + 3] = velocity
        self.d.xfrc_applied[self.slots[n]["body"], :] = 0.0

    def held_by(self, k: int) -> int | None:
        return next((n for n, h in self.held.items() if h["proxy"] == k), None)

    # ---- every substep (after the proxies have set their coupling forces) ---------------------------------
    def before_substep(self) -> None:
        d, P = self.d, self.proxies
        for n in self.active():
            d.xfrc_applied[self.slots[n]["body"], :] = 0.0
        for n, h in self.held.items():
            k = h["proxy"]
            s = self.slots[n]
            x = self.position(n)
            v = self.velocity(n)
            anchor = P.position(k) + h["offset"]
            vp = d.qvel[P.dadr[k]:P.dadr[k] + 3]
            f = self.k * (anchor - x) + self.c * (vp - v)
            fn = float(np.linalg.norm(f))
            if fn > self.fmax:
                f *= self.fmax / fn
                self.saturated[n] = True
            w = d.qvel[s["dadr"] + 3:s["dadr"] + 6]                 # free joint: angular velocity in the BODY frame
            d.xfrc_applied[s["body"], :3] = f
            if self.legacy_spin:
                d.xfrc_applied[s["body"], 3:] = -self.rot_damping * w
            else:
                R = d.xmat[s["body"]].reshape(3, 3)
                c = min(self.rot_damping, 0.5 * float(self.m.body_inertia[s["body"]].min()) / (self.control_dt / self.substeps))
                d.xfrc_applied[s["body"], 3:] = -c * (R @ w)       # world-frame torque opposing the world-frame spin
            d.xfrc_applied[P.body[k], :3] -= f                  # the hand (proxy) carries the object: equal and opposite

    def after_substep(self) -> None:
        m, d = self.m, self.d
        f6 = np.zeros(6)
        for i in range(d.ncon):
            con = d.contact[i]
            g1, g2 = int(con.geom1), int(con.geom2)
            if g1 in self._slot_of_geom and self._robot_geom[g2]:
                n, rg, sign = self._slot_of_geom[g1], g2, 1.0
            elif g2 in self._slot_of_geom and self._robot_geom[g1]:
                n, rg, sign = self._slot_of_geom[g2], g1, -1.0
            else:
                continue
            mujoco.mj_contactForce(m, d, i, f6)
            fw = sign * (con.frame.reshape(3, 3).T @ f6[:3])
            self.contact_force[n] += fw / self.substeps
            self.contact_point[n] = con.pos
            self.contact_body[n] = m.geom_bodyid[rg]

    def begin_step(self) -> None:
        self.contact_force[:] = 0.0
        self.contact_body[:] = -1
        self.saturated[:] = False

    def end_step(self) -> None:
        for n in self.active():
            if n not in self.held:
                self.d.xfrc_applied[self.slots[n]["body"], :] = 0.0

    def snapshot(self) -> list[dict]:
        out = []
        for n in self.active():
            s = self.slots[n]
            a = s["qadr"]
            out.append({"object_id": s["id"], "shape": s["shape"], "size_m": s["spec"]["size_m"], "mass_kg": s["spec"]["mass_kg"],
                        "position_m": [round(float(x), 5) for x in self.d.qpos[a:a + 3]],
                        "orientation_wxyz": [round(float(x), 5) for x in self.d.qpos[a + 3:a + 7]],
                        "held_by": self.proxies.ids[self.held[n]["proxy"]] if n in self.held else None,
                        "saturated": bool(self.saturated[n]), "rgba": s["spec"].get("rgba"),
                        "contact_force_est_n": [round(float(x), 4) for x in self.contact_force[n]]})
        return out


def palm_pose(hand: dict) -> tuple[list[float], list[float]] | None:
    """Palm centre and orientation (W) from a HandInput sample: mean of the wrist and the five metacarpals, pushed 1 cm
    out of the palm (WebXR joint frames: +Y points out of the back of the hand). None if any of those joints is missing."""
    jp, jo = hand.get("joint_positions_m") or [], hand.get("joint_orientations_wxyz") or []
    idx = (0, 1, 5, 10, 15, 20)
    if len(jp) != 25 or any(jp[i] is None for i in idx) or jo[10] is None:
        return None
    c = np.mean([jp[i] for i in idx], axis=0)
    w, x, y, z = jo[10]
    out_of_back = np.array([2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)])    # rotate +Y
    p = c - 0.01 * out_of_back
    return [float(v) for v in p], [float(v) for v in jo[10]]


def add_scenario_objects(spec: mujoco.MjSpec, objects: list[dict]) -> None:
    """Scripted runs (M-09): compile validated world-placed ObjectSpecs into the model, after the robot. Dynamic
    objects get a free joint; static ones are fixed geoms. Bodies are named sobj:<id> (journal and replay view)."""
    for o in objects:
        size = [float(x) for x in o["size_m"]]
        gsize = size if o["shape"] == "box" else (size + [0.0, 0.0])[:3]
        pose = o["placement"]["pose"]
        if o.get("dynamic", True):
            b = spec.worldbody.add_body()
            b.name = f"sobj:{o['id']}"
            b.pos, b.quat = list(pose["position_m"]), list(pose["orientation_wxyz"])
            b.explicitinertial = True
            b.mass = float(o["mass_kg"])
            b.inertia = list(_inertia(o["shape"], size, float(o["mass_kg"])))
            b.ipos, b.iquat = [0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]
            j = b.add_freejoint()
            j.name = f"sobj:{o['id']}:free"
            parent = b
        else:
            parent = spec.worldbody
        g = parent.add_geom()
        g.name = f"sobj:{o['id']}:geom"
        g.type = SHAPE_TYPE[o["shape"]]
        g.size = gsize
        if not o.get("dynamic", True):
            g.pos, g.quat = list(pose["position_m"]), list(pose["orientation_wxyz"])
        g.contype, g.conaffinity = 1, 1
        g.condim = 3
        g.friction = [float(o.get("friction_mu", 1.0)), 0.005, 0.0001]
        g.rgba = o.get("rgba", [0.95, 0.55, 0.15, 1.0])
