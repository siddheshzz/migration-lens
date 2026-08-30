# Migration Lens — Master Implementation Plan

> Status: In Progress
> Last updated: Phase 6

---

## Top-Level Overview

Migration Lens is a production-quality, open-source, configuration-driven data reconciliation and
data-quality framework for validating large-scale data migrations. It compares source and target
datasets deterministically, regardless of file format, schema differences, or row ordering.

The system is built around one core principle:

> A record at row 10 in source and row 10,001 in target is the same logical entity.
> Row position is irrelevant. Business-key matching is authoritative.

### Scope

| Concern | In Scope | Out of Scope |
|---|---|---|
| Deterministic record reconciliation | ✅ | |
| Composite/business-key matching | ✅ | |
| Field-level comparison with transformations | ✅ | |
| Data-quality validation | ✅ | |
| Relationship validation | ✅ | |
| JSON/CSV/XLSX/HTML reporting | ✅ | |
| CLI interface | ✅ | |
| FastAPI backend | ✅ (Phase 7) | |
| React dashboard | ✅ (Phase 8) | |
| Optional AI advisory layer | ✅ (Phase 9–10) | |
| AI making PASS/FAIL decisions | | ❌ Never |
| Celery/Redis in v1 | | ❌ Only if proven needed |
| Rust in v1 | | ❌ Only after benchmark evidence |

### Non-Negotiable Architectural Boundary

```
DETERMINISTIC CORE  →  Structured Results  →  Optional AI Advisor  →  Human Approval  →  Config Change  →  Re-run
```

AI never modifies or overrides PASS/FAIL outcomes.

---

## Technology Stack

| Layer | Choice | Rationale |
|---|---|---|
| Engine | **Polars** (from day 1) | Rust-backed, columnar, vectorized, no iterrows |
| Config | Pydantic + YAML | Strongly-typed, validated at load time |
| CLI | Typer | Clean, testable independently of API |
| API | FastAPI + Pydantic | Async, typed, thin wrapper over engine |
| DB | PostgreSQL + SQLAlchemy | Run metadata, AI suggestions, audit trail |
| Reports | JSON, openpyxl, Jinja2 HTML | No XLSX as internal format |
| Testing | pytest + pytest-cov | Unit, integration, perf benchmarks |
| Frontend | React + TypeScript + Vite + Tailwind | No Next.js unless justified |
| AI | Provider-agnostic Protocol class | WatsonxProvider, LocalProvider, MockProvider |
| Runtime | Docker + Docker Compose | Single `docker compose up --build` |
| CI | GitHub Actions | Lint, test, typecheck on every PR |

---

## Phase 0 — Repository Scaffold

### Intent
Establish the project skeleton, permanent engineering rules, and open-source hygiene before any logic is written.

### Expected Outcomes
- Clean directory structure matching the agreed layout
- `AGENTS.md` with permanent engineering rules
- `pyproject.toml` with declared dependencies (Polars, Pydantic, Typer, etc.)
- Open-source files: `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`
- `.env.example`, `.gitignore`, `docker-compose.yml`, `Dockerfile`
- GitHub Actions workflow stub
- Empty package stubs so imports resolve

### Todo List
- [x] Create `src/migration_lens/` package with `__init__.py` stubs for each sub-package
- [x] Write `pyproject.toml` with all Phase 1 dependencies declared
- [x] Write `AGENTS.md` with permanent engineering rules
- [x] Write `LICENSE` (MIT)
- [x] Write `.env.example`
- [x] Write `docker-compose.yml` (frontend, backend, postgres stubs)
- [x] Write `Dockerfile`
- [x] Write `.github/workflows/ci.yml` stub
- [x] Write `configs/examples/contact.yaml`, `account.yaml`, `patient.yaml`
- [x] Create `tests/fixtures/` with synthetic CSV data

