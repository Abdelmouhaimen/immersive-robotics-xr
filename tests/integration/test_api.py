"""REQ-API: host endpoints (no external providers)."""
import time
import pytest
from fastapi.testclient import TestClient
import irsp.authors as A
from irsp.robots import microduck as R

pytestmark = pytest.mark.skipif(not R.policy_file("velstand").exists(), reason="assets not fetched")

@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(A.config, "has", lambda name: False)
    from irsp.server.app import app
    return TestClient(app)

def test_health_and_scene(client):
    h = client.get("/api/health").json()
    assert h["ok"] and h["robot"] == "microduck"
    meta = client.get("/api/robot/scene.json").json()
    assert len(meta["geoms"]) > 50 and len(meta["rest_xpos"]) == len(meta["bodies"])
    assert len(client.get("/api/robot/meshes.bin").content) == meta["blob_bytes"]

def test_rejection_is_422_with_limit(client):
    spec = [s for s in client.get("/api/scenarios").json() if s["scenario_id"] == "side-push"][0]["spec"]
    spec["perturbations"][0]["magnitude_n"] = 500
    r = client.post("/api/jobs", json={"spec": spec, "seeds": 2})
    assert r.status_code == 422 and r.json()["messages"][0]["limit"] == 15.0

def test_author_endpoint_offline(client):
    r = client.post("/api/author", json={"text": "push from the right with 4 N"}).json()
    assert r["status"] == "valid" and r["spec"]["perturbations"][0]["magnitude_n"] == 4.0

def test_job_runs_and_replays(client):
    spec = [s for s in client.get("/api/scenarios").json() if s["scenario_id"] == "side-push"][0]["spec"]
    spec["duration_s"] = 5.0
    job = client.post("/api/jobs", json={"spec": spec, "seeds": 2}).json()
    for _ in range(240):
        job = client.get(f"/api/jobs/{job['job_id']}").json()
        if job["status"] in ("done", "error"):
            break
        time.sleep(0.25)
    assert job["status"] == "done" and job["verified"] == 2
    run = client.get(f"/api/runs/{job['runs'][0]['run_id']}").json()
    assert run["replay_check"]["verdict"] == "bitwise_match" and run["trace"]["frames"] > 100
