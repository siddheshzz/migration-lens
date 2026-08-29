# Migration Lens — Engineering Rules

> This file is the authoritative source of engineering rules for this project.
> Every agent, contributor, and developer must read this before making any changes.
> These rules do not change without a deliberate decision recorded in git history.

---

## 1. Determinism is Non-Negotiable

Given the same `source + target + configuration + engine version`, the system must always
produce the same result.

- Deterministic validation is **authoritative**
- AI is **advisory only**
- AI must never silently change PASS/FAIL results
- AI suggestions require human approval before entering configuration
- After any configuration change, the deterministic engine must re-run

The enforcement boundary is absolute:

```
DETERMINISTIC CORE  →  Structured Results  →  Optional AI Advisor  →  Human Approval  →  Config  →  Re-run
```

---

## 2. Data Processing Rules

- **Polars is the primary processing engine** — use it from day 1
- **No `iterrows()`** — ever. No row-by-row Python loops over DataFrames
- **No unnecessary DataFrame copies** — transform in-place with `.with_columns()`
- **No Pandas as primary engine** — Pandas only where a dependency genuinely requires it
- Use `polars.scan_*` (lazy) for files > 50MB
- XLSX is an **input/output format** only — never used as internal processing format
- All connectors return `polars.DataFrame` — no exceptions

---

## 3. Row Order Is Irrelevant

Records are matched by **business/composite key**, never by row position.

```
Source row 10  == Target row 10,001  IF their composite keys match
```

The matching engine uses a Polars outer join on `__key__`. No positional assumptions anywhere.

---

## 4. Connector Isolation

- The engine never knows what format the data came from
- Every connector returns a normalized `polars.DataFrame`
- Adding a new connector requires only a new file in `connectors/` and registration in `ConnectorFactory`
- The engine does not change when a new connector is added

---

## 5. AI Provider Isolation

- The core engine **never imports vendor-specific AI code**
- `WatsonxProvider` lives only in `src/migration_lens/ai/providers/watsonx.py`
- All AI access goes through the `AIAnalyzer` Protocol
- `MockProvider` must exist and work without any external API — used in all tests
- **Tests must pass without IBM credentials** — CI uses MockProvider only
- `LocalProvider` and `WatsonxProvider` are optional dependencies

---

## 6. Secrets and Privacy

- **No secrets committed** to source control — ever
- Use `.env` files (gitignored) and environment variables
- `.env.example` documents all required variables with empty values
- No production or real PII in test fixtures — **synthetic data only**
- Do not log: passwords, API keys, tokens, patient names, email addresses, phone numbers, DOBs, healthcare information
- AI receives only sampled/masked data — never full raw datasets

---

## 7. API and Engine Separation

- **Zero reconciliation logic in API route handlers**
- Route handlers call `ValidationOrchestrator` — they never re-implement matching/comparison
- The API is a thin adapter: HTTP → engine → results
- The CLI must work completely independently of the web API
- Background jobs in v1 use FastAPI `BackgroundTasks` — no Celery until proven necessary

---

## 8. Performance Discipline

- **Benchmark before optimizing** — no optimization without measured evidence
- Run benchmarks on: 10K, 100K, 1M record datasets
- Record benchmark results in `docs/performance.md` after any significant change
- **No Rust** without benchmark evidence demonstrating a Polars bottleneck
- Use `--profile` flag output before claiming a bottleneck exists

---

## 9. Testing Rules

- Every new public function or class gets a unit test
- All AI tests use `MockProvider` — no live external API calls in CI
- Integration tests requiring PostgreSQL are tagged `@pytest.mark.integration`
- Performance tests are tagged `@pytest.mark.performance`
- `pytest tests/unit/` must pass with no external services running
- Test fixtures contain only synthetic data

---

## 10. Code Quality

- Type hints on all public functions, methods, and class attributes
- Docstrings on all public classes and functions
- `ruff` for linting and formatting
- `mypy` for type checking
- No `type: ignore` without an explanatory comment
- No silent exception swallowing — errors are logged with context and re-raised or reported
- No placeholder endpoints that claim to work when they do not

---

## 11. Bob / Agent Usage Discipline

When using Bob or any AI coding agent:

1. **Read this file first** every session
2. **Read `migration-lens-plan.md`** to understand current phase and status
3. Implement **one sub-task at a time**
4. Run `pytest tests/unit/` after every sub-task
5. Update plan status: `[ ] pending` → `[x] done`
6. Add discovered constraints to the next sub-task's context in the plan
7. **Never bulk-implement multiple phases** in one session
8. **Ask before**:
   - Installing new dependencies
   - Running database migrations
   - Running Docker commands
   - Git operations that alter history
   - Deleting or overwriting files unrelated to the current task
9. Never regenerate files that already work just to change style
10. Prefer incremental edits over full rewrites

---

## 12. Open-Source Standards

- Every PR must have a clear description of what changed and why
- Breaking changes documented in CHANGELOG
- New connectors include documentation in `docs/connectors.md`
- No fake functionality — do not create endpoints or features that silently do nothing
- Backwards compatibility preserved where practical
- `docker compose up --build` must always produce a working system

---

## 13. Frontend Rules

- React + TypeScript + Vite + Tailwind — no Next.js unless SSR is demonstrated necessary
- No `any` types in TypeScript
- API base URL via `VITE_API_URL` environment variable — never hardcoded
- AI analysis UI must clearly label: "AI-generated · Advisory · Not authoritative"
- All AI suggestions show: confidence, provider, model, approval status

---

## 14. Database Rules

- PostgreSQL stores: projects, validation runs, result summaries, AI suggestions, audit metadata
- **Do not store full source/target row data in PostgreSQL** — use file/object storage for large datasets
- Every AI suggestion approval/rejection writes an audit log entry
- Alembic for all schema migrations — no raw `CREATE TABLE` in application code

---

## 15. The Final Rule

When in doubt, ask:

> "Does this change make the deterministic engine less deterministic?"

If yes — reject it.

> "Does this add complexity without a demonstrated need?"

If yes — defer it.

> "Would this commit real PII or credentials?"

If yes — stop immediately.
