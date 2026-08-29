# Architecture

## Overview

Migration Lens is structured as a layered system where each layer has a single responsibility
and can evolve independently.

```
┌─────────────────────────────────────────────────────────────────┐
│                        Interfaces                               │
│                                                                 │
│           CLI (Typer)          REST API (FastAPI)               │
│                    Web UI (React + Vite)                        │
└──────────────────────────────┬──────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────┐
│                    Validation Orchestrator                      │
│                                                                 │
│   Coordinates: load → normalize → key → match → compare        │
│                → quality → relationships → results             │
└──────────────────────────────┬──────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────┐
│                     Deterministic Engine                        │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │  Matcher /   │  │  Comparator  │  │  TransformationEngine│  │
│  │  KeyEngine   │  │              │  │                      │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │  Quality     │  │ Relationship │  │  Reporting           │  │
│  │  Engine      │  │ Engine       │  │  (JSON/XLSX/HTML/CSV)│  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└──────────────────────────────┬──────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────────┐
│                      Connector Layer                            │
│                                                                 │
│   CSV   │   XLSX   │   Parquet   │   SQL   │   REST   │   SF   │
│                                                                 │
│   Every connector returns: polars.DataFrame                     │
└─────────────────────────────────────────────────────────────────┘
                               │
                         Source / Target
                         (any format)
```

---

## The Non-Negotiable Boundary

```
┌─────────────────────────────────────────────────┐
│            DETERMINISTIC CORE                   │
│                                                 │
│  Matching · Comparison · Transformations        │
│  Quality · Relationships · PASS/FAIL            │
└───────────────────────┬─────────────────────────┘
                        │
                        ▼
                 Structured Results
                        │
                        ▼
┌─────────────────────────────────────────────────┐
│              OPTIONAL AI ADVISOR                │
│                                                 │
│  Explain · Cluster · Suggest · Recommend        │
└───────────────────────┬─────────────────────────┘
                        │
                        ▼
                 Human Approval
                        │
                        ▼
                  Config Change
                        │
                        ▼
              Deterministic Re-run
```

AI is **never** in the PASS/FAIL decision path.

---

## Record Matching: Why Row Order Is Irrelevant

The system never matches records by row position.

Instead, it builds a **deterministic composite key** from business columns:

```
Source row 10:    John | Smith | 1985-04-10 | 9876543210
                              ↓
                   Normalize (trim, lowercase, date format)
                              ↓
                   Key: "john|smith|1985-04-10|9876543210"
                              ↓
                          SHA-256 hash
                              ↓
                   __key__: "a3f9c2..."

Target row 10001: John | Smith | 1985-04-10 | 9876543210
                              ↓
                   Same normalization
                              ↓
                   __key__: "a3f9c2..."  ← SAME KEY → MATCHED
```

The engine performs a **Polars outer join** on `__key__`. No Python loop. No row iteration.

---

## Data Flow

```
Source File (any format)
        │
        ▼
Connector.load() → polars.DataFrame (source_df)

Target File (any format)
        │
        ▼
Connector.load() → polars.DataFrame (target_df)

source_df, target_df
        │
        ▼
KeyEngine.build_keys(source_df) → source_df with __key__ column
KeyEngine.build_keys(target_df) → target_df with __key__ column

DuplicateDetector.check(source_df)  → DuplicateIssues
DuplicateDetector.check(target_df)  → DuplicateIssues

source_df.join(target_df, on="__key__", how="outer")
        │
        ├── matched rows    → Comparator.compare() → FieldMismatches
        ├── source-only rows → missing in target
        └── target-only rows → extra in target

QualityEngine.check(target_df)  → QualityIssues

RelationshipEngine.check(...)   → RelationshipIssues

ValidationResult (all above combined)
        │
        ├── JsonReporter
        ├── ExcelReporter
        ├── CsvReporter
        └── HtmlReporter
```

---

## Module Map

