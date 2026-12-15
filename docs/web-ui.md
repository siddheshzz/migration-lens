# Migration Lens web UI

A self-hosted web app: React UI → FastAPI → the Polars engine. Run it on your
laptop or on a VM inside the client's network and open it in a browser.

```
Browser (React, frontend/)  →  FastAPI (src/migration_lens/api)  →  engine (Polars)
                                      │
                         SQLite / Postgres (runs, results)
                         data/workspace/ (uploads, load files, rejects)
```

## The flow

1. **Sources**: upload the old-system export and the new-org export (CSV/XLSX).
   Every column is profiled: fill rate, unique, detected shape (date format,
   10-digit vs +91 phone, short value lists).
2. **Mapping**: the engine suggests a source column for every target field,
   with confidence, the reason, a transform when the shapes differ (date
   format, +91 prefix, picklist value map) and a match key. Nothing is
   approved automatically. A reviewer approves or rejects each row (or bulk
   approves ≥ 90 %), fixes picklist values, and can only continue when every
   row has a decision. The reviewer's name is recorded on each approval.
3. **Transform**: approved rules are applied to every source row →
   `load_<Object>.csv` (ready for Data Loader / Bulk API upsert),
   `rejects_<Object>.csv` (each row with the reason it was stopped) and
   `mapping_<Object>.json` (the frozen mapping, for audit).
4. **Validate**: source vs new-org export, matched on the key, with the
   approved rules → matched / missing / extra / grouped field mismatches.

## Run it

### Quick start (one process, no Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[api,dev]"
python scripts/make_demo_data.py            # optional demo files in data/demo/

cd frontend && npm install && npm run build && cd ..
uvicorn migration_lens.api.main:app --port 8000
# open http://localhost:8000  (UI and API on one port; SQLite by default)
```

### Development (hot reload)

```bash
uvicorn migration_lens.api.main:app --reload --port 8000   # terminal 1
cd frontend && npm run dev                                  # terminal 2 → http://localhost:5173
```

### Docker (nothing else to install)

```bash
docker compose up --build    # open http://localhost:8000  (UI + API, Postgres inside)
```

Images: Node 22 (builds the UI), Python 3.12 (API), PostgreSQL 17. No `.env` needed.

## Try it with the demo data

Upload `data/demo/old_org_contacts.csv` as the old system export and
`data/demo/new_org_contacts_export.csv` as the new org export. Planted defects:
5 missing contacts, 2 extra, 6 mangled e-mails, 4 renamed cities, 3 unknown
status codes (`X`). Expected result: 400 source / 397 target / 395 matched /
5 missing / 2 extra; Birthdate and MobilePhone match after their transforms.

## Tests

```bash
pytest                                   # engine + API (incl. tests/integration/test_workspace_api.py)
cd frontend && npm test                  # UI logic (approval rules, value maps, grouping)

# Browser end-to-end on the demo data (server must be running):
pip install playwright && playwright install chromium
python frontend/e2e/e2e_demo.py --base http://localhost:8000 --shots e2e-shots
```

Screenshots from the end-to-end run are in `docs/screenshots/`.

## Not built yet

* Sign-in and roles (the UI asks for a reviewer name; designs exist on the canvas).
* Connecting orgs/databases from the UI and loading into Salesforce via the
  Bulk API (the load file is produced; load it with Data Loader for now).
* Load-order planning across objects.
