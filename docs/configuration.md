# Configuration Guide

Migration Lens is entirely configuration-driven. A new migration object requires only a YAML
file — no Python code changes.

---

## Minimal Example

```yaml
name: Contact

source:
  type: csv
  path: data/contact_source.csv

target:
  type: csv
  path: data/contact_target.csv

key:
  type: composite
  columns:
    - FirstName
    - LastName
    - DateOfBirth
```

Run it:

```bash
migration-lens validate --config configs/contact.yaml
```

---

## Full Configuration Reference

```yaml
# ── Identity ────────────────────────────────────────────────────────────────
name: Contact              # Human-readable object name (used in reports)

# ── Data Sources ────────────────────────────────────────────────────────────
source:
  type: xlsx               # csv | xlsx | parquet | sql | api | salesforce
  path: data/old.xlsx
  sheet: Sheet1            # xlsx only — defaults to first sheet

target:
  type: xlsx
  path: data/new.xlsx
  sheet: Sheet1

# SQL connector example:
# source:
#   type: sql
#   connection: postgresql://user:pass@host:5432/db
#   query: "SELECT * FROM contacts"

# REST API connector example:
# source:
#   type: api
#   url: https://api.example.com/contacts
#   pagination:
#     type: offset
#     page_size: 1000

# ── Composite Key ────────────────────────────────────────────────────────────
key:
  type: composite          # composite | natural
  columns:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone
  normalize:
    case: lower            # lower | upper | none (default: lower)
    trim_whitespace: true
    date_format: "%Y-%m-%d"  # normalize all dates to this format before keying

# Natural key example (single existing ID column):
# key:
#   type: natural
#   column: PatientID

# ── Field Mappings ───────────────────────────────────────────────────────────
fields:
  - source: FirstName
    target: FirstName

  - source: LastName
    target: LastName

  - source: DOB              # different column name in source
    target: DateOfBirth

  - source: Phone
    target: MobilePhone

  - source: Email
    target: EmailAddress

  - source: Status
    target: Status

  - source: Notes
    target: Notes
    compare: false           # include in output but skip comparison

# ── Transformations ──────────────────────────────────────────────────────────
# Define expected value mappings.
# source value A should become Active in target — this is a PASS.
transformations:
  Status:
    A: Active
    I: Inactive
    P: Pending
    "": Unknown

  RecordType:
    HH: Household
    IND: Individual

# ── Data Quality Rules ────────────────────────────────────────────────────────
quality:
  # Fields that must not be null or empty
  required:
    - FirstName
    - LastName
    - Email

  # Fields that must be unique within this dataset
  unique:
    - Email
    - Phone

  # Strip leading/trailing whitespace before comparison (not a quality issue)
  trim_whitespace: true

  # Detect Unicode anomalies, BOM markers, mojibake, non-printable characters
  detect_encoding_anomalies: true

  # Format validation rules
  formats:
    Email:
      type: email

    Phone:
      type: phone
      pattern: "^[0-9]{10}$"  # optional regex override

    DateOfBirth:
      type: date
      format: "%Y-%m-%d"

    Status:
      type: enum
      values: [Active, Inactive, Pending, Unknown]

  # Allowed null percentage (0.0 = no nulls, 0.05 = up to 5% nulls allowed)
  max_null_rate:
    Notes: 0.3    # 30% nulls acceptable for Notes

# ── Relationship Validation ───────────────────────────────────────────────────
relationships:
  - name: Contact → Account
    foreign_key: AccountId
    references:
      dataset: account           # must also be configured/loaded
      column: Id
    on_missing: error            # error | warn | skip

  - name: Patient → Contact
    foreign_key: ContactId
    references:
      dataset: contact
      column: Id
    on_missing: warn

# ── Exclusions ───────────────────────────────────────────────────────────────
# Records matching these filters are excluded from reconciliation
exclusions:
  source:
    - column: Status
      values: [Deleted, Archived]

  target:
    - column: IsTest
      value: true

# ── Output ───────────────────────────────────────────────────────────────────
output:
  directory: results/
  formats:
    - json
    - excel
    - html

# ── AI (optional) ────────────────────────────────────────────────────────────
ai:
  enabled: false             # true | false
  mode: assisted             # off | assisted | automatic
  provider: watsonx          # watsonx | local | mock

  triggers:                  # automatic mode only
    mismatch_threshold: 100

  limits:
    max_requests_per_run: 50
    max_samples_per_group: 10
    max_output_tokens: 2000

  privacy:
    masking: true
    excluded_fields:
      - SSN
      - Password
      - CreditCard
```

---

## Connector Types

| Type | Description | Required Config |
|---|---|---|
| `csv` | Comma-separated values | `path` |
| `xlsx` | Excel workbook | `path`, optional `sheet` |
| `parquet` | Apache Parquet (fastest for large files) | `path` |
| `sql` | Any SQLAlchemy-compatible database | `connection`, `query` |
| `api` | Paginated REST API (JSON) | `url`, `pagination` |
| `salesforce` | Salesforce SOQL query | `instance_url`, `query`, credentials via env |

---

## Key Types

### Composite Key (Recommended)

Built from multiple columns. Row-order independent.

```yaml
key:
  type: composite
  columns: [FirstName, LastName, DateOfBirth, Phone]
```

Normalization applied before joining:
1. Strip whitespace
2. Lowercase (configurable)
3. Dates converted to consistent format
4. Joined with `|` separator

Result: `john|smith|1985-04-10|9876543210`

### Natural Key

Use when a reliable unique ID already exists.

```yaml
key:
  type: natural
  column: PatientID
```

---

## Transformation Rules

Transformations describe **intentional** value changes during migration.

The comparator checks:
```
transform(source_value) == target_value
```

Not just `source_value == target_value`.

```yaml
transformations:
  Status:
    A: Active       # Source "A" → expect "Active" in target
    I: Inactive
    P: Pending
```

If no transformation is defined for a field, direct equality is used.

---

## Quality Rules Priority

Quality checks run **independently** of reconciliation. They report issues on the **target** dataset.

| Rule | What it checks |
|---|---|
| `required` | Field is not null, not empty string |
| `unique` | Field value appears only once in dataset |
| `formats.email` | Valid email format |
| `formats.phone` | Valid phone (regex or built-in) |
| `formats.date` | Parseable date in specified format |
| `formats.enum` | Value is in allowed list |
| `detect_encoding_anomalies` | BOM, mojibake, non-printable chars |
| `trim_whitespace` | Applied as normalization, not reported as issue |

---

## Environment Variables

Never put credentials in YAML config files. Use environment variables.

```bash
# Salesforce
SALESFORCE_USERNAME=
SALESFORCE_PASSWORD=
SALESFORCE_SECURITY_TOKEN=
SALESFORCE_INSTANCE_URL=

# IBM watsonx.ai
WATSONX_API_KEY=
WATSONX_PROJECT_ID=
WATSONX_URL=
WATSONX_MODEL_ID=

# SQL
DATABASE_URL=postgresql://user:pass@host:5432/db
```

Reference them in YAML with `${ENV_VAR}` syntax (resolved at load time):

```yaml
source:
  type: sql
  connection: "${DATABASE_URL}"
```

---

## Examples

See `configs/examples/` for:

| File | Demonstrates |
|---|---|
| `contact.yaml` | Composite key, transformations, basic quality |
| `account.yaml` | Natural key, relationship validation |
| `patient.yaml` | Full config including AI, privacy masking, relationships |