```
src/migration_lens/
│
├── models/
│   ├── config.py       ← Pydantic models for YAML config
│   ├── results.py      ← ValidationResult, RecordMatch, FieldMismatch, etc.
│   └── schemas.py      ← Shared schema types
│
├── connectors/
│   ├── base.py         ← BaseConnector Protocol
│   ├── csv.py          ← CsvConnector → polars.DataFrame
│   ├── xlsx.py         ← XlsxConnector → polars.DataFrame
│   ├── parquet.py      ← ParquetConnector (lazy scan)
│   ├── sql.py          ← SqlConnector (SQLAlchemy)
│   ├── api.py          ← RestApiConnector
│   └── salesforce.py   ← SalesforceConnector (optional dep)
│
├── engine/
│   ├── matcher.py      ← KeyEngine, DuplicateDetector
│   ├── reconciler.py   ← Reconciler (outer join → matched/missing/extra)
│   ├── comparator.py   ← Comparator (field-level, post-transform)
│   ├── transformations.py ← TransformationEngine (value maps)
│   └── relationships.py   ← RelationshipEngine (FK/orphan checks)
│
├── quality/
│   ├── rules.py        ← QualityEngine orchestrator
│   ├── nulls.py        ← NullChecker
│   ├── duplicates.py   ← DuplicateValueChecker
│   ├── encoding.py     ← EncodingChecker
│   └── formats.py      ← FormatChecker (date, email, phone, enum)
│
├── reporting/
│   ├── json.py         ← JsonReporter
│   ├── csv.py          ← CsvReporter
│   ├── excel.py        ← ExcelReporter (openpyxl, named sheets)
│   ├── html.py         ← HtmlReporter (Jinja2)
│   └── templates/
│       └── report.html.j2
│
├── ai/
│   ├── base.py         ← AIAnalyzer Protocol
│   ├── analyzer.py     ← Orchestrates clustering + provider calls
│   ├── schemas.py      ← AIResult, AISuggestion models
│   ├── prompts.py      ← Prompt templates
│   └── providers/
│       ├── mock.py     ← MockProvider (for tests, no API needed)
│       ├── watsonx.py  ← WatsonxProvider (isolated, optional dep)
│       └── local.py    ← LocalProvider stub
│
└── cli/
    ├── __init__.py
    ├── validate.py     ← migration-lens validate
    ├── compare.py      ← migration-lens compare
    ├── profile.py      ← migration-lens profile
    ├── report.py       ← migration-lens report
    └── benchmark.py    ← migration-lens benchmark
```

---

## Backend API Structure

```
backend/migration_lens_api/
├── main.py             ← FastAPI app, lifespan, CORS
├── dependencies/       ← DB session, auth stubs
├── routes/
│   ├── projects.py     ← CRUD for migration projects
│   ├── validations.py  ← Create/run/status for validation jobs
│   ├── results.py      ← Query results, mismatches, summaries
│   ├── reports.py      ← Download generated reports
│   └── ai.py           ← AI explain/analyze/suggest endpoints
└── services/
    ├── job_runner.py   ← Wraps ValidationOrchestrator as background task
    └── persistence.py  ← SQLAlchemy read/write helpers
```

---

## Key Design Decisions

| Decision | Choice | Reason |
|---|---|---|
| DataFrame library | Polars (from day 1) | Rust-backed, vectorized, no iterrows, lazy execution |
| Internal data format | polars.DataFrame (Arrow-backed) | Never XLSX/CSV as internal format |
| Key matching strategy | Composite business key + outer join | Row-order independent by design |
| Config format | YAML + Pydantic validation | Human-writable, type-safe at load time |
| AI boundary | Protocol abstraction | Core never imports vendor-specific code |
| Job queue v1 | FastAPI BackgroundTasks | Simple, no Celery until proven necessary |
| Frontend | React + Vite + Tailwind | No Next.js (no SSR requirement) |
| Rust | Not yet | Only after Polars bottleneck proven by benchmarks |

---

## Observability

Every validation run emits structured log entries:

```json
{
  "run_id": "uuid",
  "project_id": "uuid",
  "operation": "matching",
  "duration_ms": 340,
  "records_processed": 90452,
  "status": "complete"
}
```

Timed stages: `load` → `normalize` → `key_gen` → `match` → `compare` → `quality` → `relationships` → `report`

No row values are logged. No PII in log output.
