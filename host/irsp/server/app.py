"""Host web server: API + the web lab client (M-22). Loopback by default (ADR-0004)."""
from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .. import __version__, config
from ..paths import ROOT, RUNS, SCENARIOS
from ..robots import microduck as robot
from ..scenario import ScenarioRejected, load_scenario
from .jobs import JobManager
from .lan import STATE as _LAN, is_loopback as _is_loopback
from .scene import scene_payload

CLIENT_DIST = ROOT / "client" / "dist"
app = FastAPI(title="irsp host", version=__version__)
jobs = JobManager()


class SpecIn(BaseModel):
    spec: dict


class AuthorIn(BaseModel):
    text: str
    current: dict | None = None
    robot: str = "microduck"


class RunIn(BaseModel):
    spec: dict
    seeds: int = 16
    seed_base: int = 0
    replay_check: bool = True


def _rejection(e: ScenarioRejected) -> JSONResponse:
    return JSONResponse(status_code=422, content={"status": "rejected", "messages": e.messages})


@app.get("/api/lan")
def lan_info(request: Request):
    if not _LAN.enabled:
        return {"lan": False}
    if not _is_loopback(request.client.host if request.client else None):
        return {"lan": True}
    return {"lan": True, "https": _LAN.https, "urls": list(_LAN.urls), "code": _LAN.code}


@app.get("/api/sandbox/live")
def sandbox_live(request: Request):
    """Read-only status of open live-bench sessions, for watching a headset session from the host PC (loopback only)."""
    if not _is_loopback(request.client.host if request.client else None):
        return JSONResponse(status_code=403, content={"detail": "host only"})
    from .sandbox import CONTROL_DT, LIVE
    out = []
    for s in list(LIVE.values()):
        xr = {k: v for k, v in s.xr.items() if k in ("received", "rejected", "out_of_order", "schema_checked", "schema_failed",
                                                     "source_device", "last_error")}
        out.append({"session_id": s.session_id, "steps": s.step_n, "sim_time_s": round(s.step_n * CONTROL_DT, 2),
                    "paused": s.paused, "overruns": s.overruns, "snapshot_hz": s.snapshot_hz, "xr_input": xr,
                    "input_label": s.input_label(), "interaction_event_counts": dict(s.event_counts),
                    "pushes": s.push_summaries(), "link_stats": s.link_stats})
    return {"sessions": out}


@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__, "robot": robot.ROBOT_ID,
            "providers": {"openai": config.has("OPENAI_API_KEY"), "deepgram": config.has("DEEPGRAM_API_KEY")},
            "data_mode": "LIVE_SIMULATION"}


@app.websocket("/ws/sandbox")
async def sandbox_ws(ws: WebSocket):
    from .sandbox import run_socket
    await run_socket(ws)


@app.post("/api/sandbox/{session_id}/pushes/{push_id}/capture")
def sandbox_capture(session_id: str, push_id: str):
    """Push capture: a recorded headset push becomes a validated scenario (force_profile), ready for the Test view."""
    from .sandbox import LIVE, capture_spec, load_pushes
    rd = (RUNS / "sandbox" / session_id).resolve()
    if rd.parent != (RUNS / "sandbox").resolve():
        raise HTTPException(404, "unknown session")
    pushes = LIVE[session_id].pushes if session_id in LIVE else load_pushes(session_id)
    push = next((p for p in pushes if p["push_id"] == push_id), None)
    if push is None:
        raise HTTPException(404, "unknown push")
    try:
        return {"spec": load_scenario(capture_spec(session_id, push))}
    except ScenarioRejected as e:
        return _rejection(e)


@app.post("/api/sandbox/{session_id}/verify")
def sandbox_verify(session_id: str):
    from .sandbox import replay_session
    rd = (RUNS / "sandbox" / session_id).resolve()
    if rd.parent != (RUNS / "sandbox").resolve() or not (rd / "session.json").is_file():
        raise HTTPException(404, "unknown session")
    return replay_session(session_id)


class SuiteRunIn(BaseModel):
    policies: list[str]


class PromoteIn(BaseModel):
    confirm: bool = False
    reason: str = ""


@app.get("/api/suites")
def suites_list():
    from ..evaluation.suites import list_suites
    return list_suites()


