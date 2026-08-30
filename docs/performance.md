# Performance Guide

## Recorded Baseline Benchmarks

Run with `BenchmarkRunner` on synthetic contact data (CSV, ~1% mismatches, ~0.5% missing).
Platform: macOS arm64, Python 3.13, Polars 1.x.

| Recorded At | Dataset | Total (ms) | Peak Mem (KB) | Notes |
|---|---|---|---|---|
| 2025 baseline | 10k records | 76 | 135 | CSV source+target, composite key x4 fields |
| 2025 baseline | 100k records | 98 | 1,352 | CSV source+target, composite key x4 fields |

### 10k Per-Stage Breakdown

| Stage | Time (ms) | Peak Mem (KB) | Rows |
|---|---|---|---|
| load_source | 14.4 | 3 | 10,000 |
| load_target | 6.3 | 3 | 9,950 |
| normalize | 11.2 | 11 | — |
| key_gen | 6.4 | 16 | 10,000 |
| dup_detect | 14.4 | 6 | 0 |
| reconcile | 8.4 | 7 | 9,950 |
| compare | 8.8 | 135 | 100 (mismatches) |
| quality | 2.0 | 41 | 0 |
| **TOTAL** | **76** | **135** | |

### 100k Per-Stage Breakdown

| Stage | Time (ms) | Peak Mem (KB) | Rows |
|---|---|---|---|
| load_source | 9.7 | 4 | 100,000 |
| load_target | 8.4 | 3 | 99,500 |
| normalize | 3.8 | 4 | — |
| key_gen | 11.1 | 4 | 100,000 |
| dup_detect | 12.2 | 3 | 0 |
| reconcile | 18.9 | 4 | 99,500 |
| compare | 29.2 | 1,352 | 1,000 (mismatches) |
| quality | 0.0 | 0 | 0 |
| **TOTAL** | **98** | **1,352** | |

**Observations:**
- 100k records complete in under 100ms — well under the 10s target.
- Compare stage dominates at high mismatch counts (1,000 mismatches → 29ms).
- Quality stage has near-zero cost when no rules are configured.
- No optimization required at current scale.

---

Migration Lens is designed to handle large-scale migrations efficiently.

**The rule**: measure first, optimize second. No optimization is added without benchmark evidence.

---

## Performance Stack

```
Python (orchestration + config)
        │
        ▼
Polars (Rust-backed columnar DataFrame engine)
        │
        ▼
Apache Arrow (columnar memory format)
        │
        ▼
Parquet (columnar on-disk format)
```

Polars provides near-Rust performance from Python. It uses:
- Lazy query optimization (avoid loading unnecessary data)
- SIMD vectorized operations
- Multi-threaded execution
- Zero-copy Arrow memory

---

## What We Never Do

```python
# NEVER — Python loop over rows
for _, row in df.iterrows():
    process(row)

# NEVER — unnecessary DataFrame copies
df = df.copy()
df['col'] = df['col'].apply(lambda x: transform(x))

# NEVER — repeated merges on the same data
for field in fields:
    result = source.merge(target, on=field)
```

---

## What We Always Do

```python
# ALWAYS — vectorized Polars expressions
df = df.with_columns(
    pl.col("Status").map_dict(transform_map).alias("Status_expected")
)

# ALWAYS — single outer join for all matching
matched = source.join(target, on="__key__", how="outer")

# ALWAYS — lazy scan for large files
df = pl.scan_parquet("data/large.parquet").filter(
    pl.col("IsDeleted") == False
).collect()
```

---

## Performance Strategy by Phase

### Phase 1 (current): Polars Eager

```
Polars
CSV / XLSX
Single process
Vectorized operations
Efficient outer join
```

Baseline: should handle 500K records in < 10 seconds.

### Phase 2: Polars Lazy

```
polars.scan_csv() / scan_parquet()
Lazy execution
Query optimization
Streaming for very large files
```

Expected improvement: 2–5x for large datasets.

### Phase 3: Parallel Processing

```
Partition by key range
Parallel validation workers
Combined results
```

Only implemented after Phase 2 benchmarks justify it.

### Phase 4: Rust (if needed)

Only after profiling demonstrates a component that cannot be optimized through Polars.
Introduced via PyO3 bindings. Do not rewrite entire application.

---

## Benchmark Infrastructure

### Running Benchmarks

```bash
migration-lens benchmark --config benchmark.yaml
```

### Benchmark Configuration

```yaml
# benchmark.yaml
benchmark:
  sizes: [10000, 100000, 1000000]
  output: benchmark_results.json
  operations:
    - load
    - normalize
    - key_gen
    - match
    - compare
    - quality
    - report
```

### Generated Report

```
Migration Lens Benchmark
==============================================

Dataset: 100,000 records

Operation         Time (ms)    Memory (MB)
----------------------------------------------
load              310          45
normalize         85           12
key_generation    120          8
matching          240          35
comparison        180          22
quality           95           10
report (json)     40           5
report (excel)    1,200        85
----------------------------------------------
Total             2,270        222
Throughput        44,053 rec/s
```

---

## Expected Performance Targets

| Dataset Size | Target Time | Memory |
|---|---|---|
| 10K records | < 1s | < 50MB |
| 100K records | < 10s | < 200MB |
| 1M records | < 90s | < 1.5GB |
| 10M records | TBD after benchmarking | TBD |

---

## XLSX Performance Warning

XLSX is the slowest format. For large migrations:

```
100K rows XLSX: ~15s load time
100K rows Parquet: ~0.3s load time

→ 50x slower
```

**Recommended workflow for large XLSX files:**

```bash
# Convert to Parquet once
migration-lens profile --input data/large.xlsx --export-parquet data/large.parquet

# Use Parquet for all subsequent runs
# Update config: type: parquet
```

---

## Key Generation Performance

The composite key pipeline is vectorized:

```python
# All string operations run in Polars (Rust) — no Python loop
df = df.with_columns([
    pl.col("FirstName").str.strip_chars().str.to_lowercase(),
    pl.col("LastName").str.strip_chars().str.to_lowercase(),
    pl.col("DateOfBirth").cast(pl.Utf8).str.replace_all(r"\s+", ""),
    pl.col("Phone").str.strip_chars(),
]).with_columns(
    pl.concat_str(
        [pl.col("FirstName"), pl.col("LastName"),
         pl.col("DateOfBirth"), pl.col("Phone")],
        separator="|"
    ).alias("__key__")
)
```

---

## Matching Performance

Record matching is a single Polars outer join:

```python
matched = source_df.join(target_df, on="__key__", how="outer", suffix="_target")
```

Polars uses a hash join internally — O(n) not O(n²).

For 1M records on each side, this join typically completes in < 5 seconds.

---

## Memory Management

- Use `polars.scan_*` (lazy) for files > 50MB
- Never hold both source and target in memory if combined size > available RAM
- Reports are generated from result models, not raw DataFrames
- Drop intermediate DataFrames after use

---

## Profiling a Run

```bash
# Add --profile flag to any command
migration-lens validate --config contact.yaml --profile

# Output:
# Stage timings written to: results/profile_20250115_103000.json
```

Always run the profiler before claiming a bottleneck exists.