### Relevant Context
- Package installs cleanly: `pip install -e ".[dev]"` ✓
- `migration-lens --help` shows all 5 commands (validate/compare/profile/report/benchmark) ✓
- `pytest tests/unit/` passes ✓
- `ruff check src/ tests/` clean ✓
- `.venv/` is created at repo root — use `.venv/bin/python` for all commands

### Status
`[x] done`

---

## Phase 1 — Core Engine + CLI

### Intent
Build the deterministic heart of the system: domain models, Polars-based processing, composite key
matching, duplicate detection, field comparison, transformations, and a working CLI. Everything
else builds on this.

### Expected Outcomes
- `migration-lens validate --config configs/contact.yaml` works end-to-end on CSV and XLSX inputs
- Row-order-independent matching via composite business keys
- Duplicate detection reported before matching
- Missing/extra/matched record counts correct
- Field-level comparison with transformation rules applied
- Structured JSON result output
- All unit tests pass

### Todo List
- [x] Write domain models: `MigrationConfig`, `SourceConfig`, `TargetConfig`, `KeyConfig`, `FieldMapping`, `TransformationRule` (`src/migration_lens/models/config.py`)
- [x] Write result models: `ValidationResult`, `RecordMatch`, `FieldMismatch`, `ValidationSummary` (`src/migration_lens/models/results.py`)
- [x] Write `BaseConnector` protocol (`src/migration_lens/connectors/base.py`)
- [x] Write `CsvConnector` — returns normalized Polars DataFrame (`src/migration_lens/connectors/csv.py`)
- [x] Write `XlsxConnector` — returns normalized Polars DataFrame (`src/migration_lens/connectors/xlsx.py`)
- [x] Write `KeyEngine` — builds composite key string, normalizes before hashing (`src/migration_lens/engine/matcher.py`)
- [x] Write `DuplicateDetector` — finds non-unique keys pre-match (`src/migration_lens/engine/matcher.py`)
- [x] Write `Reconciler` — outer join on composite key, produces matched/missing/extra sets (`src/migration_lens/engine/reconciler.py`)
- [x] Write `Comparator` — field-level comparison, applies transformation rules (`src/migration_lens/engine/comparator.py`)
- [x] Write `TransformationEngine` — applies YAML-defined value maps (`src/migration_lens/engine/transformations.py`)
- [x] Write `ValidationOrchestrator` + `load_config` — wires all engine components together (`src/migration_lens/engine/orchestrator.py`)
- [x] Write CLI `validate` command (`src/migration_lens/cli/validate.py`)
- [x] Write CLI `compare` command (`src/migration_lens/cli/compare.py`)
- [ ] Write CLI `profile` command (inspect input file schema and stats) — Phase 4
- [x] Write unit tests for key generation, duplicate detection, matching, comparison, transformations
- [x] Write integration test: full pipeline on synthetic fixtures

### Relevant Context
- Polars join for matching: `source_df.join(target_df, on="__key__", how="inner")` + anti-joins for missing/extra
- Key normalization: strip whitespace, lowercase, cast to string before `concat_str(..., separator="|")`
- No `iterrows()` anywhere — all operations are vectorized Polars expressions
- Synthetic fixtures: `tests/fixtures/source.csv`, `target.csv`, `missing.csv`, `duplicate.csv`, `transformed.csv`, `unicode.csv`
- Path resolution: orchestrator resolves relative paths against config file's parent dir only when path doesn't already exist
- `pytest tests/` → 40 passed, 0 failed ✓
- `migration-lens validate --config tests/fixtures/contact_test.yaml` → PASS ✓

### Status
`[x] done`

---

## Phase 2 — Data Quality + YAML Config Validation

### Intent
Make the engine fully configuration-driven and add data-quality checks so users can define an
entirely new migration object purely through YAML — no Python code changes required.

### Expected Outcomes
- YAML config fully validated by Pydantic at load time with clear error messages
- Data-quality engine runs independently of reconciliation
- Null checks, uniqueness checks, whitespace detection, encoding anomaly detection, format validation all working
- `quality_issues` count appears in result JSON
- Unit tests cover all quality rule types

