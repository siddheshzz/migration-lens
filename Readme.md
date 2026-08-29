# Migration lens

> An open-source, configurable data reconciliation and data-quality framework for validating large-scale data migrations.

**Migration lens** is a developer-focused framework for comparing source and target datasets during data migrations.

It was initially designed around a real-world problem:

> How do you confidently validate tens or hundreds of thousands of records across multiple objects, fields, transformations, and relationships without manually checking records one by one?

The project automates:

* Source vs target record reconciliation
* Composite/business key generation
* Duplicate detection
* Missing/extra record detection
* Field-level comparison
* Transformation validation
* Data-quality checks
* Encoding and Unicode anomaly detection
* Relationship validation
* Configurable validation rules
* Machine-readable results
* Human-readable Excel/CSV/HTML reports

The long-term goal is to support:

**Excel/CSV → Database → Salesforce/API → Other systems**

through a common validation engine.

---

## Why this project exists

Data migration testing is often approached as:

```text
Export source data
        ↓
Export target data
        ↓
Open Excel
        ↓
Compare
        ↓
Find mismatches
        ↓
Repeat for every object
        ↓
Repeat for every program
        ↓
Repeat for every migration run
```

This works for small datasets.

It becomes painful when you have:

* 90,000+ records
* 50+ columns
* multiple objects
* multiple programs
* different source/target schemas
* transformations
* lookup relationships
* duplicate records
* missing records
* inconsistent encodings
* multiple migration runs

The goal of Migration QA is to turn this into:

```text
Source ────────────────┐
                       │
                       ▼
                Migration QA Engine
                       │
          ┌────────────┼────────────┐
          │            │            │
          ▼            ▼            ▼
     Reconciliation  Data Quality  Relationships
          │            │            │
          └────────────┼────────────┘
                       ▼
                 Results Store
                       │
             ┌─────────┼─────────┐
             ▼         ▼         ▼
           JSON      Excel      HTML
                       │
                       ▼
                   QA / UAT
```

---

# Core Features

## 1. Source vs Target Reconciliation

Compare datasets between a source and target system.

Example:

```text
Source records: 90,452
Target records: 90,452

Matched:         90,380
Missing:              0
Extra:                0
Mismatched:          72
```

---

## 2. Composite Key / Business Key Matching

Not every migration preserves the original database identifier.

Migration QA can construct a deterministic key from multiple columns.

For example:

```text
FirstName + LastName + DateOfBirth + Phone
```

produces:

```text
JOHN|SMITH|1985-04-10|9876543210
```

This allows source and target records to be matched even when their internal IDs are different.

The framework should also detect when the supposedly unique key is not actually unique.

Example:

```text
Composite key duplicates found: 14

Key                                      Count
------------------------------------------------
JOHN|SMITH|1985-04-10|9876543210          3
JANE|DOE|1990-03-22|9123456780             2
...
```

---

# 3. Field-Level Comparison

Once records are matched, individual fields can be compared.

Example:

```text
Record ID: PAT-12345

Field          Source              Target              Result
----------------------------------------------------------------
FirstName      John                John                 PASS
LastName       Smith               Smith                PASS
DOB            1985-04-10          1985-04-10           PASS
Phone          9876543210          9876543210           PASS
Email          john@test.com       john@test.com        PASS
Status         A                   Active               FAIL*
```

The `*` case is important.

A migration may intentionally transform values.

Therefore the framework must understand transformation rules.

---

# 4. Transformation Validation

Example:

```yaml
transformations:
  Status:
    A: Active
    I: Inactive
    P: Pending
```

The validator should not simply perform:

```text
source == target
```

Instead:

```text
source
   ↓
transformation rule
   ↓
expected target
   ↓
actual target
   ↓
comparison
```

Example:

```text
Source: A
Expected: Active
Actual: Active

PASS
```

---

# 5. Data Quality Validation

Migration QA should not only ask:

> "Does the target equal the source?"

It should also ask:

> "Is the data itself valid?"

Examples:

* Null values
* Duplicate values
* Empty strings
* Leading/trailing whitespace
* Unexpected characters
* Unicode/encoding problems
* Non-printable characters
* Invalid dates
* Invalid email addresses
* Invalid phone numbers
* Unexpected formats
* Invalid enumerations

Example:

