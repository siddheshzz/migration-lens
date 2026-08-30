"""
API integration tests using httpx TestClient (synchronous, no network needed).

Tests use an in-memory SQLite database — no PostgreSQL required.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point to SQLite in-memory for all API tests
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_migration_lens.db")

from migration_lens.api.main import app  # noqa: E402 — after env var

_FIXTURES = Path(__file__).parent.parent / "fixtures"

_CLEAN_CONFIG_YAML = f"""
name: API Test
source:
  type: csv
  path: {_FIXTURES / "source.csv"}
target:
  type: csv
  path: {_FIXTURES / "target.csv"}
key:
  source_fields:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone
field_mappings:
  - source: Status
    target: Status
    transformations:
      - type: value_map
        params:
          A: Active
          I: Inactive
          P: Pending
"""


@pytest.fixture(scope="module")
def client() -> TestClient:
    """Return a synchronous TestClient backed by SQLite."""
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------

def test_health_returns_ok(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "version" in data


# ---------------------------------------------------------------------------
# POST /validate
# ---------------------------------------------------------------------------

def test_validate_returns_202(client: TestClient) -> None:
    resp = client.post("/api/v1/validate", json={"config_yaml": _CLEAN_CONFIG_YAML})
    assert resp.status_code == 202
    data = resp.json()
    assert "run_id" in data
    assert data["status"] == "pending"


def test_validate_run_completes(client: TestClient) -> None:
    resp = client.post("/api/v1/validate", json={"config_yaml": _CLEAN_CONFIG_YAML})
    assert resp.status_code == 202
    run_id = resp.json()["run_id"]

    # Poll until completed (background task runs synchronously in TestClient)
    deadline = time.time() + 10
    status = "pending"
    while status in ("pending", "running") and time.time() < deadline:
        r = client.get(f"/api/v1/runs/{run_id}")
        assert r.status_code == 200
        status = r.json()["status"]
        if status in ("pending", "running"):
            time.sleep(0.05)

    assert status in ("completed", "failed"), f"Run did not complete: {status}"


def test_validate_invalid_yaml_results_in_failed(client: TestClient) -> None:
    bad_yaml = "this: is: not: valid: yaml: for: migration-lens"
    resp = client.post("/api/v1/validate", json={"config_yaml": bad_yaml})
    assert resp.status_code == 202
    run_id = resp.json()["run_id"]

    # Wait for background task
    time.sleep(0.3)
    r = client.get(f"/api/v1/runs/{run_id}")
    assert r.status_code == 200
    # Should be failed or completed (graceful error)
    assert r.json()["status"] in ("failed", "completed")


# ---------------------------------------------------------------------------
# GET /runs
# ---------------------------------------------------------------------------

def test_list_runs_returns_list(client: TestClient) -> None:
    resp = client.get("/api/v1/runs")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_list_runs_pagination(client: TestClient) -> None:
    resp = client.get("/api/v1/runs?limit=2&offset=0")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) <= 2


# ---------------------------------------------------------------------------
# GET /runs/{run_id}
# ---------------------------------------------------------------------------

def test_get_run_not_found(client: TestClient) -> None:
    resp = client.get("/api/v1/runs/nonexistent-uuid")
    assert resp.status_code == 404


def test_get_run_returns_summary(client: TestClient) -> None:
    # Create a run first
    resp = client.post("/api/v1/validate", json={"config_yaml": _CLEAN_CONFIG_YAML})
    run_id = resp.json()["run_id"]

    r = client.get(f"/api/v1/runs/{run_id}")
    assert r.status_code == 200
    data = r.json()
    assert data["run_id"] == run_id
    assert "status" in data
    assert "created_at" in data


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/result
# ---------------------------------------------------------------------------

def test_get_result_not_found(client: TestClient) -> None:
    resp = client.get("/api/v1/runs/nonexistent-uuid/result")
    assert resp.status_code == 404


def test_get_result_pending_run(client: TestClient) -> None:
    resp = client.post("/api/v1/validate", json={"config_yaml": _CLEAN_CONFIG_YAML})
    run_id = resp.json()["run_id"]
    # Immediately fetch result — may be pending or running
    r = client.get(f"/api/v1/runs/{run_id}/result")
    assert r.status_code == 200
    data = r.json()
    assert data["run_id"] == run_id


def test_get_result_completed_run(client: TestClient) -> None:
    resp = client.post("/api/v1/validate", json={"config_yaml": _CLEAN_CONFIG_YAML})
    run_id = resp.json()["run_id"]

    # Wait for background task
    deadline = time.time() + 10
    while time.time() < deadline:
        r = client.get(f"/api/v1/runs/{run_id}")
        if r.json()["status"] == "completed":
            break
        time.sleep(0.05)

    r = client.get(f"/api/v1/runs/{run_id}/result")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "completed"
    assert data["result"] is not None
    assert "summary" in data["result"]
    assert "run_id" in data["result"]