### Todo List
- [x] Extend Pydantic models to validate all YAML fields with proper error messages (`QualityRuleConfig` added to `config.py`)
- [x] Write `QualityEngine` orchestrator (`src/migration_lens/quality/rules.py`)
- [x] Write `NullChecker` (`src/migration_lens/quality/nulls.py`)
- [x] Write `DuplicateValueChecker` (`src/migration_lens/quality/duplicates.py`)
- [x] Write `EncodingChecker` — detect non-printable chars, BOM, mojibake (`src/migration_lens/quality/encoding.py`)
- [x] Write `FormatChecker` — date, email, phone, enum validation (`src/migration_lens/quality/formats.py`)
- [x] Add whitespace normalization as a pre-processing step (configurable)
- [x] Add `QualityIssue` result model (in `rules.py`; `quality_issues` field in `ValidationResult`)
- [x] Write unit tests for each quality rule type
- [x] Add `configs/examples/` YAML files demonstrating all quality rule options

### Relevant Context
- Quality rules run on target data independently of reconciliation
- Whitespace normalization is pre-processing, not a quality issue (configurable via `trim_whitespace: true`)
- Encoding check uses Polars string operations — no row iteration
- `QualityRuleConfig` is a Pydantic model nested in `MigrationConfig` under `quality:` key
- `ValidationOrchestrator.run()` now instantiates `QualityEngine` and populates `quality_issues` + `quality_issue_count`
- `passed` flag now also requires zero quality issues
- 65 tests, 65 passed ✓

### Status
`[x] done`

---

## Phase 3 — Reporting

### Intent
Produce human-readable and machine-readable outputs from structured engine results so QA teams,
data engineers, and project managers can consume validation outcomes without touching JSON.

### Expected Outcomes
- `migration-lens report --input results.json --format excel` works
- Excel report has named sheets: Summary, Missing Records, Extra Records, Duplicates, Field Mismatches, Data Quality Issues
- HTML report is self-contained single file, renderable in any browser
- CSV report suitable for import into other tools
- JSON report is the canonical machine-readable format

### Todo List
- [x] Write `JsonReporter` (`src/migration_lens/reporting/json.py`)
- [x] Write `CsvReporter` (`src/migration_lens/reporting/csv.py`)
- [x] Write `ExcelReporter` using openpyxl with named sheets (`src/migration_lens/reporting/excel.py`)
- [x] Write `HtmlReporter` using Jinja2 template (`src/migration_lens/reporting/html.py`)
- [x] Create Jinja2 HTML template with summary table, mismatch table, quality issues table
- [x] Wire `report` CLI command to all reporters (json/csv/excel/html formats)
- [x] Write tests for each reporter using fixture result JSON

### Relevant Context
- XLSX is a reporting output format only — never used as internal data format
- HTML template lives in `src/migration_lens/reporting/templates/report.html.j2`
- Reports are views of `ValidationResult` — no re-computation
- `ReportMetadata` not needed as a separate model — metadata embedded directly in `ValidationResult`
- CLI auto-derives output path from input file stem if `--output` not specified
- 88 tests, 88 passed ✓

### Status
`[x] done`

---

## Phase 4 — Performance Benchmarking + Parquet

### Intent
Establish benchmarking infrastructure and measure actual performance before any optimization.
Add Parquet support as the high-performance internal/intermediate format.

### Expected Outcomes
- `migration-lens benchmark --config benchmark.yaml` runs and emits timing/memory metrics
- Benchmark datasets generated synthetically: 10K, 100K, 1M records
- Per-stage timing: load, normalize, key-gen, match, compare, quality, report
- Parquet connector working and significantly faster than XLSX for large files
- No performance optimizations added without benchmark evidence