```text
Data Quality Report
------------------------------------------------

Issue                         Count
------------------------------------------------
Encoding anomalies              12
Leading/trailing whitespace     37
Invalid dates                    4
Invalid emails                   8
Unexpected characters            3
Duplicate business keys          5
```

---

# 6. Relationship Validation

Data migration is not only about individual records.

Objects often depend on other objects.

Example:

```text
Account
   │
   └── Contact
          │
          └── Patient
                 │
                 ├── Program Enrollment
                 │
                 └── Appointment
```

The framework should eventually validate relationships such as:

```text
Every Contact.AccountId
        ↓
must reference
        ↓
a valid Account
```

And:

```text
Every Appointment.PatientId
        ↓
must reference
        ↓
a valid Patient
```

This helps identify orphaned records.

---

# Architecture

The project should be designed as a reusable engine rather than a collection of scripts.

```text
                         ┌─────────────────────┐
                         │       CLI           │
                         └──────────┬──────────┘
                                    │
                         ┌──────────▼──────────┐
                         │       API           │
                         └──────────┬──────────┘
                                    │
                  ┌─────────────────▼─────────────────┐
                  │       Migration QA Engine         │
                  │                                   │
                  │  ┌──────────┐   ┌─────────────┐  │
                  │  │ Matching │   │ Comparison  │  │
                  │  └──────────┘   └─────────────┘  │
                  │                                   │
                  │  ┌──────────┐   ┌─────────────┐  │
                  │  │Transform │   │ Data Quality│  │
                  │  └──────────┘   └─────────────┘  │
                  │                                   │
                  │  ┌──────────┐   ┌─────────────┐  │
                  │  │Relations │   │ Reporting   │  │
                  │  └──────────┘   └─────────────┘  │
                  └─────────────────┬─────────────────┘
                                    │
                  ┌─────────────────▼─────────────────┐
                  │          Data Connectors          │
                  │                                   │
                  │ CSV │ XLSX │ Parquet │ SQL │ API │
                  │ Salesforce │ PostgreSQL │ etc.   │
                  └───────────────────────────────────┘
```

The important design decision is:

> **The validation engine should not care where the data came from.**

It should receive normalized datasets.

For example:

```text
CSV ─────────┐
XLSX ────────┤
Parquet ─────┤
PostgreSQL ──┤──→ DataFrame/Table → Validation Engine
Salesforce ──┤
REST API ────┘
```

This allows connectors to evolve independently from the reconciliation engine.

---

# Proposed Project Structure

```text
migration-qa/
│
├── README.md
├── LICENSE
├── pyproject.toml
├── requirements.txt
│
├── configs/
│   ├── examples/
│   │   ├── contact.yaml
│   │   ├── account.yaml
│   │   └── patient.yaml
│   │
│   └── schemas/
│
├── src/
│   └── migration_qa/
│       │
│       ├── cli/
│       │
│       ├── connectors/
│       │   ├── csv.py
│       │   ├── xlsx.py
│       │   ├── parquet.py
│       │   ├── salesforce.py
│       │   └── sql.py
│       │
│       ├── engine/
│       │   ├── matcher.py
│       │   ├── comparator.py
│       │   ├── reconciler.py
│       │   ├── transformations.py
│       │   └── relationships.py
│       │
│       ├── quality/
│       │   ├── nulls.py
│       │   ├── duplicates.py
│       │   ├── encoding.py
│       │   ├── formats.py
│       │   └── rules.py
│       │
│       ├── reporting/
│       │   ├── excel.py
│       │   ├── csv.py
│       │   ├── json.py
│       │   └── html.py
│       │
│       └── models/
│           ├── config.py
│           ├── results.py
│           └── schemas.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── performance/
│   └── fixtures/
│
├── docs/
│   ├── architecture.md
│   ├── configuration.md
│   ├── connectors.md
│   └── performance.md
│
└── examples/
    ├── simple/
    └── salesforce/
```

---

# Configuration-Driven Design

The biggest goal is to avoid writing new Python code for every object.

Instead of:

```text
contact.py
patient.py
appointment.py
enrollment.py
account.py
...
```

the engine should be generic.

Configuration should describe the object.

Example:

