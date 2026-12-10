"""Robot visual scene for the browser, exported from the SAME compiled model the physics uses.

The browser draws body poses streamed or replayed from the host; it never simulates (ADR-0003).
Meshes are Pollen Robotics' Microduck STL files (CC BY-NC-SA 4.0) as compiled by MuJoCo; the client shows
the attribution. Nothing here is written to disk.
"""
from __future__ import annotations

from functools import lru_cache

import mujoco
import numpy as np

from ..robots import registry

ATTRIBUTION = {
    "microduck": "Microduck 3D model (c) Pollen Robotics, CC BY-NC-SA 4.0 - github.com/pollen-robotics/microduck_rl. Simulation: MuJoCo. Policies: Pollen Robotics (Apache-2.0).",
    "unitree_g1": "Unitree G1 model and pre-trained policy (c) Unitree Robotics, BSD-3-Clause - github.com/unitreerobotics/unitree_rl_gym. Simulation: MuJoCo.",
    "unitree_go2": "Unitree Go2 model (c) Unitree Robotics, BSD-3-Clause (MuJoCo Menagerie copy); policies (c) Helpforce AI, Apache-2.0 - github.com/Helpforce-AI/policy-crosscheck. Simulation: MuJoCo.",
}


@lru_cache(maxsize=None)
def scene_payload(robot_id: str = "microduck") -> tuple[dict, bytes]:
    robot = registry.get(robot_id)
    VISUAL_GROUP = robot.VISUAL_GROUP
    sim = robot.build_sim(robot.robot_manifest()["mjcf_entry"], robot.DEFAULT_ACTUATOR)
    m = sim.model
    blob = bytearray()
    meshes: dict[int, dict] = {}

    def add_mesh(mid: int) -> dict:
        if mid in meshes:
            return meshes[mid]
        va, vn = m.mesh_vertadr[mid], m.mesh_vertnum[mid]
        fa, fn = m.mesh_faceadr[mid], m.mesh_facenum[mid]
        verts = np.asarray(m.mesh_vert[va:va + vn], dtype=np.float32)
        faces = np.asarray(m.mesh_face[fa:fa + fn], dtype=np.uint32)
        info = {"id": int(mid), "name": mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_MESH, mid),
                "vert_offset": len(blob), "vert_count": int(vn)}
        blob.extend(verts.tobytes())
        info["face_offset"] = len(blob)
        info["face_count"] = int(fn)
        blob.extend(faces.tobytes())
        meshes[mid] = info
        return info

    geoms = []
    for g in range(m.ngeom):
        is_floor = g == sim.floor_geom
        if not is_floor and int(m.geom_group[g]) != VISUAL_GROUP:
            continue
        entry = {"body": int(m.geom_bodyid[g]), "type": int(m.geom_type[g]),
                 "pos": [float(x) for x in m.geom_pos[g]], "quat_wxyz": [float(x) for x in m.geom_quat[g]],
                 "size": [float(x) for x in m.geom_size[g]], "rgba": [float(x) for x in m.geom_rgba[g]],
                 "floor": bool(is_floor)}
        if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
            entry["mesh"] = add_mesh(int(m.geom_dataid[g]))["id"]
        geoms.append(entry)
    bodies = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, i) or f"body{i}" for i in range(m.nbody)]
    duck = robot.Robot(sim, robot.DEFAULT_POLICY)
    duck.reset()                       # the pose every run starts from, so the idle view shows a standing robot
    meta = {"robot_model_id": robot.ROBOT_ID, "model_digest": robot.robot_manifest()["model_digest"],
            "bodies": bodies, "trunk_body": bodies.index(robot.TRUNK), "geoms": geoms,
            "meshes": list(meshes.values()), "blob_bytes": len(blob),
            "rest_xpos": sim.data.xpos.astype(float).round(6).tolist(),
            "rest_xquat_wxyz": sim.data.xquat.astype(float).round(6).tolist(),
            "frame": "MuJoCo world: +Z up, metres, quaternions [w,x,y,z]",
            "attribution": ATTRIBUTION.get(robot_id, ""), "stage": robot.STAGE}
    return meta, bytes(blob)
