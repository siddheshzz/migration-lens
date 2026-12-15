"""End-to-end API tests for the web UI flow, on the bundled demo data.

upload → suggest → approve → transform → validate → result
"""

from __future__ import annotations

import csv
import io
import os
import time
from pathlib import Path

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_migration_lens.db")

from fastapi.testclient import TestClient  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def demo_files(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    import importlib.util

    spec = importlib.util.spec_from_file_location("make_demo_data", ROOT / "scripts" / "make_demo_data.py")
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod.build(tmp_path_factory.mktemp("demo"))


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    os.environ["MIGRATION_LENS_DATA_DIR"] = str(tmp_path_factory.mktemp("ws"))
    from migration_lens.api.database import create_tables
    from migration_lens.api.main import app

    create_tables()
    return TestClient(app)


def _upload(client: TestClient, path: Path) -> dict:
    with path.open("rb") as fh:
        r = client.post("/api/v1/files", files={"file": (path.name, fh, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def _approve_all(mappings: list[dict]) -> list[dict]:
    return [{**m, "status": "approved" if m["source"] else "rejected"} for m in mappings]


def test_upload_profiles_columns(client: TestClient, demo_files: tuple[Path, Path]) -> None:
    meta = _upload(client, demo_files[0])
    assert meta["rows"] == 400
    cols = {c["name"]: c for c in meta["columns"]}
    assert cols["DOB"]["shape"] == "date:%d/%m/%Y"
    assert cols["Id"]["unique"] is True
    assert cols["Fax"]["fill_rate"] < 0.1


def test_rejects_unsupported_file(client: TestClient) -> None:
    r = client.post("/api/v1/files", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400


def test_full_flow(client: TestClient, demo_files: tuple[Path, Path]) -> None:
    src, tgt = _upload(client, demo_files[0]), _upload(client, demo_files[1])

    sug = client.post(
        "/api/v1/mappings/suggest",
        json={"source_file_id": src["file_id"], "target_file_id": tgt["file_id"]},
    ).json()
    by_target = {m["target"]: m for m in sug["mappings"]}
    assert by_target["Legacy_Id__c"]["source"] == "Id"
    assert by_target["Birthdate"]["transform"]["type"] == "date_format"
    assert by_target["MobilePhone"]["transform"]["type"] == "regex_replace"
    status_tf = by_target["Member_Status__c"]["transform"]
    assert status_tf["type"] == "value_map" and status_tf["unmapped_values"] == ["X"]
    assert all(m["status"] == "suggested" for m in sug["mappings"])  # nothing auto-approved
    assert sug["key"] == {
        "source_fields": ["Id"], "target_fields": ["Legacy_Id__c"],
        "reason": sug["key"]["reason"],
    }
    assert sug["unmapped_source"] == ["Fax"]

    mappings = _approve_all(sug["mappings"])

    # Transform: 3 rows with status X are rejected with a reason.
    tr = client.post(
        "/api/v1/transform",
        json={"source_file_id": src["file_id"], "mappings": mappings, "required": ["LastName"], "object_name": "Contact"},
    ).json()
    assert tr["loaded"] == 397 and tr["rejected"] == 3
    assert "Member_Status__c" in tr["rejects"][0]["__reject_reason__"]
    load_csv = client.get(f"/api/v1/outputs/{tr['job_id']}/{tr['files']['load']}")
    assert load_csv.status_code == 200
    rows = list(csv.DictReader(io.StringIO(load_csv.text)))
    assert rows[0]["Birthdate"].count("-") == 2 and rows[0]["MobilePhone"].startswith("+91 ")

    # Validate: source vs new-org export.
    v = client.post(
        "/api/v1/validate/mapping",
        json={
            "name": "Contact",
            "source_file_id": src["file_id"],
            "target_file_id": tgt["file_id"],
            "key": {"source_fields": ["Id"], "target_fields": ["Legacy_Id__c"]},
            "mappings": mappings,
        },
    )
    assert v.status_code == 202, v.text
    run_id = v.json()["run_id"]
    for _ in range(50):
        res = client.get(f"/api/v1/runs/{run_id}/result").json()
        if res["status"] in ("completed", "failed"):
            break
        time.sleep(0.1)
    assert res["status"] == "completed", res.get("error_message")
    s = res["result"]["summary"]
    assert s["source_count"] == 400 and s["target_count"] == 397
    assert s["missing_count"] == 5 and s["extra_count"] == 2
    assert s["matched_count"] == 395
    by_type: dict[str, int] = {}
    by_field: dict[str, int] = {}
    for m in res["result"]["field_mismatches"]:
        by_type[m["mismatch_type"]] = by_type.get(m["mismatch_type"], 0) + 1
        by_field[m["field"]] = by_field.get(m["field"], 0) + 1
    assert by_field.get("Email", 0) >= 5          # mangled domains
    assert by_field.get("MailingCity") == 4       # renamed cities
    assert by_type.get("transform_failed") == 3   # status X
    assert "MobilePhone" not in by_field and "Birthdate" not in by_field  # transforms worked
    assert s["passed"] is False


def test_bad_ids_are_rejected(client: TestClient) -> None:
    assert client.get("/api/v1/files/../../etc").status_code in (400, 404)
    assert client.get("/api/v1/outputs/" + "a" * 32 + "/..%2Fsecret").status_code in (400, 404)