```yaml
name: Contact

source:
  type: xlsx
  path: data/contact_old.xlsx

target:
  type: xlsx
  path: data/contact_new.xlsx

key:
  type: composite
  columns:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone

fields:
  - source: FirstName
    target: FirstName

  - source: LastName
    target: LastName

  - source: DateOfBirth
    target: DateOfBirth

  - source: Phone
    target: Phone

  - source: Email
    target: Email

  - source: Status
    target: Status

transformations:
  Status:
    A: Active
    I: Inactive
    P: Pending

quality:
  required:
    - FirstName
    - LastName

  unique:
    - Email

  trim_whitespace: true
  detect_encoding_anomalies: true
```

Then:

```bash
migration-qa validate --config configs/contact.yaml
```

The same engine can validate:

```text
Contact
Patient
Account
Appointment
Enrollment
Provider
Program
...
```

without changing the core code.

---

# Performance

## Why the first implementation can be slow

A Pandas implementation can become slow for large datasets because of:

* XLSX parsing
* XLSX writing
* Python loops
* `iterrows()`
* repeated DataFrame copies
* repeated merges
* inefficient string operations
* converting between Python objects and DataFrames
* comparing data cell-by-cell
* loading unnecessarily large datasets into memory

For example, this should generally be avoided:

```python
for _, row in df.iterrows():
    ...
```

The framework should use vectorized operations or columnar processing instead.

---

# Should this be rewritten in Rust?

## Not initially.

Rust is extremely fast and would be a good option for a high-performance core, but rewriting the entire application in Rust at the beginning would create unnecessary complexity.

The better approach is:

```text
Python prototype
       ↓
Profile
       ↓
Find bottleneck
       ↓
Optimize algorithm
       ↓
Use Polars
       ↓
Profile again
       ↓
Only rewrite specific bottleneck in Rust if necessary
```

---

# Use Polars before Rust

Polars is a high-performance DataFrame library implemented in Rust with Python bindings.

This gives the project an interesting architecture:

```text
Python
  │
  │ configuration / orchestration
  ▼
Polars
  │
  │ Rust-powered dataframe engine
  ▼
Fast columnar processing
```

Instead of immediately doing:

```text
Python → Rust rewrite
```

we can first do:

```text
Pandas → Polars
```

This may provide a significant performance improvement while keeping the project approachable for Python developers.

---

# Performance Strategy

The expected progression is:

### Phase 1

```text
Pandas
XLSX
Single-process
```

### Phase 2

```text
Pandas
+ vectorized operations
+ efficient joins
+ better memory usage
```

### Phase 3

```text
Polars
Parquet
Lazy execution
Columnar processing
```

### Phase 4

```text
Parallel processing
Partitioning
Chunked processing
Streaming
```

### Phase 5

Only if profiling demonstrates a real bottleneck:

```text
Rust
↓
Custom high-performance components
```

The project should be **benchmark-driven**, not language-driven.

---

# XLSX Is Also a Performance Problem

One important optimization is to avoid using XLSX as the internal data format.

XLSX is convenient for humans but not ideal for large-scale processing.

Prefer:

```text
Human input/output:
XLSX / CSV

Internal processing:
Parquet / Arrow

High-performance computation:
Polars
```

For example:

```text
Salesforce
   ↓
CSV/API
   ↓
Parquet
   ↓
Polars
   ↓
Validation
   ↓
Results
   ↓
XLSX / HTML
```

This separates:

> machine processing

from:

> human reporting.

---

# Incremental Validation

The framework should eventually support validating only changed records.

Instead of:

```text
90,000 records
↓
compare all 90,000
```

we could have:

```text
Last successful run
        ↓
Identify changed records
        ↓
Validate only changed records
```

This becomes particularly useful for repeated migration runs.

---

# Parallel Processing

For very large datasets, validation can eventually be partitioned.

Example:

```text
90 million records
        │
        ├── Partition 1
        ├── Partition 2
        ├── Partition 3
        ├── Partition 4
        └── ...
                │
                ▼
         Parallel validation
                │
                ▼
         Combined results
```

This should only be introduced after profiling demonstrates the need.

---

# Output

The framework should produce machine-readable results first.

Example:

```json
{
  "object": "Contact",
  "source_count": 90452,
  "target_count": 90452,
  "matched": 90380,
  "missing": 0,
  "extra": 0,
  "mismatched": 72,
  "duplicates": 0,
  "quality_issues": 12,
  "status": "FAIL"
}
```

