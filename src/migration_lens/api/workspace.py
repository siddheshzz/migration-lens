"""
Workspace API — the endpoints the web UI drives.

Flow::

    POST /files                 upload a CSV/XLSX (source export or target export)
    POST /mappings/suggest      suggest mappings, transforms and a match key
    POST /transform             apply APPROVED mappings → load file + rejects file
    POST /validate/mapping      reconcile source vs target with the approved mapping
    GET  /outputs/{job}/{name}  download a generated file

Files live under ``MIGRATION_LENS_DATA_DIR`` (default ``./data/workspace``).
Nothing here decides PASS/FAIL or approves anything: the UI sends only the
mappings a person approved.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl
import yaml
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from migration_lens.api.database import get_db
from migration_lens.api.models import ValidationRun
from migration_lens.api.schemas import ValidateResponse
from migration_lens.engine.suggest import profile, suggest_mappings
from migration_lens.engine.transformer import build_load_file

router = APIRouter()

_ALLOWED = {".csv", ".tsv", ".xlsx"}
_ID_RE = re.compile(r"^[a-f0-9]{32}$")
_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def data_dir() -> Path:
    root = Path(os.environ.get("MIGRATION_LENS_DATA_DIR", "./data/workspace")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _file_dir(file_id: str) -> Path:
    if not _ID_RE.match(file_id):
        raise HTTPException(status_code=400, detail="Invalid file id.")
    d = data_dir() / "uploads" / file_id
    if not d.is_dir():
        raise HTTPException(status_code=404, detail=f"File '{file_id}' not found.")
    return d


def _meta(file_id: str) -> dict[str, Any]:
    return json.loads((_file_dir(file_id) / "meta.json").read_text(encoding="utf-8"))


def _read_text_frame(path: Path) -> pl.DataFrame:
    """Read every column as text so IDs and phone numbers keep leading zeros."""
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        df = pl.read_excel(path)
        return df.with_columns(pl.all().cast(pl.Utf8))
    sep = "\t" if suffix == ".tsv" else ","
    return pl.read_csv(path, separator=sep, infer_schema=False, encoding="utf8-lossy")


def _load(file_id: str) -> tuple[pl.DataFrame, dict[str, Any]]:
    meta = _meta(file_id)
    return _read_text_frame(Path(meta["path"])), meta


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class TransformSpec(BaseModel):
    type: str
    params: dict[str, Any] = Field(default_factory=dict)
    strict: bool = False


class MappingSpec(BaseModel):
    source: str | None = None
    target: str
    status: str = "suggested"
    transform: TransformSpec | None = None
    default: str | None = None
    approved_by: str | None = None


class KeySpec(BaseModel):
    source_fields: list[str]
    target_fields: list[str]


class SuggestRequest(BaseModel):
    source_file_id: str
    target_file_id: str


class TransformRequest(BaseModel):
    source_file_id: str
    mappings: list[MappingSpec]
    required: list[str] = Field(default_factory=list)
    object_name: str = "Object"


class ValidateMappingRequest(BaseModel):
    name: str
    source_file_id: str
    target_file_id: str
    key: KeySpec
    mappings: list[MappingSpec]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("/files", tags=["workspace"])
async def upload_file(file: UploadFile = File(...)) -> dict[str, Any]:
    """Store an uploaded export and return its profile."""
    name = Path(file.filename or "upload.csv").name
    suffix = Path(name).suffix.lower()
    if suffix not in _ALLOWED:
        raise HTTPException(status_code=400, detail="Upload a .csv, .tsv or .xlsx file.")
    file_id = uuid.uuid4().hex
    d = data_dir() / "uploads" / file_id
    d.mkdir(parents=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    path = d / safe
    path.write_bytes(await file.read())

    try:
        df = _read_text_frame(path)
    except Exception as exc:  # unreadable file
        raise HTTPException(status_code=400, detail=f"Could not read file: {exc}") from exc

    meta = {
        "file_id": file_id,
        "filename": name,
        "path": str(path),
        "rows": len(df),
        "columns": [p.__dict__ for p in profile(df)],
        "uploaded_at": datetime.now(UTC).isoformat(),
    }
    (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return {k: v for k, v in meta.items() if k != "path"}


@router.get("/files/{file_id}", tags=["workspace"])
def get_file(file_id: str) -> dict[str, Any]:
    meta = _meta(file_id)
    return {k: v for k, v in meta.items() if k != "path"}


@router.post("/mappings/suggest", tags=["workspace"])
def suggest(req: SuggestRequest) -> dict[str, Any]:
    """Suggest a mapping. Every suggestion starts as ``suggested``."""
    src, _ = _load(req.source_file_id)
    tgt, _ = _load(req.target_file_id)
    return suggest_mappings(src, tgt).to_dict()


@router.post("/transform", tags=["workspace"])
def transform(req: TransformRequest) -> dict[str, Any]:
    """Apply approved mappings; write ``load_<object>.csv`` and ``rejects_<object>.csv``."""
    src, meta = _load(req.source_file_id)
    approved = [m.model_dump() for m in req.mappings if m.status == "approved"]
    if not approved:
        raise HTTPException(status_code=400, detail="Approve at least one mapping first.")
    for m in approved:
        if m["source"] and m["source"] not in src.columns:
            raise HTTPException(status_code=400, detail=f"Unknown source column '{m['source']}'.")

    result = build_load_file(src, approved, required=req.required)

    job_id = uuid.uuid4().hex
    out = data_dir() / "outputs" / job_id
    out.mkdir(parents=True)
    obj = re.sub(r"[^A-Za-z0-9_-]", "_", req.object_name) or "Object"
    load_name, rej_name = f"load_{obj}.csv", f"rejects_{obj}.csv"
    result.load.write_csv(out / load_name)
    result.rejects.write_csv(out / rej_name)
    (out / f"mapping_{obj}.json").write_text(
        json.dumps({"source_file": meta["filename"], "mappings": approved, "created_at": datetime.now(UTC).isoformat()}, indent=2),
        encoding="utf-8",
    )
    return {
        "job_id": job_id,
        "source_rows": len(src),
        "loaded": result.loaded_count,
        "rejected": result.rejected_count,
        "load_preview": result.load.head(5).to_dicts(),
        "rejects": result.rejects.head(50).to_dicts(),
        "files": {"load": load_name, "rejects": rej_name, "mapping": f"mapping_{obj}.json"},
    }


@router.get("/outputs/{job_id}/{name}", tags=["workspace"])
def download_output(job_id: str, name: str) -> FileResponse:
    if not _ID_RE.match(job_id) or not _NAME_RE.match(name):
        raise HTTPException(status_code=400, detail="Invalid path.")
    path = data_dir() / "outputs" / job_id / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Not found.")
    return FileResponse(path, filename=name)


def build_config_yaml(req: ValidateMappingRequest, src_path: str, tgt_path: str) -> str:
    """Turn the approved mapping into the engine's YAML config (kept for audit)."""
    fields: list[dict[str, Any]] = []
    key_src_transforms: dict[str, Any] = {}
    for m in req.mappings:
        if m.status != "approved" or not m.source:
            continue
        entry: dict[str, Any] = {"source": m.source, "target": m.target}
        if m.transform:
            rule = {"type": m.transform.type, "params": m.transform.params, "strict": m.transform.strict}
            entry["transformations"] = [rule]
            if m.source in req.key.source_fields:
                key_src_transforms[m.source] = [rule]
        fields.append(entry)
    cfg: dict[str, Any] = {
        "name": req.name,
        "source": {"type": "csv", "path": src_path, "options": {"infer_schema": False}},
        "target": {"type": "csv", "path": tgt_path, "options": {"infer_schema": False}},
        "key": {
            "source_fields": req.key.source_fields,
            "target_fields": req.key.target_fields,
            "source_transformations": key_src_transforms,
        },
        "field_mappings": fields,
    }
    return yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True)


@router.post("/validate/mapping", response_model=ValidateResponse, status_code=202, tags=["workspace"])
def validate_mapping(
    req: ValidateMappingRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> ValidateResponse:
    """Reconcile source vs target using the approved mapping (runs in background)."""
    from migration_lens.api.routes import _run_validation

    src_meta, tgt_meta = _meta(req.source_file_id), _meta(req.target_file_id)
    if not any(m.status == "approved" and m.source for m in req.mappings):
        raise HTTPException(status_code=400, detail="Approve at least one mapping first.")
    config_yaml = build_config_yaml(req, src_meta["path"], tgt_meta["path"])

    run = ValidationRun.new(config_name=req.name, config_yaml=config_yaml)
    db.add(run)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(_run_validation, run.run_id, config_yaml)
    return ValidateResponse(run_id=run.run_id, status="pending", message="Validation run accepted.")