### Todo List
- [x] Write benchmark dataset generator script (`scripts/generate_fixtures.py`)
- [x] Write `BenchmarkRunner` with per-stage timing using `time.perf_counter` and `tracemalloc` (`src/migration_lens/engine/benchmark.py`)
- [x] Write `ParquetConnector` (`src/migration_lens/connectors/parquet.py`)
- [x] Add `benchmark` CLI command (wired, with synthetic data generation)
- [x] Add `profile` CLI command (schema + null counts + sample rows for CSV/XLSX/Parquet)
- [x] Run baseline benchmarks on 10K and 100K — recorded in `docs/performance.md`
- [x] Evaluate Polars lazy execution — `scan_parquet()` used in ParquetConnector

### Relevant Context
- `BenchmarkRunner` lives in `src/migration_lens/engine/benchmark.py`
- `scripts/generate_fixtures.py` — standalone generator, also importable by benchmark CLI
- ParquetConnector uses `scan_parquet().collect()` for all sizes
- 10k: 76ms total, 135KB peak — 100k: 98ms total, 1,352KB peak (well under targets)
- No optimization needed at current scale — Polars is fast enough
- 106 tests, 106 passed ✓

### Status
`[x] done`

---

## Phase 5 — Additional Connectors

### Intent
Implement the connector abstraction cleanly so any data source can be plugged in without
touching the engine. Add SQL and REST API connectors.

### Expected Outcomes
- `SqlConnector` works with PostgreSQL and generic SQLAlchemy connection strings
- `RestApiConnector` fetches paginated JSON and normalizes to DataFrame
- All connectors share the same `BaseConnector` protocol
- Adding a new connector requires only a new file in `connectors/`

### Todo List
- [x] Finalize `BaseConnector` protocol with type hints and docstrings
- [x] Write `SqlConnector` using SQLAlchemy + Polars (`src/migration_lens/connectors/sql.py`)
- [x] Write `RestApiConnector` with pagination support (offset/page/cursor) (`src/migration_lens/connectors/api.py`)
- [x] Write `SalesforceConnector` with SOQL + Bulk API support (`src/migration_lens/connectors/salesforce.py`)
- [x] `ConnectorFactory` updated — all new types registered on module import
- [x] Connector unit tests using SQLite (no Docker) + httpx mocks
- [x] `docs/connectors.md` updated

### Relevant Context
- `ConnectorFactory` registry: csv, tsv, xlsx, excel, parquet, sql, postgresql, mysql, sqlite, api, rest, salesforce
- `SqlConnector` uses `polars.read_database()` — no pandas intermediate step
- `RestApiConnector` uses `_httpx_module` (module-level try/import) for testable patching
- Salesforce connector uses `simple-salesforce` library — behind optional `[salesforce]` dep
- SQL connector requires `sqlalchemy` — behind optional `[sql]` dep; SQLite works for tests
- 127 tests, 127 passed ✓

### Status
`[x] done`

---

## Phase 6 — Relationship Validation

### Intent
Validate referential integrity between related objects — detect orphaned records, missing parent
references, and broken lookups.

### Expected Outcomes
- Foreign-key checks: every `Contact.AccountId` references a valid Account
- Orphan detection: records with no parent
- Parent/child count validation
- `relationship_issues` count in result JSON
- Relationship rules defined in YAML config

### Todo List
- [x] Design relationship rule YAML schema (`name`, `foreign_key`, `references.dataset/column`)
- [x] Write `RelationshipValidator` + `RelationshipIssue` (`src/migration_lens/engine/relationship.py`)
- [x] `RelationshipIssue` dataclass defined in `relationship.py`
- [x] Add `RelationshipConfig` + `relationships` list to `MigrationConfig` Pydantic model
- [x] Write unit tests — 16 tests covering validate(), run_all(), and orchestrator integration
- [x] `ValidationOrchestrator` accepts `reference_datasets` dict; wires `RelationshipValidator` in `run()`

### Relevant Context
- Uses Polars anti-join to find orphans — fully vectorized, no row iteration
- Null FK values excluded from orphan checks (null ≠ orphan)
- `ValidationOrchestrator(config, reference_datasets={"account": account_df})` — inject pre-loaded DataFrames
- `passed` flag considers relationship issues; `relationship_issue_count` in `ValidationSummary`
- 143 tests, 143 passed ✓