Human-readable reports can then be generated from this result.

---

# Report Structure

A generated Excel report could contain:

```text
Summary
Missing Records
Extra Records
Duplicate Records
Field Mismatches
Transformation Mismatches
Data Quality Issues
Relationship Issues
```

Example:

```text
Migration QA Report
=========================================

Object: Contact

Source records:       90,452
Target records:       90,452

Matched:              90,380
Missing:                    0
Extra:                      0
Duplicates:                 0

Field mismatches:          72

Data quality issues:       12

Overall result:          FAIL
=========================================
```

---

# CLI

The first interface should be a CLI.

Example:

```bash
migration-qa validate --config contact.yaml
```

Other planned commands:

```bash
migration-qa validate --config contact.yaml

migration-qa profile --input contact.xlsx

migration-qa compare \
  --source old.xlsx \
  --target new.xlsx \
  --key patient_id

migration-qa report \
  --input results.json \
  --format excel

migration-qa benchmark \
  --config benchmark.yaml
```

---

# Future API

Once the core engine is stable, expose it through an API.

Possible architecture:

```text
                    Browser
                       │
                       ▼
                Frontend Application
                       │
                       ▼
                    REST API
                       │
              ┌────────┴────────┐
              │                 │
              ▼                 ▼
         Job Manager       Results API
              │                 │
              ▼                 │
       Migration QA Engine      │
              │                 │
              └────────┬────────┘
                       ▼
                 Results Store
```

The API should not contain the reconciliation logic.

Instead:

```text
Frontend
   ↓
API
   ↓
Job
   ↓
Core Engine
   ↓
Result
```

This keeps the core reusable.

---

# Future Web Application

The eventual web application could allow a user to:

1. Create a migration project
2. Define source and target
3. Upload configuration
4. Select matching keys
5. Define field mappings
6. Define transformations
7. Start validation
8. Monitor progress
9. View summary
10. Drill into mismatches
11. Download reports

Possible UI:

```text
┌──────────────────────────────────────────────┐
│ Migration QA                                │
├──────────────────────────────────────────────┤
│ Project: Healthcare Migration                │
│                                              │
│ Object: Contact                              │
│                                              │
│ Source              Target                   │
│ Old Salesforce      New Salesforce           │
│                                              │
│ Records             Records                  │
│ 90,452              90,452                   │
│                                              │
│ ┌────────┐ ┌────────┐ ┌─────────┐            │
│ │ 90,380 │ │    72  │ │    0    │            │
│ │Matched │ │Mismatch│ │Missing  │            │
│ └────────┘ └────────┘ └─────────┘            │
│                                              │
│ Data Quality: 12 issues                      │
│ Relationships: PASS                           │
│                                              │
│ Overall: ❌ FAIL                              │
│                                              │
│ [View Mismatches] [Download Report]           │
└──────────────────────────────────────────────┘
```

---

# Future Architecture

The long-term architecture could become:

```text
                         ┌───────────────────┐
                         │    Web Frontend   │
                         │                   │
                         │ React / Next.js   │
                         └─────────┬─────────┘
                                   │
                                   ▼
                         ┌───────────────────┐
                         │      API          │
                         │                   │
                         │ FastAPI           │
                         └─────────┬─────────┘
                                   │
                                   ▼
                         ┌───────────────────┐
                         │    Job Queue      │
                         │                   │
                         │ Redis / Celery    │
                         └─────────┬─────────┘
                                   │
                                   ▼
                   ┌───────────────────────────────┐
                   │       Migration QA Engine     │
                   │                               │
                   │ Python orchestration          │
                   │ Polars processing             │
                   │ Validation engine              │
                   └───────────────┬───────────────┘
                                   │
             ┌─────────────────────┼────────────────────┐
             │                     │                    │
             ▼                     ▼                    ▼
       Salesforce                SQL                 Files
          API                  Database           CSV/XLSX/Parquet
             │                     │                    │
             └─────────────────────┼────────────────────┘
                                   ▼
                          ┌─────────────────┐
                          │ Results Store   │
                          │ PostgreSQL      │
                          └─────────────────┘
                                   │
                                   ▼
                              Dashboard
```

---

# Technology Strategy

## Initial version

```text
Python
Pandas
Polars
PyYAML
Pydantic
pytest
openpyxl
```

## API

