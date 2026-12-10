"""Shareable video of a run (Nemesis-parity row 18). The clip is a fresh re-execution of the run from its
scenario and seed; the final-state digest is compared with the recorded one and printed in the caption."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

from ..paths import RUNS
from ..scenario import compile_plan
from ..sim.runtime import run_trial

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
STATUS_STYLE = {"stable": ("STABLE", "0x2f7d4f"), "disturbed": ("DISTURBED", "0xc98a1a"), "fallen": ("KNOCKED DOWN", "0xb3261e")}


def _esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%").replace(",", "\\,")


def render_clip(run_id: str, out: Path | None = None, width: int = 1280, height: int = 720, runs_dir: Path = RUNS) -> dict:
    os.environ.setdefault("MUJOCO_GL", "egl")
    import mujoco

    rd = runs_dir / run_id
    man = json.loads((rd / "manifest.json").read_text())
    spec = json.loads((rd / "scenario.json").read_text())
    out = Path(out or rd / "clip.mp4")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found")
    state = {"renderer": None, "cam": None, "look": None, "segments": [], "pushes": [], "ff": None}
    dt = 0.02

    def on_frame(sim, duck, k, force, status):
        if state["renderer"] is None:
            sim.model.vis.global_.offwidth = max(int(sim.model.vis.global_.offwidth), width)
            sim.model.vis.global_.offheight = max(int(sim.model.vis.global_.offheight), height)
            state["renderer"] = mujoco.Renderer(sim.model, height, width)
            cam = mujoco.MjvCamera()
            cam.type = mujoco.mjtCamera.mjCAMERA_FREE
            cam.distance, cam.azimuth, cam.elevation = 0.62, 135.0, -14.0
            state["cam"], state["look"] = cam, duck.base_pos().copy()
            vf = []
            state["ff"] = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
                                            "-r", "50", "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                                            "-pix_fmt", "yuv420p", str(out.with_suffix(".raw.mp4"))], stdin=subprocess.PIPE)
        look = state["look"]
        look += 0.12 * (duck.base_pos() - look)
        cam = state["cam"]
        cam.lookat[:] = [look[0], look[1], 0.1]
        r = state["renderer"]
        r.update_scene(sim.data, camera=cam)
        fn = float(np.linalg.norm(force))
        if fn > 1e-9:
            scn = r.scene
            if scn.ngeom < scn.maxgeom:
                tip = duck.base_pos()
                d = force / fn
                tail = tip - d * (0.06 + 0.02 * fn)
                g = scn.geoms[scn.ngeom]
                mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_ARROW, np.zeros(3), np.zeros(3), np.zeros(9), np.array([0.82, 0.29, 0.36, 1.0], dtype=np.float32))
                mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_ARROW, 0.012, tail, tip - d * 0.03)
                scn.ngeom += 1
        state["ff"].stdin.write(r.render().tobytes())
        t = (k + 1) * dt
        segs = state["segments"]
        if not segs or segs[-1][0] != status:
            segs.append([status, t - dt, t])
        else:
            segs[-1][2] = t
        if fn > 1e-9:
            pushes = state["pushes"]
            if pushes and abs(pushes[-1][2] - (t - dt)) < 1e-6:
                pushes[-1][2] = t
            else:
                pushes.append([fn, t - dt, t])

    res = run_trial(compile_plan(spec, man["seed"]), record_trace=False, frame_cb=on_frame)
    state["ff"].stdin.close()
    state["ff"].wait()
    identical = res.final_state_digest == man["artifacts"]["final_state_digest"]
    title = f"{spec['title']}  |  seed {man['seed']}  |  policy {man['policy']['policy_id']}"
    filters = [f"drawbox=x=0:y=0:w=iw:h=46:color=0xfffdf8@0.92:t=fill",
               f"drawtext=fontfile={FONT}:text='{_esc(title)}':x=18:y=14:fontsize=20:fontcolor=0x1d1e20",
               f"drawtext=fontfile={FONT_MONO}:text='t %{{eif\\:trunc(t)\\:d}}.%{{eif\\:trunc(mod(t\\,1)*100)\\:d\\:2}} s':x=w-tw-18:y=14:fontsize=20:fontcolor=0x1d1e20"]
    for status, a, b in state["segments"]:
        label, color = STATUS_STYLE[status]
        filters.append(f"drawtext=fontfile={FONT_MONO}:text='{label}':x=18:y=62:fontsize=22:fontcolor=white:box=1:boxcolor={color}@0.95:boxborderw=8:enable='between(t,{a:.2f},{b:.2f})'")
    for fn, a, b in state["pushes"]:
        filters.append(f"drawtext=fontfile={FONT_MONO}:text='scripted push {fn:.1f} N (exact)':x=18:y=104:fontsize=20:fontcolor=0xd1495b:box=1:boxcolor=0xfffdf8@0.9:boxborderw=6:enable='between(t,{a:.2f},{b + 0.4:.2f})'")
    foot = ("Physics: MuJoCo, re-executed now: " + ("identical to the recorded run" if identical else "DIFFERS from the recorded run") +
            "   |   Microduck model (c) Pollen Robotics, CC BY-NC-SA 4.0   |   simulation only")
    filters += [f"drawbox=x=0:y=ih-34:w=iw:h=34:color=0xfffdf8@0.88:t=fill",
                f"drawtext=fontfile={FONT}:text='{_esc(foot)}':x=18:y=h-25:fontsize=15:fontcolor=0x55534e"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out.with_suffix(".raw.mp4")), "-vf", ",".join(filters),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], check=True)
    out.with_suffix(".raw.mp4").unlink(missing_ok=True)
    return {"clip": str(out), "seconds": round(res.steps_executed * 0.005, 2), "identical_to_recorded": identical,
            "outcome": res.outcome}