@app.post("/api/suites/{suite_id}/run")
def suites_run(suite_id: str, body: SuiteRunIn):
    from ..evaluation.suites import SUITES
    from .jobs import run_suite
    if not (SUITES / f"{suite_id}.json").is_file():
        raise HTTPException(404, "unknown suite")
    known = {p["policy_id"]: p.get("robot_model_id", "microduck") for p in _registry()["policies"]}
    pols = [p for p in body.policies if p in known][:2]
    if not pols or len(set(pols)) != len(pols):
        raise HTTPException(422, "one or two different registered policies")
    suite = json.loads((SUITES / f"{suite_id}.json").read_text(encoding="utf-8"))
    rid = suite.get("robot_model_id") or next((sc["robot"]["robot_model_id"] for sc in suite.get("scenarios", [])
                                               if isinstance(sc, dict) and "robot" in sc), "microduck")
    wrong = [p for p in pols if known[p] != rid]
    if wrong:
        raise HTTPException(422, f"suite {suite_id} is for {rid}; {', '.join(wrong)} drive(s) another robot")
    return run_suite(jobs, suite_id, pols).public()


def _registry():
    from ..policies import registry
    return registry()


@app.get("/api/policies")
def policies_list():
    return _registry()


@app.post("/api/policies/{policy_id}/promote")
def policies_promote(policy_id: str, body: PromoteIn):
    from ..policies import promote
    if not body.confirm:
        raise HTTPException(422, "promotion is a human decision: confirm=true is required")
    try:
        return promote(policy_id, "human (web lab)", body.reason)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/api/library")
def library():
    from ..evaluation.library import failures
    return failures()


class ProbeIn(BaseModel):
    spec: dict
    params: list[dict]
    generations: int = 5
    popsize: int = 10


class GoalIn(BaseModel):
    goal: str
    robot: str = "microduck"


class ChallengeIn(BaseModel):
    rounds: int = 3
    hard: bool = False
    policy: str | None = None
    robot: str = "microduck"


class RoundIn(BaseModel):
    text: str


class AuditIn(BaseModel):
    description: str
    robot: str = "microduck"


def _known_robot(rid: str):
    from ..robots import registry as robots
    if rid not in robots.MODULES:
        raise HTTPException(422, f"unknown robot {rid!r}")
    return robots.get(rid)