### Status
`[x] done`

---

## Phase 7 — FastAPI Backend + PostgreSQL

### Intent
Expose the engine through a REST API so it can be driven by a web UI or external tools.
Store run metadata, result summaries, and AI suggestions in PostgreSQL.

### Expected Outcomes
- All listed REST endpoints working and documented (OpenAPI)
- Engine called from API — zero reconciliation logic in route handlers
- PostgreSQL schema for: projects, validation_runs, result_summaries, ai_suggestions
- Simple async job abstraction (no Celery yet)
- Docker Compose starts all services: backend, postgres

### Todo List
- [ ] Write FastAPI app scaffold (`backend/migration_lens_api/main.py`)
- [ ] Write SQLAlchemy models for projects, runs, summaries, suggestions
- [ ] Write Alembic migrations
- [ ] Implement routes: `/health`, `/api/projects`, `/api/validations`, `/api/results`, `/api/reports`
- [ ] Write `JobRunner` abstraction (async background task using FastAPI `BackgroundTasks`)
- [ ] Write API integration tests using `httpx` + pytest
- [ ] Update `docker-compose.yml` with working backend + postgres services
- [ ] Write API docs in `docs/api.md`

### Relevant Context
- `BackgroundTasks` is sufficient for v1 — no Celery unless demonstrated necessary
- All route handlers call `ValidationOrchestrator` — never re-implement engine logic
- Store only result summaries in PostgreSQL — not full source/target row data

### Status
`[ ] pending`

---

## Phase 8 — React Frontend Dashboard

### Intent
Build a clean, developer-focused UI for creating projects, running validations, exploring
mismatches, and downloading reports.

### Expected Outcomes
- Single `docker compose up --build` starts everything including frontend
- Dashboard shows: source count, target count, matched, missing, extra, duplicates, mismatches, quality issues, overall PASS/FAIL
- Mismatch Explorer table: record, field, source value, target value, expected value, difference type
- Report download buttons for JSON/XLSX/HTML
- No AI UI yet (Phase 10)

### Todo List
- [ ] Scaffold React + TypeScript + Vite + Tailwind project (`frontend/`)
- [ ] Implement pages: Dashboard, Projects, Project Detail, Validation Run, Results, Mismatch Explorer, Reports
- [ ] Implement API client layer (typed fetch wrapper)
- [ ] Implement result summary card component
- [ ] Implement mismatch explorer table with sorting and filtering
- [ ] Update `docker-compose.yml` frontend service with Nginx static serving
- [ ] Write component tests using Vitest + Testing Library

### Relevant Context
- No Next.js — React + Vite only
- Tailwind for all styling — no CSS-in-JS
- API base URL configurable via `VITE_API_URL` env var

### Status
`[ ] pending`

---

## Phase 9 — AI Architecture

### Intent
Add the optional AI advisory layer behind a clean provider abstraction. The engine must remain
fully functional with AI completely disabled.

### Expected Outcomes
- `AIAnalyzer` Protocol defined with all analysis methods
- `MockProvider` works without any external API — used in all tests
- `WatsonxProvider` isolated in its own file — core never imports it directly
- AI mode `OFF/ASSISTED/AUTOMATIC` respected
- Cost-aware sampling: AI receives representative samples only, never full datasets
- All AI results carry: provider, model, confidence, `human_approved: false`