```text
FastAPI
Pydantic
PostgreSQL
```

## Background jobs

Potential options:

```text
Celery
RQ
Dramatiq
```

The project should not commit to a queue until asynchronous jobs are actually required.

## Frontend

Potential stack:

```text
React
TypeScript
Next.js
```

## Data

```text
Apache Arrow
Parquet
Polars
PostgreSQL
```

## Future high-performance components

```text
Rust
PyO3
Arrow
Polars
```

Rust should be introduced only after profiling identifies a component that genuinely benefits from it.

---

# Security Considerations

This project may eventually process sensitive enterprise data.

The framework should therefore be designed with security in mind.

Potentially sensitive information must not accidentally appear in logs.

Avoid logging:

```text
Patient names
Email addresses
Phone numbers
Dates of birth
Healthcare information
Access tokens
Salesforce credentials
API secrets
```

Reports should support configurable masking.

Example:

```text
Original:
john.smith@example.com

Report:
j***@example.com
```

For healthcare data, production environments should also consider applicable privacy and regulatory requirements.

---

# Testing the Framework

Migration QA itself needs testing.

The project should contain synthetic fixtures such as:

```text
fixtures/
├── source.csv
├── target.csv
├── missing.csv
├── duplicate.csv
├── transformed.csv
├── unicode.csv
└── invalid.csv
```

Unit tests should cover:

* key generation
* duplicate detection
* null handling
* whitespace normalization
* Unicode handling
* date comparison
* numeric comparison
* transformations
* missing records
* extra records
* field mismatches
* relationship validation

Integration tests should cover the complete pipeline.

Performance tests should measure:

```text
10K records
100K records
1M records
10M records
```

Metrics:

```text
Runtime
Memory
CPU
Throughput
Output size
```

---

# Example Workflow

A typical migration could look like:

```text
                    Migration Run
                         │
                         ▼
                Source Extraction
                         │
                         ▼
                Target Extraction
                         │
                         ▼
                  Normalize Data
                         │
                         ▼
                   Build Keys
                         │
                         ▼
                Duplicate Check
                         │
                         ▼
                Record Matching
                         │
             ┌───────────┴───────────┐
             ▼                       ▼
       Field Comparison       Transformation
             │                       │
             └───────────┬───────────┘
                         ▼
                  Data Quality
                         │
                         ▼
                  Relationships
                         │
                         ▼
                  Result Engine
                         │
             ┌───────────┼───────────┐
             ▼           ▼           ▼
           JSON        Excel        HTML
             │           │           │
             └───────────┼───────────┘
                         ▼
                   QA / UAT Review
```

---

# Development Roadmap

## Phase 1 — Extract the existing script

Goal:

> Turn the existing one-off script into a clean Python package.

Tasks:

* [ ] Separate loading from comparison
* [ ] Separate key generation
* [ ] Separate duplicate detection
* [ ] Separate field comparison
* [ ] Create result models
* [ ] Add unit tests
* [ ] Add configuration file
* [ ] Add CLI

---

## Phase 2 — Configuration-driven validation

* [ ] YAML configuration
* [ ] Field mappings
* [ ] Composite keys
* [ ] Transformations
* [ ] Exclusions
* [ ] Normalization rules
* [ ] Data-quality rules

Goal:

> Add a new object without modifying the engine.

---

## Phase 3 — Reporting

* [ ] JSON output
* [ ] CSV output
* [ ] Excel report
* [ ] HTML report
* [ ] Summary statistics
* [ ] Detailed mismatch report

---

## Phase 4 — Performance

* [ ] Benchmark current Pandas implementation
* [ ] Remove Python loops
* [ ] Optimize joins
* [ ] Reduce DataFrame copies
* [ ] Profile memory
* [ ] Evaluate Polars
* [ ] Add Parquet support
* [ ] Add large-file tests
* [ ] Add streaming/chunking where useful

---

## Phase 5 — Connectors

* [ ] CSV
* [ ] XLSX
* [ ] Parquet
* [ ] PostgreSQL
* [ ] Generic SQL
* [ ] REST API
* [ ] Salesforce API

---

## Phase 6 — Relationship Validation

* [ ] Foreign-key checks
* [ ] Lookup validation
* [ ] Orphan detection
* [ ] Parent/child validation
* [ ] Relationship configuration

---

