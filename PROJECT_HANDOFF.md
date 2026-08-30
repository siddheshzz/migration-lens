# PROJECT_HANDOFF.md

## Current Phase
Phase 7 — FastAPI Backend (next to start)

## Completed Phases
- Phase 0: Project scaffold ✅
- Phase 1: Core engine ✅
- Phase 2: Data Quality + YAML Config Validation ✅
- Phase 3: Reporting (JSON, CSV, Excel, HTML) ✅
- Phase 4: Performance Benchmarking + Parquet ✅
- Phase 5: Additional Connectors (SQL, REST API, Salesforce) ✅
- Phase 6: Relationship Validation ✅

## Phase 6 — What Was Done
- `RelationshipValidator` + `RelationshipIssue` — Polars anti-join orphan detection (`src/migration_lens/engine/relationship.py`)
- `RelationshipConfig` Pydantic model — `foreign_key`, `reference_dataset`, `reference_column`, `severity`
- `MigrationConfig.relationships: list[RelationshipConfig]` — wired in `models/config.py`
- `_normalise_config()` — handles both `references: {dataset, column}` YAML shape and flat `reference_dataset/reference_column`
- `ValidationOrchestrator(config, reference_datasets={...})` — new optional param for injecting reference DataFrames
- `relationship_issue_count` in `ValidationSummary`, `relationship_issues` in `ValidationResult`
- `passed` flag now also considers relationship issues
- `tests/unit/test_relationship.py` — 16 tests (unit + orchestrator integration)

## Files Changed (Phase 6)
- `src/migration_lens/engine/relationship.py` (new)
- `src/migration_lens/models/config.py` — added `RelationshipConfig`, `relationships` field to `MigrationConfig`
- `src/migration_lens/engine/orchestrator.py` — import, normaliser, `reference_datasets` param, run() wiring
- `tests/unit/test_relationship.py` (new)

## Test Results
143 tests, 143 passed, 0 failed (0.99s)

## Architecture Decisions
- `RelationshipValidator` is stateless; rules are passed at construction time
- Anti-join is fully vectorized Polars — no row iteration
- Null FK values excluded from orphan checks (null ≠ orphan)
- Reference datasets injected via `ValidationOrchestrator(config, reference_datasets={...})`
  — orchestrator does not auto-load them; caller is responsible for loading
- `passed` is False if any relationship issues found (alongside missing/extra/mismatches/quality)

## Next Phase: Phase 7 — FastAPI Backend

### Sub-tasks (from migration-lens-plan.md)
1. FastAPI app scaffold (`src/migration_lens/api/`)
2. `POST /api/v1/validate` — accepts config YAML upload, runs orchestrator, returns `ValidationResult` JSON
3. `GET /api/v1/results/{run_id}` — retrieve stored result
4. `GET /api/v1/health` — health check endpoint
5. PostgreSQL run metadata store (SQLAlchemy, async)
6. Pydantic request/response schemas for API
7. Docker Compose wiring (api + postgres services)
8. Tests using httpx async client

## Known Bugs / Blockers
None

## Constraints
- Polars only — no pandas in the engine
- FastAPI must be a thin wrapper — all logic stays in the engine
- AI advisory layer is Phase 9 — do not implement in Phase 7
- Sub-agents should edit files directly
