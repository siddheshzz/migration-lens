# Development Guide

---

## Prerequisites

- Python 3.11+
- Node.js 20+ (for frontend)
- Docker + Docker Compose (for full stack)
- Git

---

## Quick Start (Docker)

```bash
git clone https://github.com/your-org/migration-lens.git
cd migration-lens

cp .env.example .env

docker compose up --build
```

Services:
- Frontend: http://localhost:5173
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- PostgreSQL: localhost:5432

---

## Local Development (no Docker)

### Python Engine + CLI

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install with all dev dependencies
pip install -e ".[dev]"

# Verify CLI works
migration-lens --help

# Run unit tests
pytest tests/unit/

# Run all tests with coverage
pytest --cov=src/migration_lens --cov-report=term-missing
```

### FastAPI Backend

```bash
# Start PostgreSQL (Docker only for DB is fine)
docker compose up postgres -d

# Run migrations
alembic upgrade head

# Start backend
uvicorn backend.migration_lens_api.main:app --reload --port 8000
```

### React Frontend

```bash
cd frontend
npm install
npm run dev
```

---

## Running Tests

```bash
# All unit tests (fast, no external services)
pytest tests/unit/ -v

# Integration tests (requires PostgreSQL)
pytest tests/integration/ -v

# Performance benchmarks
pytest tests/performance/ -v -s

# Specific test file
pytest tests/unit/test_matcher.py -v

# With coverage report
pytest --cov=src/migration_lens --cov-report=html
open htmlcov/index.html

# AI tests (uses MockProvider — no IBM credentials needed)
pytest tests/unit/test_ai/ -v
```

### Test Structure

```
tests/
├── unit/
│   ├── test_matcher.py          ← key gen, duplicate detection
│   ├── test_reconciler.py       ← matching, missing, extra
│   ├── test_comparator.py       ← field comparison
│   ├── test_transformations.py  ← value map application
│   ├── test_quality.py          ← null, encoding, format checks
│   ├── test_relationships.py    ← FK validation, orphan detection
│   ├── test_reporting.py        ← JSON/CSV/XLSX/HTML output
│   ├── test_connectors.py       ← CSV, XLSX, Parquet connectors
│   └── test_ai/
│       ├── test_analyzer.py     ← clustering, sampling
│       ├── test_mock_provider.py
│       └── test_schemas.py
│
├── integration/
│   ├── test_full_pipeline.py    ← end-to-end CSV validation
│   ├── test_sql_connector.py    ← needs PostgreSQL
│   └── test_api.py              ← needs running API
│
├── performance/
│   └── test_benchmarks.py       ← 10K, 100K, 1M datasets
│
└── fixtures/
    ├── source.csv
    ├── target.csv
    ├── missing.csv              ← records in source not in target
    ├── extra.csv                ← records in target not in source
    ├── duplicate.csv            ← duplicate business keys
    ├── transformed.csv          ← source values that transform to target values
    ├── unicode.csv              ← encoding/Unicode edge cases
    ├── invalid.csv              ← invalid formats (dates, emails, etc.)
    ├── source.xlsx              ← XLSX equivalent of source.csv
    └── configs/
        ├── basic.yaml
        ├── full.yaml
        └── ai_mock.yaml
```

---

## Code Standards

### Python

- Python 3.11+
- Type hints on all public functions and methods
- Docstrings on all public classes and functions
- Polars for all DataFrame operations — no pandas, no iterrows()
- `ruff` for linting and formatting
- `mypy` for type checking

```bash
# Lint and format
ruff check src/ tests/
ruff format src/ tests/

# Type check
mypy src/migration_lens/
```

### TypeScript / React

- TypeScript strict mode
- Functional components only
- No `any` types
- ESLint + Prettier

```bash
cd frontend
npm run lint
npm run typecheck
npm run format
```

---

## Project Layout

```
migration-lens/
│
├── AGENTS.md               ← Permanent engineering rules (read this first)
├── README.md
├── migration-lens-plan.md  ← Implementation plan (updated as phases complete)
│
├── pyproject.toml          ← Python package config + dependencies
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── .gitignore
│
├── configs/
│   └── examples/           ← Example YAML configs
│
├── src/
│   └── migration_lens/     ← Core Python package
│
├── backend/
│   └── migration_lens_api/ ← FastAPI application
│
├── frontend/               ← React + Vite + Tailwind
│
├── tests/                  ← All tests
│
├── docs/                   ← This documentation
│   ├── architecture.md
│   ├── configuration.md
│   ├── connectors.md
│   ├── ai.md
│   ├── performance.md
│   └── development.md
│
└── scripts/
    └── generate_fixtures.py ← Synthetic test data generator
```

---

## Adding a New Feature

### New Connector

1. Create `src/migration_lens/connectors/your_connector.py`
2. Implement `BaseConnector` Protocol
3. Register in `ConnectorFactory`
4. Add unit tests with fixture file
5. Document in `docs/connectors.md`

See [connectors.md](connectors.md) for full guide.

### New Quality Rule

1. Add rule to `src/migration_lens/quality/rules.py`
2. Add Pydantic field to `QualityConfig` in `src/migration_lens/models/config.py`
3. Add YAML documentation to `docs/configuration.md`
4. Add unit test with fixture demonstrating the rule

### New CLI Command

1. Create `src/migration_lens/cli/your_command.py`
2. Register in `src/migration_lens/cli/__init__.py` app
3. Make it testable without running the full API
4. Add integration test

---

## Environment Variables

Copy `.env.example` to `.env` and fill in values:

```bash
cp .env.example .env
```

Never commit `.env`. It is in `.gitignore`.

Never hardcode credentials anywhere in source code.

---

## CI/CD

GitHub Actions runs on every push and pull request:

```
.github/workflows/ci.yml

Steps:
1. Install Python dependencies
2. ruff lint + format check
3. mypy typecheck
4. pytest unit tests + coverage
5. Frontend lint + typecheck
6. Frontend build
```

Pull requests require all checks to pass.

---

## Bob / AI Agent Usage

When using Bob or another AI agent to work on this project:

1. Always read `AGENTS.md` first for permanent engineering rules
2. Read `migration-lens-plan.md` for current phase and context
3. Implement one sub-task at a time
4. Run `pytest` after each sub-task
5. Update plan status (`[ ]` → `[x]`) after completion
6. Never bulk-implement multiple phases in one session
7. Ask before running Docker commands, database migrations, or destructive operations