## Phase 7 — API

* [ ] FastAPI
* [ ] Project management
* [ ] Validation jobs
* [ ] Job status
* [ ] Results API
* [ ] Report downloads

---

## Phase 8 — Web UI

* [ ] Project dashboard
* [ ] Migration configuration
* [ ] Run validation
* [ ] Progress tracking
* [ ] Result dashboard
* [ ] Mismatch explorer
* [ ] Report downloads

---

## Phase 9 — Advanced Performance

Only after profiling:

* [ ] Parallel execution
* [ ] Distributed processing
* [ ] Rust components where justified
* [ ] Large-scale streaming
* [ ] Incremental reconciliation

---

## Phase 10 — AI-assisted Analysis

Potential future capabilities:

* Automatic mismatch clustering
* Root-cause suggestions
* Transformation anomaly detection
* Natural-language migration reports
* Automatic test-rule suggestions
* Explain why source/target values differ
* Generate reconciliation queries
* Detect recurring migration defects

AI should be an **analysis layer**, not a replacement for deterministic validation.

The core comparison should remain deterministic and reproducible.

---

# Design Principles

## 1. Deterministic First

Given the same:

```text
source
target
configuration
version
```

the framework should produce the same result.

---

## 2. Configuration Over Custom Code

Adding a new object should ideally require:

````text
New configuration
```

not:

~~~text
New Python implementation
```

---

## 3. Machine-Readable Results First

The engine should produce structured results.

Reports are views of those results.

---

## 4. Human-Friendly Reporting

The output should be useful to both:

~~~text
Developers
QA
Data Engineers
Business Analysts
Project Managers
```

---

## 5. Performance Through Measurement

Do not optimize based on assumptions.

Measure:

~~~text
CPU
Memory
I/O
Parsing
Comparison
Report generation
```

Then optimize the actual bottleneck.

---

## 6. No Sensitive Data in Source Control

Never commit:

~~~text
Production Salesforce exports
Patient information
API credentials
Access tokens
Passwords
Real healthcare data
```

Use synthetic datasets for examples and tests.

---

# Example Goal

The ultimate user experience should eventually look like:

~~~bash
migration-qa validate \
    --source salesforce://legacy \
    --target salesforce://new \
    --config patient.yaml
````

And produce:

```text
Migration QA
──────────────────────────────────────

Object: Patient

Source records:          75,120
Target records:          75,120

Matched:                 75,115
Missing:                      2
Extra:                        3
Duplicates:                   0

Field mismatches:           18
Transformation issues:      4
Data quality issues:        12
Relationship issues:         2

──────────────────────────────────────
Result: ❌ FAIL
──────────────────────────────────────

Reports:
  results.json
  reconciliation.xlsx
  report.html
```

---

# Project Vision

Migration QA aims to become a general-purpose **data migration validation platform**.

The long-term vision:

```text
              ANY SOURCE
                  │
        ┌─────────┼─────────┐
        │         │         │
    Salesforce   SQL      Files
        │         │         │
        └─────────┼─────────┘
                  ▼
          MIGRATION QA ENGINE
                  │
        ┌─────────┼─────────┐
        ▼         ▼         ▼
   Reconcile    Quality   Relations
        │         │         │
        └─────────┼─────────┘
                  ▼
              RESULTS
                  │
        ┌─────────┼─────────┐
        ▼         ▼         ▼
       API       CLI        UI
```

The project starts as a Python-based reconciliation tool and can evolve into a high-performance, API-driven data migration validation platform.

---

# Status

🚧 **Early Development**

The project is currently being designed and implemented.

The initial focus is:

1. CSV/XLSX input
2. Composite-key matching
3. Duplicate detection
4. Field-level comparison
5. Transformation validation
6. Data-quality checks
7. Structured JSON results
8. Excel reporting
9. Performance benchmarking
10. Polars evaluation

---

# Contributing

Contributions are welcome.

Areas where contributions could be useful:

* New connectors
* Data-quality rules
* Performance improvements
* Additional report formats
* Database support
* Salesforce integration
* API development
* Frontend development
* Documentation
* Test fixtures

---

# Disclaimer

This project is intended as a general-purpose data validation and migration QA framework.

It should not be considered a substitute for appropriate security, privacy, compliance, or regulatory controls when handling sensitive or regulated data.

```
```