def _short(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def _need_openai():
    if not config.has("OPENAI_API_KEY"):
        raise HTTPException(503, "this mode needs the OpenAI key")


@app.post("/api/probe")
def probe_route(body: ProbeIn):
    from ..adversary.search import probe
    from .jobs import adversary_job
    try:
        spec = load_scenario(body.spec)
    except ScenarioRejected as e:
        return _rejection(e)
    params = [{"pointer": str(p["pointer"]), "lo": float(p["lo"]), "hi": float(p["hi"]), "label": str(p.get("label", p["pointer"])),
               "integer": bool(p.get("integer", False))} for p in body.params[:3]]
    if not params or not 1 <= body.generations <= 10 or not 4 <= body.popsize <= 16:
        raise HTTPException(422, "1-3 params, 1-10 generations, population 4-16")
    return adversary_job(jobs, "probe", f"Single-knob search: {', '.join(p['label'] for p in params)}", spec,
                         lambda job: probe(job, spec, params, popsize=body.popsize, generations=body.generations)).public()


@app.post("/api/autopilot")
def autopilot_route(body: GoalIn):
    from ..adversary.autopilot import run_autopilot
    from .jobs import adversary_job
    _need_openai()
    _known_robot(body.robot)
    return adversary_job(jobs, "autopilot", f"Automated probing: {_short(body.goal, 60)}", None,
                         lambda job: run_autopilot(job, body.goal, robot_id=body.robot)).public()


@app.post("/api/challenge")
def challenge_new(body: ChallengeIn):
    from ..adversary.challenge import new_challenge
    from .jobs import adversary_job
    _need_openai()
    R = _known_robot(body.robot)
    pol = body.policy or (_registry()["live"] if body.robot == "microduck" else R.DEFAULT_POLICY)
    from ..robots import registry as robots
    try:
        owner = robots.robot_of_policy(pol)
    except FileNotFoundError:
        raise HTTPException(422, f"unknown policy {pol!r}")
    if owner != body.robot:
        raise HTTPException(422, f"policy {pol!r} does not drive {body.robot!r}")
    if not 1 <= body.rounds <= 5:
        raise HTTPException(422, "1-5 rounds")
    return adversary_job(jobs, "challenge", f"Matched challenge ({'hard' if body.hard else 'normal'}, {body.rounds} rounds)", None,
                         lambda job: new_challenge(job, body.rounds, body.hard, pol)).public()


@app.post("/api/challenge/{challenge_id}/round")
def challenge_round(challenge_id: str, body: RoundIn):
    from ..adversary.challenge import CHALLENGES, play_round
    from .jobs import adversary_job
    if challenge_id not in CHALLENGES:
        raise HTTPException(404, "unknown challenge")
    return adversary_job(jobs, "challenge", "Matched challenge round", None, lambda job: play_round(job, challenge_id, body.text)).public()


@app.post("/api/audit")
def audit_route(body: AuditIn):
    from ..adversary.audit import run_audit
    from .jobs import adversary_job
    _need_openai()
    _known_robot(body.robot)
    return adversary_job(jobs, "audit", f"Context audit: {_short(body.description, 50)}", None,
                         lambda job: run_audit(job, body.description, robot_id=body.robot)).public()


class TrainIn(BaseModel):
    spec: dict
    iterations: int = 30
    num_envs: int = 64


@app.get("/api/train/status")
def train_status():
    from ..training.retrain import PARENT, available
    ok, why = available()
    return {"available": ok, "detail": why, "parent": PARENT, "seconds_per_iteration_estimate_per_64_envs": 28}


@app.post("/api/train")
def train_route(body: TrainIn):
    from ..training.retrain import available, overrides_for
    from .jobs import train_job
    ok, why = available()
    if not ok:
        raise HTTPException(503, why)
    try:
        spec = load_scenario(body.spec)
        overrides_for(spec)
    except ScenarioRejected as e:
        return _rejection(e)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if not 1 <= body.iterations <= 200 or not 8 <= body.num_envs <= 256:
        raise HTTPException(422, "1-200 iterations, 8-256 envs")
    return train_job(jobs, spec, body.iterations, body.num_envs).public()


@app.get("/api/jobs/{job_id}/bundle.zip")
def job_bundle(job_id: str):
    from ..evaluation.bundles import export
    j = jobs.jobs.get(job_id)
    if not j or j.status != "done":
        raise HTTPException(404, "unknown or unfinished job")
    data = export([m["run_id"] for m in j.manifests], j.report, j.title)
    return Response(content=data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="bundle-{job_id[:8]}.zip"'})


@app.get("/api/jobs/{job_id}/share.html")
def job_share(job_id: str):
    from fastapi.responses import HTMLResponse
    from ..evaluation.bundles import share_page
    j = jobs.jobs.get(job_id)
    if not j or j.status != "done" or not j.report:
        raise HTTPException(404, "unknown or unfinished evaluation job")
    return HTMLResponse(share_page(j.public()), headers={"Content-Disposition": f'attachment; filename="report-{job_id[:8]}.html"'})


@app.get("/api/ledger")
def ledger():
    from ..authors import usage_today
    return usage_today()


@app.get("/api/robot")
def robot_info(robot: str = "microduck"):
    from ..policies import registry as policy_registry
    from ..robots import registry
    try:
        R = registry.get(robot)
        man = R.robot_manifest()
    except (KeyError, FileNotFoundError):
        raise HTTPException(404, f"unknown or not fetched robot {robot!r}")
    pols = [p["policy_id"] for p in policy_registry()["policies"] if p.get("robot_model_id", "microduck") == robot]
    return {"robot_model_id": man["robot_model_id"], "display_name": man["display_name"],
            "bounds_profile": man["bounds_profile"], "fall_detector": man["fall_detector"],
            "physical": man["physical"], "policies": pols, "default_policy": R.DEFAULT_POLICY, "stage": R.STAGE, "trunk": R.TRUNK,
            "policy_notes": {p: R.policy_manifest(p)["display_name"] for p in pols}}


@app.get("/api/robots")
def robots_list():
    from ..robots import registry
    return {"robots": registry.available()}


@app.get("/api/robot/scene.json")
def robot_scene(robot: str = "microduck"):
    from ..robots import registry
    if robot not in registry.MODULES:
        raise HTTPException(404, "unknown robot")
    meta, _ = scene_payload(robot)
    return meta


@app.get("/api/robot/meshes.bin")
def robot_meshes(robot: str = "microduck"):
    from ..robots import registry
    if robot not in registry.MODULES:
        raise HTTPException(404, "unknown robot")
    _, blob = scene_payload(robot)
    return Response(blob, media_type="application/octet-stream")


@app.get("/api/scenarios")
def scenarios():
    out = []
    for p in sorted((SCENARIOS / "examples").glob("*.json")):
        d = json.loads(p.read_text())
        out.append({"scenario_id": d["scenario_id"], "title": d["title"], "intent_text": d.get("intent_text", ""), "spec": d})
    return out


@app.post("/api/scenario/validate")
def validate_spec(body: SpecIn):
    try:
        return {"status": "valid", "spec": load_scenario(body.spec)}
    except ScenarioRejected as e:
        return _rejection(e)


@app.post("/api/author")
def author_route(body: AuthorIn):
    from ..authors import author
    from ..robots import registry
    if body.robot not in registry.MODULES:
        raise HTTPException(404, "unknown robot")
    return author(body.text, body.robot)


@app.post("/api/places")
async def places(request: Request, robot: str = "microduck"):
    from ..authors.places import place
    img = await request.body()
    mime = request.headers.get("content-type", "image/jpeg")
    if not img or len(img) > 8 * 1024 * 1024 or mime not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(422, "send a JPEG, PNG or WebP image under 8 MiB")
    _known_robot(robot)
    try:
        return place(img, mime, robot)
    except Exception as e:
        raise HTTPException(502, f"place reading failed: {type(e).__name__}: {str(e)[:160]}")


class SpeakIn(BaseModel):
    text: str


@app.post("/api/voice/transcribe")
async def voice_transcribe(request: Request):
    from ..authors.voice import transcribe
    audio = await request.body()
    if not audio or len(audio) > 8 * 1024 * 1024:
        raise HTTPException(422, "audio must be between 1 byte and 8 MiB")
    try:
        return transcribe(audio, request.headers.get("content-type", "audio/webm"))
    except Exception as e:
        print(f"speech-to-text failed: {type(e).__name__}: {str(e)[:200]}", flush=True)
        raise HTTPException(502 if "cap" not in str(e) else 429, f"speech-to-text failed: {str(e)[:200] if isinstance(e, RuntimeError) else type(e).__name__}")


@app.post("/api/voice/speak")
def voice_speak(body: SpeakIn):
    from ..authors.voice import speak
    try:
        return Response(content=speak(body.text), media_type="audio/mpeg")
    except Exception as e:
        raise HTTPException(502 if "cap" not in str(e) else 429, f"text-to-speech failed: {e if 'cap' in str(e) else type(e).__name__}")


@app.post("/api/jobs")
def submit(body: RunIn):
    try:
        spec = load_scenario(body.spec)
    except ScenarioRejected as e:
        return _rejection(e)
    if not 1 <= body.seeds <= 64:
        raise HTTPException(422, "seeds must be between 1 and 64")
    job = jobs.submit(spec, list(range(body.seed_base, body.seed_base + body.seeds)), body.replay_check)
    return job.public()


class CompareIn(BaseModel):
    spec: dict
    baseline: str = "velstand"
    candidate: str = "velstand_665ae4eb"
    seeds: int = 16


class MarginIn(BaseModel):
    spec: dict
    pointer: str
    values: list[float]
    seeds: int = 16


@app.post("/api/compare")
def compare(body: CompareIn):
    try:
        spec = load_scenario(body.spec)
    except ScenarioRejected as e:
        return _rejection(e)
    known = {"velstand", "velstand_665ae4eb", "alpha_walking"} | set(_registry_ids())
    if body.baseline not in known or body.candidate not in known or body.baseline == body.candidate:
        raise HTTPException(422, "choose two different registered policies")
    if not 2 <= body.seeds <= 64:
        raise HTTPException(422, "seeds must be between 2 and 64")
    from ..robots import registry as robots
    rid = spec["robot"]["robot_model_id"]
    wrong = [p for p in (body.baseline, body.candidate) if robots.robot_of_policy(p) != rid]
    if wrong:
        raise HTTPException(422, f"this test is for {rid}; {', '.join(wrong)} drive(s) another robot")
    return jobs.compare(spec, list(range(body.seeds)), body.baseline, body.candidate).public()


@app.post("/api/margin")
def margin(body: MarginIn):
    try:
        load_scenario(body.spec)
    except ScenarioRejected as e:
        return _rejection(e)
    if not 2 <= len(body.values) <= 16 or not 2 <= body.seeds <= 32:
        raise HTTPException(422, "2-16 values and 2-32 seeds")
    return jobs.margin(body.spec, body.pointer, sorted(body.values), list(range(body.seeds))).public()


def _registry_ids() -> list[str]:
    try:
        from ..policies import registry
        return [p["policy_id"] for p in registry()["policies"]]
    except Exception:
        return []


class ProtocolRunIn(BaseModel):
    sessions: list[str] = []
    device: dict | None = None


@app.get("/api/protocol")
def protocol_list():
    from ..evaluation.protocol import PROTOCOL, list_reports
    return {"protocol": PROTOCOL, "reports": list_reports()}


@app.get("/api/protocol/{report_id}")
def protocol_get(report_id: str):
    from ..evaluation.protocol import load_report, render_markdown
    try:
        r = load_report(report_id)
    except FileNotFoundError:
        raise HTTPException(404, "unknown protocol report")
    return {"report": r, "markdown": render_markdown(r)}


@app.post("/api/protocol/run")
def protocol_run(body: ProtocolRunIn, request: Request):
    """Run the first-demonstration protocol (host only: it takes a few minutes of all CPU cores)."""
    if not _is_loopback(request.client.host if request.client else None):
        raise HTTPException(403, "the protocol can only be started on the host computer")
    from ..evaluation.protocol import load_session, run_protocol
    for sid in body.sessions:
        try:
            load_session(sid)
        except (FileNotFoundError, ValueError):
            raise HTTPException(404, f"no saved live-bench session {sid}")

    def fn(job):
        def progress(label, done, total):
            job.phase, job.done, job.total = label, done, total
        r = run_protocol(body.sessions, device=body.device, progress=progress)
        job.result = {"protocol_report_id": r["protocol_report_id"], "proof_level": r["proof_level"],
                      "statuses": {m["id"]: m["status"] for m in r["success_measures"]}}
    return jobs.start("protocol", "First-demonstration protocol", None, 0, fn).public()


@app.get("/api/sandbox/sessions")
def sandbox_sessions(limit: int = 20):
    """Saved live-bench sessions, newest first, with what the protocol needs to pick them."""
    out = []
    root = RUNS / "sandbox"
    for d in sorted(root.glob("*/session.json"), key=lambda f: f.stat().st_mtime, reverse=True)[:max(1, min(limit, 200))]:
        try:
            r = json.loads(d.read_text())
        except ValueError:
            continue
        trials = r.get("protocol_trials", [])
        out.append({"session_id": r["session_id"], "saved_at": r.get("saved_at"), "steps": r["steps"],
                    "source_device": (r.get("xr_input") or {}).get("source_device"), "pushes": r.get("pushes", 0),
                    "contact_mapping": r.get("contact_mapping"),
                    "trials": {b: sum(1 for t in trials if t["block"] == b) for b in ("D", "E")},
                    "registered": {b: sum(1 for t in trials if t["block"] == b and t["registered"]) for b in ("D", "E")}})
    return {"sessions": out}


@app.get("/api/captures")
def captures_list():
    from ..interaction.capture import list_captures
    out = list_captures()
    for c in out:                                   # live status of a retraining job started from a recording
        jid = (c.get("retrain") or {}).get("job_id")
        j = jobs.jobs.get(jid) if jid else None
        if j is not None:
            g = (j.result or {}).get("gate")
            c["retrain"] = {**c["retrain"], "status": j.status, "phase": j.phase, "done": j.done, "total": j.total,
                            "gate_passed": None if g is None else bool(g.get("passed")),
                            "candidate": ((j.result or {}).get("training") or {}).get("policy_id")}
    return {"captures": out}


@app.get("/api/captures/{capture_id}/retrain")
def capture_retrain_preview(capture_id: str):
    """What "Retrain on this recording" would train on and how (nothing starts)."""
    from ..interaction.loop_control import capture_retrain_plan
    try:
        plan = capture_retrain_plan(capture_id)
    except FileNotFoundError:
        raise HTTPException(404, "unknown capture")
    return {k: v for k, v in plan.items() if k != "spec"} | ({"scenario_id": plan["spec"]["scenario_id"], "title": plan["spec"]["title"]} if plan.get("spec") else {})


@app.post("/api/captures/{capture_id}/retrain")
def capture_retrain(capture_id: str):
    """Start retraining on a saved recording (Microduck, CPU, 40 iterations x 128 envs, then the 4-part gate). Refused
    while a headset is in VR on a live session: training uses every core and the bench would fall behind."""
    from ..interaction.capture import mark_retrain
    from ..interaction.loop_control import RETRAIN_ENVS, RETRAIN_ITERATIONS, capture_retrain_plan
    from .jobs import train_job
    from .sandbox import LIVE
    try:
        plan = capture_retrain_plan(capture_id)
    except FileNotFoundError:
        raise HTTPException(404, "unknown capture")
    if plan["problems"]:
        raise HTTPException(422, "; ".join(plan["problems"]))
    if any(s.headset_in_vr() for s in LIVE.values()):
        raise HTTPException(409, "the headset is in VR: leave VR first (training uses every core and the live bench would lag)")
    if any(j.kind == "train" and j.status not in ("done", "error") for j in jobs.jobs.values()):
        raise HTTPException(409, "a retraining job is already running")
    job = train_job(jobs, plan["spec"], RETRAIN_ITERATIONS, RETRAIN_ENVS)
    mark_retrain(capture_id, {"state": "running", "source": "desktop", "job_id": job.job_id, "scenario_id": plan["spec"]["scenario_id"],
                              "spec_digest": plan["spec"]["validation"]["spec_digest"], "stats": plan["stats"]})
    return job.public()


@app.get("/api/captures/{capture_id}/export.zip")
def capture_export(capture_id: str):
    from ..interaction.capture import export_zip
    try:
        data = export_zip(capture_id)
    except FileNotFoundError:
        raise HTTPException(404, "unknown capture")
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="capture-{capture_id[:8]}.zip"'})


@app.delete("/api/captures/{capture_id}")
def capture_delete(capture_id: str):
    from ..interaction.capture import delete
    try:
        return delete(capture_id)
    except FileNotFoundError:
        raise HTTPException(404, "unknown capture")


@app.get("/api/jobs/{job_id}")
def job(job_id: str):
    j = jobs.jobs.get(job_id)
    if not j:
        raise HTTPException(404, "unknown job")
    return j.public()


def _b64(a: np.ndarray) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=np.float32).tobytes()).decode()


