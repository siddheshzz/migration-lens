# Connectors

> **Status:** All connectors implemented as of Phase 5.
> SqlConnector, RestApiConnector, and SalesforceConnector are fully implemented.
> SqlConnector uses `polars.read_database` (no pandas). RestApiConnector uses `httpx`.
> SalesforceConnector uses `simple-salesforce` (optional dependency).

# Connectors

Every data source is normalized to a `polars.DataFrame` before reaching the engine.
The engine never knows or cares what format the data came from.

---

## Connector Protocol

All connectors implement:

```python
class BaseConnector(Protocol):
    def load(self, config: SourceConfig) -> polars.DataFrame:
        """Load data and return a normalized Polars DataFrame."""
        ...

    def schema(self, config: SourceConfig) -> dict[str, polars.DataType]:
        """Return the column schema without loading all data."""
        ...
```

---

## Built-in Connectors

### CSV Connector

```yaml
source:
  type: csv
  path: data/contacts.csv
  encoding: utf-8          # optional, default utf-8
  delimiter: ","           # optional, default comma
  skip_rows: 0             # optional, skip header rows
```

Uses `polars.scan_csv()` (lazy) for files > 10MB, `polars.read_csv()` for smaller files.

### XLSX Connector

```yaml
source:
  type: xlsx
  path: data/contacts.xlsx
  sheet: Sheet1            # optional, defaults to first sheet
```

Uses `polars.read_excel()` with `engine="calamine"` (fast, no Java dependency).

> Note: XLSX is an **input** format only. The engine converts to Arrow-backed DataFrame immediately.
> Reports use XLSX as an **output** format via openpyxl — never as the processing format.

### Parquet Connector

```yaml
source:
  type: parquet
  path: data/contacts.parquet
```

Uses `polars.scan_parquet()` (lazy by default). Recommended for datasets > 100K rows.

Parquet is the highest-performance connector — prefer it for large migrations.

### SQL Connector

```yaml
source:
  type: sql
  connection: "${DATABASE_URL}"
  query: "SELECT * FROM contacts WHERE is_deleted = false"
```

Supported databases: any SQLAlchemy-compatible engine (PostgreSQL, MySQL, SQLite, MSSQL, Oracle).

```yaml
# Named connection from environment
source:
  type: sql
  connection: "${POSTGRES_URL}"
  query: |
    SELECT
      c.id,
      c.first_name,
      c.last_name,
      c.email,
      a.name AS account_name
    FROM contacts c
    JOIN accounts a ON c.account_id = a.id
    WHERE c.status != 'deleted'
```

### REST API Connector

```yaml
source:
  type: api
  url: https://api.example.com/v2/contacts
  headers:
    Authorization: "Bearer ${API_TOKEN}"
  pagination:
    type: offset             # offset | cursor | page
    page_size: 500
    offset_param: offset
    limit_param: limit
  response_path: data.records   # JSONPath to the array of records
```

Fetches all pages, concatenates into a single DataFrame.

### Salesforce Connector

```yaml
source:
  type: salesforce
  query: |
    SELECT Id, FirstName, LastName, Email, Phone, AccountId, Status__c
    FROM Contact
    WHERE IsDeleted = false
```

Credentials via environment variables:

```bash
SALESFORCE_USERNAME=
SALESFORCE_PASSWORD=
SALESFORCE_SECURITY_TOKEN=
SALESFORCE_INSTANCE_URL=
```

Uses `simple-salesforce` (optional dependency — install with `pip install migration-lens[salesforce]`).

Bulk API is used automatically for queries returning > 2000 records.

---

## Schema Normalization

All connectors apply the same normalization before returning a DataFrame:

1. **Column name normalization**: strip leading/trailing whitespace from column names
2. **Type inference**: dates detected and parsed, numbers kept as numeric types
3. **Encoding**: all text normalized to UTF-8
4. **Empty strings**: configurable whether to treat as null (`empty_as_null: true`)

---

## Performance by Connector

| Connector | 100K rows | 1M rows | Notes |
|---|---|---|---|
| Parquet | ~0.1s | ~0.8s | Preferred for large datasets |
| CSV | ~0.3s | ~3s | Use lazy scan for > 100K |
| SQL (PostgreSQL) | ~0.5s | ~5s | Depends on DB, use indexed queries |
| XLSX | ~2s | ~20s | Slow by design — convert to Parquet/CSV |
| REST API | varies | not recommended | Rate limits; use only for < 50K rows |
| Salesforce | ~5s | ~30s | Bulk API for > 2K records |

> Benchmarks measured on Apple M2, 16GB RAM. Your results will vary.

---

## Adding a New Connector

1. Create `src/migration_lens/connectors/your_connector.py`
2. Implement `BaseConnector` Protocol
3. Return a `polars.DataFrame`
4. Register in `ConnectorFactory`:

```python
# src/migration_lens/connectors/__init__.py
CONNECTOR_MAP = {
    "csv": CsvConnector,
    "xlsx": XlsxConnector,
    "parquet": ParquetConnector,
    "sql": SqlConnector,
    "api": RestApiConnector,
    "salesforce": SalesforceConnector,
    "your_type": YourConnector,  # ← add here
}
```

5. Add YAML config documentation
6. Write unit tests using a mock or fixture file

The engine does not need to change.

---

## Large File Recommendations

For files > 1M rows:

1. Convert XLSX to Parquet or CSV first:
   ```bash
   migration-lens profile --input data/large.xlsx --export-parquet data/large.parquet
   ```

2. Use lazy Polars scans:
   ```yaml
   source:
     type: parquet
     path: data/large.parquet
   ```

3. Use chunked processing for extremely large files (> 10M rows) — configure in YAML:
   ```yaml
   performance:
     chunk_size: 500000
   ```