### Todo List
- [ ] Write `AIAnalyzer` Protocol (`src/migration_lens/ai/base.py`)
- [ ] Write `AIResult` and `AISuggestion` models (`src/migration_lens/ai/schemas.py`)
- [ ] Write `MockProvider` for tests (`src/migration_lens/ai/providers/mock.py`)
- [ ] Write `WatsonxProvider` using watsonx.ai SDK (`src/migration_lens/ai/providers/watsonx.py`)
- [ ] Write `LocalProvider` stub (`src/migration_lens/ai/providers/local.py`)
- [ ] Write `MismatchClusterer` — groups mismatches before sending to AI (`src/migration_lens/ai/analyzer.py`)
- [ ] Write prompt templates (`src/migration_lens/ai/prompts.py`)
- [ ] Add `ai:` section to `MigrationConfig` Pydantic model
- [ ] Implement configurable limits: `max_samples_per_group`, `max_requests_per_run`, `max_output_tokens`
- [ ] Add privacy masking: field-level PII tokenization before sending to AI
- [ ] Write AI unit tests using MockProvider only — no live IBM credentials
- [ ] Add `/api/ai/explain`, `/api/ai/analyze`, `/api/ai/suggest-transformations` endpoints
- [ ] Document AI architecture and watsonx setup in `docs/ai.md`

### Relevant Context
- `WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, `WATSONX_URL`, `WATSONX_MODEL_ID` from environment only — never hardcoded
- `MockProvider` returns deterministic fixture responses — essential for CI
- Mismatch clustering uses Polars group-by operations, not LLM

### Status
`[ ] pending`

---

## Phase 10 — AI UX + Human Approval Workflow

### Intent
Surface AI analysis in the UI with a clear human-approval gate so AI suggestions can become
configuration — but only after explicit human review.

### Expected Outcomes
- "Analyze with AI" button triggers clustering + root-cause analysis
- "Explain with AI" on individual mismatches returns structured explanation
- AI Suggestions panel shows: suggestion, confidence, provider, model, AI-generated label
- Accept/Reject/Edit workflow persisted in PostgreSQL
- Only approved suggestions generate a proposed YAML config change
- Re-run with new config is a separate explicit action

### Todo List
- [ ] Add AI Analysis page to React frontend
- [ ] Add AI Suggestions page with Accept/Reject/Edit actions
- [ ] Implement `/api/ai/suggestions/{id}/approve` and `/reject` endpoints
- [ ] Persist approval state in PostgreSQL `ai_suggestions` table
- [ ] Generate proposed YAML diff from approved suggestion
- [ ] Write E2E test using MockProvider: suggest → approve → config download
- [ ] Add audit log entries for all AI suggestion state changes

### Relevant Context
- Approved suggestions never auto-apply — they produce a downloadable config change for human review
- Audit log records: suggestion_id, action, timestamp, user (if auth added later)
- AI analysis panel clearly labels: "AI-generated · Advisory · Not authoritative"

### Status
`[ ] pending`

---

## Definition of Done (v1)

- [ ] CLI validates CSV/XLSX migrations end-to-end
- [ ] Composite key matching works regardless of row order
- [ ] Missing/extra/duplicate detection correct
- [ ] Field comparison with transformations correct
- [ ] Data-quality rules working
- [ ] JSON/CSV/XLSX/HTML reports generated
- [ ] Polars used throughout — no `iterrows()`
- [ ] Unit and integration tests pass (`pytest`)
- [ ] FastAPI backend running
- [ ] PostgreSQL persistence working
- [ ] React UI accessible
- [ ] `docker compose up --build` starts everything
- [ ] GitHub-ready open-source docs present
- [ ] AI is optional and disabled by default
- [ ] MockProvider works in CI without IBM credentials
- [ ] WatsonxProvider isolated — core never imports it
- [ ] AI suggestions require human approval
- [ ] No secrets committed anywhere
- [ ] Synthetic test fixtures only — no real PII

---

## Implementation Notes for Agent Mode

When switching to agent mode to implement a phase:
1. Read this plan file first for full context
2. Implement one sub-task at a time
3. Run `pytest` after each sub-task
4. Update the sub-task status to `[x] done` in this file
5. Add any discovered constraints to the relevant next sub-task's Relevant Context
6. Never bulk-implement multiple phases in one go
7. Ask before running destructive commands, database migrations, or Docker operations
