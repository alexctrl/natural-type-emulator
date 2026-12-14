"""SPEC-004 — HTTP API behaviour."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from natural_type import __version__
from natural_type.backends import RecordingBackend
from natural_type.engine import JobManager
from natural_type.server import MAX_TEXT, create_app

TOKEN = "s3cret-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def backend():
    return RecordingBackend()


@pytest.fixture
def manager(backend):
    return JobManager(lambda: backend, time_scale=0)


@pytest.fixture
def client(manager):
    return TestClient(create_app(manager, TOKEN))


def wait_done(client, timeout=10):
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get("/api/v1/jobs/current", headers=AUTH).json()
        if job["state"] in ("completed", "cancelled", "failed"):
            return job
        time.sleep(0.01)
    raise AssertionError("job did not finish")


PROTECTED = [
    ("get", "/api/v1/profiles", None),
    ("post", "/api/v1/preview", {"text": "hi"}),
    ("post", "/api/v1/jobs", {"text": "hi"}),
    ("get", "/api/v1/jobs/current", None),
    ("post", "/api/v1/jobs/current/pause", None),
    ("post", "/api/v1/jobs/current/resume", None),
    ("post", "/api/v1/jobs/current/cancel", None),
]


@pytest.mark.req("REQ-API-002")
@pytest.mark.parametrize("method,path,body", PROTECTED)
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}])
def test_auth_required(client, backend, method, path, body, headers):
    res = client.request(method, path, json=body, headers=headers)
    assert res.status_code == 401
    assert res.headers["www-authenticate"] == "Bearer"
    assert backend.events == []


@pytest.mark.req("REQ-API-002")
def test_no_token_means_no_auth(manager):
    client = TestClient(create_app(manager, None))
    assert client.get("/api/v1/profiles").status_code == 200


@pytest.mark.req("REQ-API-003")
@pytest.mark.parametrize(
    "body",
    [
        {"text": ""},
        {"text": "x" * (MAX_TEXT + 1)},
        {"text": "hi", "preset": "turbo"},
        {"text": "hi", "overrides": {"nonsense": 1}},
        {"text": "hi", "overrides": {"wpm": 1000}},
        {"text": "hi", "overrides": {"error_rate": -0.1}},
        {"text": "hi", "overrides": {"error_weights": {"typo": 1}}},
        {"text": "hi", "start_delay": -1},
        {"text": "hi", "start_delay": 61},
        {"text": "hi", "unexpected": True},
        {},
    ],
)
@pytest.mark.parametrize("path", ["/api/v1/jobs", "/api/v1/preview"])
def test_validation(client, backend, path, body):
    # For /preview, any start_delay is an unknown field and is rejected too.
    res = client.post(path, json=body, headers=AUTH)
    assert res.status_code == 422, res.text
    assert backend.events == []


@pytest.mark.req("REQ-API-003")
def test_max_length_text_accepted(client):
    res = client.post("/api/v1/preview", json={"text": "a" * MAX_TEXT}, headers=AUTH)
    assert res.status_code == 200


@pytest.mark.req("REQ-API-004")
def test_job_lifecycle(client, backend):
    for action in ("pause", "resume", "cancel"):
        assert client.post(f"/api/v1/jobs/current/{action}", headers=AUTH).status_code == 404
    assert client.get("/api/v1/jobs/current", headers=AUTH).status_code == 404

    res = client.post(
        "/api/v1/jobs", json={"text": "Hello, world.", "start_delay": 0, "seed": 1}, headers=AUTH
    )
    assert res.status_code == 201
    job = wait_done(client)
    assert job["state"] == "completed"
    assert backend.text() == "Hello, world."
    # Terminal job: control endpoints conflict.
    for action in ("pause", "resume", "cancel"):
        assert client.post(f"/api/v1/jobs/current/{action}", headers=AUTH).status_code == 409


@pytest.mark.req("REQ-API-004")
def test_conflict_while_active(backend):
    client = TestClient(create_app(JobManager(lambda: backend, time_scale=1), TOKEN))
    body = {"text": "slow", "start_delay": 60}
    assert client.post("/api/v1/jobs", json=body, headers=AUTH).status_code == 201
    assert client.post("/api/v1/jobs", json=body, headers=AUTH).status_code == 409
    paused = client.post("/api/v1/jobs/current/pause", headers=AUTH)
    assert paused.status_code == 200 and paused.json()["state"] == "paused"
    assert client.post("/api/v1/jobs/current/pause", headers=AUTH).status_code == 409
    resumed = client.post("/api/v1/jobs/current/resume", headers=AUTH)
    assert resumed.json()["state"] == "pending"
    assert client.post("/api/v1/jobs/current/cancel", headers=AUTH).json()["state"] in (
        "pending",
        "cancelled",
    )
    assert wait_done(client)["state"] == "cancelled"


@pytest.mark.req("REQ-API-005")
def test_preview(client, backend):
    body = {"text": "The quick brown fox.", "preset": "fast", "overrides": {"wpm": 70}, "seed": 3}
    res = client.post("/api/v1/preview", json=body, headers=AUTH)
    assert res.status_code == 200
    data = res.json()
    assert data["total_chars"] == 20
    assert data["keystrokes"] >= 20
    assert data["estimated_duration_seconds"] > 0
    assert data["profile"]["wpm"] == 70
    assert data["profile"]["error_rate"] == 0.015  # from the "fast" preset
    assert {"backspaces", "errors"} <= data.keys()
    assert backend.events == []
    # Deterministic for a seed.
    assert client.post("/api/v1/preview", json=body, headers=AUTH).json() == data


@pytest.mark.req("REQ-API-005")
def test_partial_error_weights_merge(client):
    body = {"text": "hi", "overrides": {"error_weights": {"case": 0}}}
    weights = client.post("/api/v1/preview", json=body, headers=AUTH).json()["profile"]["error_weights"]
    assert weights["case"] == 0 and weights["substitution"] > 0


@pytest.mark.req("REQ-API-006")
def test_health_is_public(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "version": __version__}


@pytest.mark.req("REQ-API-007")
def test_ui_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")
    assert "Natural Type Emulator" in res.text