@app.get("/api/runs/{run_id}")
def run(run_id: str, stride: int = 2):
    rd = (RUNS / run_id).resolve()
    if rd.parent != RUNS.resolve() or not (rd / "manifest.json").is_file():
        raise HTTPException(404, "unknown run")
    manifest = json.loads((rd / "manifest.json").read_text())
    journal = [json.loads(l) for l in (rd / "journal.jsonl").read_text().splitlines() if l.strip()]
    out = {"manifest": manifest, "journal": journal, "scenario": json.loads((rd / "scenario.json").read_text())}
    rc = rd / "replay_check.json"
    out["replay_check"] = json.loads(rc.read_text()) if rc.is_file() else {"verdict": manifest["artifacts"].get("replay_verified", "not_checked")}
    tp = rd / "trace.npz"
    if tp.is_file():
        tr = np.load(tp)
        sl = slice(None, None, max(1, stride))
        t = tr["t"][sl]
        out["trace"] = {"frames": int(len(t)), "n_bodies": int(tr["body_xpos"].shape[1]), "dt_s": float(t[1] - t[0]) if len(t) > 1 else 0.02,
                        "t": _b64(t), "body_xpos": _b64(tr["body_xpos"][sl]), "body_xquat_wxyz": _b64(tr["body_xquat"][sl]),
                        "status": tr["status"][sl].astype(int).tolist(), "force_world_n": _b64(tr["force_world_n"][sl])}
        names = [str(x) for x in tr["body_names"]] if "body_names" in tr else []
        objs = {o["id"]: o for o in (out.get("scenario") or {}).get("environment", {}).get("objects", [])}
        out["trace"]["objects"] = [{"object_id": n[5:], "body_index": i, "shape": objs[n[5:]]["shape"], "size_m": objs[n[5:]]["size_m"],
                                    "rgba": objs[n[5:]].get("rgba")} for i, n in enumerate(names) if n.startswith("sobj:") and n[5:] in objs]
    return out


_clip_lock = __import__("threading").Lock()


@app.get("/api/runs/{run_id}/clip.mp4")
def run_clip(run_id: str):
    rd = (RUNS / run_id).resolve()
    if rd.parent != RUNS.resolve() or not (rd / "manifest.json").is_file():
        raise HTTPException(404, "unknown run")
    clip = rd / "clip.mp4"
    if not clip.is_file():
        from ..evaluation.clip import render_clip
        with _clip_lock:
            if not clip.is_file():
                render_clip(run_id)
    return FileResponse(clip, media_type="video/mp4", filename=f"microduck-{run_id[:8]}.mp4")


if CLIENT_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=CLIENT_DIST / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(CLIENT_DIST / "index.html")
