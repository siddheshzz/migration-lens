# Migration Lens: complete guide

> A self-hosted web app that helps teams move data from old systems (an old
> Salesforce org, a Drupal site, Excel/CSV exports) into a **new Salesforce
> org**: it automates the tedious mapping and checking work, while a person
> approves every rule before anything is used.

**The rule behind everything:** *the machine proposes, a person approves, then it runs.*

---

## Contents

1. [The problem](#1-the-problem)
2. [What Migration Lens does](#2-what-migration-lens-does)
3. [Walkthrough with screenshots](#3-walkthrough-with-screenshots)
   - [Overview](#31-overview)
   - [Step 1: Sources](#32-step-1--sources)
   - [Step 2: Mapping review](#33-step-2--mapping-review)
   - [Step 3: Transform](#34-step-3--transform)
   - [Step 4: Validate](#35-step-4--validate)
4. [How it works inside](#4-how-it-works-inside)
5. [Architecture](#5-architecture)
6. [Running it](#6-running-it)
7. [Try it with the demo data](#7-try-it-with-the-demo-data)
8. [API reference](#8-api-reference)
9. [Using the engine without the UI (CLI + YAML)](#9-using-the-engine-without-the-ui-cli--yaml)
10. [Tests](#10-tests)
11. [Project structure](#11-project-structure)
12. [What is not built yet](#12-what-is-not-built-yet)

---

## 1. The problem

A client already runs a Salesforce org. Because of new features, several systems
being merged into one, telephony integration and so on, a new firm builds a
**new Salesforce org**. Now the data has to move:

- **Old org → new org.** Standard objects (Account, Contact, Case) and custom
  objects, where field names, field types and even the object a field lives on
  may have changed (`Mobile_No__c` → `MobilePhone`, `Status__c` codes `A/I/P`
  → picklist labels `Active/Inactive/Pending`).
- **Other systems → new org.** Drupal users, Excel sheets from other teams,
  database tables.

The usual way to do this is with spreadsheets: export everything to Excel, build a mapping sheet by hand,
transform with formulas or scripts, load with Data Loader, then compare
hundreds of thousands of rows by eye. It is slow, hard to repeat for every
test run, and mistakes (a wrong date format, an unmapped picklist value, a
contact that silently didn't load) are found late.

## 2. What Migration Lens does

| Stage | Automated by the tool | Controlled by a person |
|---|---|---|
| **Profile** | Reads each export and describes every column: fill rate, uniqueness, date format, phone format, short value lists | Uploads the right files |
| **Map** | Suggests the source column for every target field, with a confidence score and the reason | Approves or rejects every row; nothing is auto-approved |
| **Transform rules** | Detects when the two sides are shaped differently and proposes a rule (date format, +91 prefix, picklist value map) | Approves the rule, fixes unmapped values, chooses strict mode |
| **Match key** | Finds a column that is unique in the source and present in the target (e.g. `Id` → `Legacy_Id__c`) | Confirms or changes it |
| **Build load file** | Applies only approved rules to every row; writes a load-ready CSV, a rejects CSV with reasons, and the frozen mapping | Picks which fields are required |
| **Validate** | Reconciles source vs new org: matched, missing, extra, field mismatches grouped by cause | Reads the report and decides what to fix |

Every approval records **who** approved it, and sign-off is blocked until every
row has a decision.

---

## 3. Walkthrough with screenshots

All screenshots below come from the automated browser test
(`frontend/e2e/e2e_demo.py`) running the real app on the bundled demo data:
400 contacts exported from an old org, and the export of the same contacts from the new org.

### 3.1 Overview

![Overview: list of validation runs](docs/screenshots/06_overview.png)

The landing page lists every validation run, newest first, with its result
(**Passed** / **Not passed**), row counts and number of mismatches. Click a run
to reopen its full report. **New migration** starts the four-step wizard.

The **Reviewing as** box at the bottom of the sidebar holds your name. It is
stored with every approval you make. (Proper sign-in with roles is designed but
not built yet, see [section 12](#12-what-is-not-built-yet).)

### 3.2 Step 1: Sources

![Step 1: upload and profile both exports](docs/screenshots/01_sources.png)

Upload two files (CSV, TSV or XLSX, by drag-and-drop or file picker):

- **Old system export**: the data you are migrating from (here
  `old_org_contacts.csv`, 400 rows, 9 columns).
- **New org export**: an export of the object from the new org (Data Loader,
  Workbench or a report). Its **column names are the target fields**. After a
  load it also holds the loaded data, which is what Validate compares against.

Each file is profiled as soon as it lands, so problems show up **before** any mapping work:

| Profile column | Meaning |
|---|---|
| **Looks like** | Detected shape: `Date DD/MM/YYYY`, `Date YYYY-MM-DD`, `10-digit phone`, `+91 phone`, `Few distinct values` (likely a picklist), `Text` |
| **Filled** | Share of non-empty values. Under 50 % is highlighted (see `Fax` at 2 %: probably not worth migrating) |
| **unique** tag | Every value is present and different, so the column can serve as a match key |
| **Examples** | First distinct values |

Files are read **as text**, so IDs and phone numbers keep their leading zeros.

### 3.3 Step 2: Mapping review

This is the heart of the tool. After **Suggest mapping**, every target field
gets a proposed source column:

![Step 2: suggested mapping, nothing approved yet](docs/screenshots/02_mapping_suggested.png)

Reading one row, left to right:

| Column | What it shows |
|---|---|
| **Target field (new org)** | API name in the new org, with sample values from the new-org export |
| **Source column** | The suggested source column (a dropdown, so you can change it) with sample values |
| **Transform** | `Copy as is`, or the rule the tool proposes because the two sides look different |
| **Confidence** | 0–100 % plus the reason, e.g. *known synonym · 100% match after transform* |
| **Decision** | **Approve** / **Reject** |

What the engine worked out on its own for the demo data:

| Source → Target | Proposed rule | Why |
|---|---|---|
| `Id` → `Legacy_Id__c` | Copy as is (also chosen as **match key**) | `id`/`legacyid` are synonyms and 99 % of values overlap |
| `Mobile_No` → `MobilePhone` | **Add +91 prefix** | Source is 10-digit, target is `+91 …`; 99 % match after the rule |
| `DOB` → `Birthdate` | **Date DD/MM/YYYY → YYYY-MM-DD** (strict) | Both sides are dates in different formats; 100 % match after the rule |
| `Status` → `Member_Status__c` | **Value map A→Active, I→Inactive, P→Pending, S→Suspended** (strict) | Short value lists on both sides; `X` has no match |
| `City` → `MailingCity` | Copy as is | 100 % of values match |
| `Fax` | not used | 2 % filled, nothing similar in the target |

**The picklist panel** (right side) lists every old value with a dropdown of the
new org's values. `X` has no match, so it is highlighted and set to
**Send rows to rejects**. You can pick a value for it, or leave it.
**Strict** means a value missing from the map is *never* passed through
unchanged: the row goes to the rejects file instead. Changing a value map sends
the row back to *Needs review*, so it must be approved again.

**The match key panel** shows how records will be paired during validation.
The suggestion comes from a column that is unique in the source and whose
values appear in the target.

**Approve all ≥ 90 % confidence** approves only high-confidence rows and skips
any row that still has unmapped picklist values, so a person must look at it.

![Step 2: every row approved, sign-off unlocked](docs/screenshots/03_mapping_approved.png)

Each approved row shows **Approved · <reviewer>** and an **Undo** button. The
filter chips at the top count rows by status. **Freeze & continue** stays
disabled until *every* row is approved or rejected and a match key is chosen.

### 3.4 Step 3: Transform

![Step 3: load file built, 3 rows rejected with reasons](docs/screenshots/04_transform.png)

Tick the fields that are **required** in the new org (a row with an empty
required field is rejected), then **Run transform**. The engine applies only
the approved rules to every source row and produces three files:

| File | Contents |
|---|---|
| `load_Contact.csv` | One column per target field, values already converted (`+91 9362950628`, `1961-02-13`, `Inactive`). Ready for Data Loader or a Bulk API **upsert on the external ID** |
| `rejects_Contact.csv` | The original source rows that could not be loaded, each with a `__reject_reason__`. Here: 3 rows, `Member_Status__c: value 'X' could not be converted` |
| `mapping_Contact.json` | The frozen, approved mapping: what was used and who approved it. Keep it for audit |

The result card shows **400 source rows → 397 ready to load → 3 rejected**.
Nothing is silently dropped or guessed.

### 3.5 Step 4: Validate

![Step 4: reconciliation report](docs/screenshots/05_validation.png)

**Run validation** compares the old-system export with the new-org export,
record by record, using the match key and the approved rules (so a date in
`13/02/1961` correctly equals `1961-02-13`).

| Number | Meaning (demo data) |
|---|---|
| **Source records** 400 | Rows in the old system |
| **Target records** 397 | Rows in the new org |
| **Matched** 395 | Same key on both sides |
| **Missing in target** 5 | In the old system, not in the new org: did not load |
| **Extra in target** 2 | Only in the new org, e.g. created there directly |
| **Field mismatches** 13 | Matched records whose values differ after the rules |

**Mismatches, grouped** puts similar problems together so 10,000 mismatches don't
mean 10,000 lines to read:

| Field | What is wrong | Rows | Example |
|---|---|---|---|
| `Email` | Different value | 6 | `…@example.in → …@exmaple.in` (typo introduced during the load) |
| `MailingCity` | Different value | 4 | `Mumbai → Bombay` |
| `Member_Status__c` | **Rule could not convert value** | 3 | `X → ∅` (strict value map) |

`Birthdate` and `MobilePhone` don't appear: their approved transforms
explain the differences, so they count as matches. Missing and extra record IDs are listed
below the table, and **Download JSON** saves the full result.

---

## 4. How it works inside

### 4.1 Mapping suggestions (`src/migration_lens/engine/suggest.py`)

Fully deterministic; no AI is needed.

1. **Profile** every column: fill rate, distinct count, uniqueness, shape
   (date format detection tries `YYYY-MM-DD`, `DD/MM/YYYY`, `MM/DD/YYYY`, … and
   accepts a format only if ≥ 95 % of values parse; a day over 12 settles
   DD/MM vs MM/DD).
2. **Score every source × target pair**:
   - *Name similarity*: normalised names (`Email_Address__c` → `emailaddress`)
     are compared: exact = 1.0, known synonym group (`dob`/`birthdate`,
     `mobile`/`mobilephone`, `id`/`legacyid`, …) = 0.9, one name contained
     in the other = 0.82, otherwise string similarity.
   - *Value overlap*: share of distinct values found on both sides.
   - `score = 0.75 × name + 0.25 × overlap`; a pair with ≥ 90 % value overlap
     is boosted even if the names differ.
3. **Assign one-to-one**, best scores first.
4. **Propose a transform** when shapes differ (date → date in another format,
   10-digit → +91 phone, short value list → value map using exact, prefix
   (`A` → `Active`), then contains matching). Confidence is recalculated on
   the **converted** values.
5. **Propose a match key**: a mapped pair whose source is unique and whose
   values overlap ≥ 80 % with the target, preferring ID-like names.

Every suggestion starts with status `suggested`.

### 4.2 Transformation rules (`engine/transformations.py`)

| Rule | Example params | Strict behaviour |
|---|---|---|
| `value_map` | `{A: Active, I: Inactive}` | unmapped value → null → row rejected |
| `date_format` | `from_format: "%d/%m/%Y"`, `to_format: "%Y-%m-%d"` | unparseable date → null → row rejected. Non-strict keeps the original text so the failure stays visible |
| `regex_replace` | `pattern: "^(\d{10})$"`, `replacement: "+91 $1"` | n/a |
| `boolean_map`, `trim`, `lowercase`, `uppercase` | | n/a |

All rules are vectorised Polars expressions (no row-by-row Python loops).

### 4.3 Load file builder (`engine/transformer.py`)

Uses only mappings with `status: approved`. For each row it collects every
reason the row can't be loaded: a strict rule turned a real value into
null, or a required field is empty. Rows with no reasons go to the load file;
the others go to rejects, original values plus `__reject_reason__`.
Approved rows with no source column can supply a **default value**
(e.g. `Region__c = West India`).

### 4.4 Reconciliation (`engine/orchestrator.py` and friends)

1. Build a key column on each side from the key fields (trimmed, lowercased;
   optional key transforms, e.g. reformat a date before matching).
   A blank key part counts as empty text, so a contact with no phone still
   matches. A key that is blank in *every* part can't be matched and is
   reported as missing/extra, **never silently dropped**.
2. Detect duplicate keys on each side.
3. Anti-join for missing and extra, inner join for matched.
4. For each approved field: apply the rule to the source value, compare it with the target
   (whitespace trimmed), and classify differences as `value_mismatch`, `null_mismatch` or
   `transform_failed`.
5. Run optional quality and relationship (orphan lookup) checks.
6. `passed` is true only when nothing is missing, extra or mismatched.

---

## 5. Architecture

```
┌────────────────────┐    /api/v1     ┌──────────────────────────┐
│  Browser           │ ─────────────▶ │  FastAPI                 │
│  React + Vite + TS │                │  src/migration_lens/api  │
│  frontend/         │ ◀───────────── │  routes.py, workspace.py │
└────────────────────┘                └────────────┬─────────────┘
                                                   │
                           ┌───────────────────────┼────────────────────────┐
                           ▼                       ▼                        ▼
               ┌──────────────────────┐ ┌────────────────────┐ ┌─────────────────────┐
               │ Engine (Polars)      │ │ SQLite / Postgres  │ │ data/workspace/     │
               │ suggest, transformer │ │ validation runs,   │ │ uploads/, outputs/  │
               │ orchestrator, …      │ │ results JSON       │ │ (load + rejects)    │
               └──────────────────────┘ └────────────────────┘ └─────────────────────┘
```

- **Why a web app, not a desktop app:** several people (consultant, business
  analyst, client data owner) review and approve the same mapping. A shared web
  app gives everyone one place to do it. It is **self-hosted** (your laptop or a VM
  inside the client network), so client data never leaves that network.
  A desktop wrapper (Tauri/Electron) around the same UI is possible later.
- The **API is a thin layer**: all logic lives in the engine and is unit tested.
- Validation runs execute as **background tasks**; the UI polls for the result.
- After `npm run build`, FastAPI also **serves the UI**, so one process and one port run everything.

---

## 6. Running it

**Requirements:** with Docker, only Docker Desktop. Without Docker: Python 3.11+ (3.12 recommended) and Node 20+ (22 LTS recommended).

### Quick start (one process, SQLite)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[api,dev]"

python scripts/make_demo_data.py            # writes data/demo/*.csv

cd frontend && npm install && npm run build && cd ..
uvicorn migration_lens.api.main:app --port 8000
```

Open **http://localhost:8000**.

### Development (hot reload)

```bash
uvicorn migration_lens.api.main:app --reload --port 8000    # terminal 1
cd frontend && npm run dev                                   # terminal 2
```

Open **http://localhost:5173**. Vite forwards `/api` to port 8000.

### Docker (recommended: nothing else to install)

Needs only **Docker Desktop** (Mac/Windows) or Docker Engine 24+ with
Compose v2.24+. Python and Node are inside the images:

| Part | Image | Version |
|---|---|---|
| Web UI build | `node:22-bookworm-slim` | Node 22 LTS |
| API + engine | `python:3.12-slim-bookworm` | Python 3.12 |
| Database | `postgres:17-alpine` | PostgreSQL 17 |

```bash
docker compose up --build
```

Open **http://localhost:8000**: the web UI and the API on one port (API docs
at `/docs`). The first build takes a few minutes; later starts take seconds.

| Command | What it does |
|---|---|
| `docker compose up --build -d` | Run in the background |
| `docker compose logs -f app` | Follow the app's logs |
| `docker compose down` | Stop (keeps data) |
| `docker compose down -v` | Stop and **delete** the database and uploaded files |
| `docker compose up --build` after a code change | Rebuild and restart |

No `.env` is needed. Uploaded files and generated load/rejects files are kept
in the `workspace` volume, and run history in the `pgdata` volume. Postgres
is not exposed on your machine (so it can't clash with a local Postgres);
uncomment the `ports` lines in `docker-compose.yml` to reach it on `localhost:5433`.

### Settings (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./migration_lens.db` | Run history; use Postgres in shared setups |
| `MIGRATION_LENS_DATA_DIR` | `./data/workspace` | Uploaded files and generated load/rejects files |
| `MIGRATION_LENS_FRONTEND_DIST` | `frontend/dist` | Built UI served by FastAPI |
| `VITE_API_URL` | `http://localhost:8000` | Where the dev server (`npm run dev`) forwards `/api` |
| `SALESFORCE_ACCESS_TOKEN` + `SALESFORCE_INSTANCE_URL`, or `SALESFORCE_USERNAME` / `PASSWORD` / `SECURITY_TOKEN` | | Credentials for the Salesforce connector (CLI/YAML) |

---

## 7. Try it with the demo data

```bash
python scripts/make_demo_data.py
```

| File | Rows | What it is |
|---|---|---|
| `data/demo/old_org_contacts.csv` | 400 | Old org: `Id, First_Name, Last_Name, Email_Address, Mobile_No (10-digit), DOB (DD/MM/YYYY), Status (A/I/P/S/X), City, Fax` |
| `data/demo/new_org_contacts_export.csv` | 397 | New org: `Legacy_Id__c, FirstName, LastName, Email, MobilePhone (+91), Birthdate (ISO), Member_Status__c (labels), MailingCity` |

Problems planted on purpose (the generator uses a fixed seed, so you always get the same set):

| Problem | Count | Where you see it |
|---|---|---|
| Contacts that never reached the new org | 5 | Validate: *Missing in target* |
| Contacts that exist only in the new org | 2 | Validate: *Extra in target* |
| E-mail domain typo (`exmaple.in`) | 6 | Validate: `Email` mismatches |
| City renamed (Mumbai → Bombay, …) | 4 | Validate: `MailingCity` mismatches |
| Status code `X` with no picklist value | 3 | Mapping: unmapped value; Transform: rejects; Validate: *Rule could not convert value* |

In the app: **New migration**, upload the two files, **Suggest mapping**,
**Approve all ≥ 90 %**, approve `Member_Status__c`, **Freeze & continue**,
**Run transform**, **Continue to validation**, **Run validation**.

---

## 8. API reference

Base path `/api/v1`. Interactive docs at **`/docs`**.

| Method & path | Purpose |
|---|---|
| `GET /health` | Health and version |
| `POST /files` | Upload CSV/TSV/XLSX (multipart `file`). Returns `file_id`, `rows`, column profiles |
| `GET /files/{file_id}` | Profile of an uploaded file |
| `POST /mappings/suggest` | `{source_file_id, target_file_id}` → `{mappings[], key, unmapped_source[]}` |
| `POST /transform` | `{source_file_id, mappings[], required[], object_name}` → counts, preview, rejects, file names |
| `GET /outputs/{job_id}/{name}` | Download `load_*.csv`, `rejects_*.csv`, `mapping_*.json` |
| `POST /validate/mapping` | `{name, source_file_id, target_file_id, key, mappings[]}` → `202 {run_id}` |
| `POST /validate` | Run from a raw YAML config `{config_yaml}` → `202 {run_id}` |
| `GET /runs` | Recent runs (`limit`, `offset`) |
| `GET /runs/{run_id}` | Run summary |
| `GET /runs/{run_id}/result` | Status, and the full result when completed |

A mapping object:

```json
{
  "source": "Status",
  "target": "Member_Status__c",
  "status": "approved",
  "transform": {
    "type": "value_map",
    "params": {"A": "Active", "I": "Inactive", "P": "Pending", "S": "Suspended"},
    "strict": true
  },
  "default": null,
  "approved_by": "Soma (QA)"
}
```

Only rows with `"status": "approved"` are used by `/transform` and `/validate/mapping`.

---

## 9. Using the engine without the UI (CLI + YAML)

The web UI turns the approved mapping into the same YAML the CLI uses, so
runs can be repeated in scripts or CI:

```yaml
name: Contact
source: {type: csv, path: data/demo/old_org_contacts.csv, options: {infer_schema: false}}
target: {type: csv, path: data/demo/new_org_contacts_export.csv, options: {infer_schema: false}}

key:
  source_fields: [Id]
  target_fields: [Legacy_Id__c]

field_mappings:
  - {source: First_Name, target: FirstName}
  - source: DOB
    target: Birthdate
    transformations:
      - {type: date_format, params: {from_format: "%d/%m/%Y", to_format: "%Y-%m-%d"}, strict: true}
  - source: Mobile_No
    target: MobilePhone
    transformations:
      - {type: regex_replace, params: {pattern: "^(\\d{10})$", replacement: "+91 $1"}}
  - source: Status
    target: Member_Status__c
    transformations:
      - {type: value_map, params: {A: Active, I: Inactive, P: Pending, S: Suspended}, strict: true}
```

```bash
migration-lens validate --config contact.yaml
```

The Salesforce connector reads straight from an org with SOQL (credentials only
from environment variables):

```yaml
target:
  type: salesforce
  options:
    soql: "SELECT Legacy_Id__c, FirstName, LastName, Email, Account.Legacy_Id__c FROM Contact"
    domain: test     # sandbox
    bulk: true
```

Lookup fields come back flattened (`Account.Legacy_Id__c`).

---

## 10. Tests

| Suite | Command | Covers | Result |
|---|---|---|---|
| Python unit + integration | `pytest` | Engine, connectors, reporting, API, plus the whole upload → suggest → transform → validate flow on demo data (`tests/integration/test_workspace_api.py`) | **178 passed, 1 skipped** |
| Frontend logic | `cd frontend && npm test` | Approval rules (sign-off blocked while undecided, reviewer recorded, bulk approve skips unresolved picklists), value-map edits, mismatch grouping | **5 passed** |
| Browser end-to-end | `python frontend/e2e/e2e_demo.py --base http://localhost:8000 --shots e2e-shots` | Clicks through the real UI in Chrome and checks the numbers on screen; saves the screenshots used in this README | **Passed** |

The skipped test needs the optional `simple-salesforce` package.

For the browser test: `pip install playwright && playwright install chromium`
(or pass `--chrome /path/to/chrome`), and the server must be running.

---

## 11. Project structure

```
migration-lens/
├── src/migration_lens/
│   ├── engine/
│   │   ├── suggest.py          # profiling + mapping/transform/key suggestions
│   │   ├── transformer.py      # approved mappings → load file + rejects
│   │   ├── transformations.py  # value_map, date_format, regex_replace, … (strict mode)
│   │   ├── matcher.py          # composite keys (null-safe), duplicate detection
│   │   ├── reconciler.py       # matched / missing / extra
│   │   ├── comparator.py       # field-level comparison, mismatch types
│   │   └── orchestrator.py     # one validation run end to end
│   ├── connectors/             # csv, xlsx, parquet, sql, salesforce, rest api
│   ├── api/
│   │   ├── main.py             # FastAPI app (+ serves frontend/dist)
│   │   ├── routes.py           # /validate, /runs
│   │   └── workspace.py        # /files, /mappings/suggest, /transform, /validate/mapping, /outputs
│   ├── quality/  reporting/  cli/  ai/  models/
├── frontend/
│   ├── src/
│   │   ├── pages/              # Overview, NewMigration (wizard), RunPage
│   │   ├── components/         # UploadBox, MappingStep, TransformStep, ResultsView
│   │   ├── api.ts  logic.ts  types.ts  styles.css
│   │   └── logic.test.ts
│   └── e2e/e2e_demo.py         # browser end-to-end test
├── scripts/make_demo_data.py
├── data/demo/                  # demo CSVs
├── docs/screenshots/           # images used in this README
├── tests/                      # unit/, integration/, performance/
└── docker-compose.yml
```

---

## 12. What is not built yet

| Area | Status |
|---|---|
| **Sign-in and roles** (consultant, business analyst, client data owner, viewer) | Designed on the canvas; the app currently asks for a reviewer name |
| **Connect orgs and databases from the UI** (Log in with Salesforce, Drupal MySQL form) | Designed; connectors exist in the engine (`salesforce`, `sql`) but are not wired to the UI |
| **Load into Salesforce from the app** (Bulk API 2.0 upsert, sandbox first, production locked behind approvals) | Designed; for now load `load_<Object>.csv` with Data Loader |
| **Load plan across objects** (parents before children, second pass for self-lookups) | Designed |
| **Multi-object projects** and saved mapping versions | Planned |
| **AI suggestions** for mismatch causes | Engine has an advisory AI layer; not shown in the UI. AI never decides pass/fail |
| Mismatch examples show keys **lowercased** (`003old00040`) | Matching ignores case; the data itself is unchanged |
