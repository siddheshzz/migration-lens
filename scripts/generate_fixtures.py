"""
generate_fixtures.py — synthetic dataset generator for benchmarking.

Usage:
    python scripts/generate_fixtures.py --size 10k --output tests/fixtures/bench/
    python scripts/generate_fixtures.py --size 100k --output tests/fixtures/bench/
    python scripts/generate_fixtures.py --size 1m   --output tests/fixtures/bench/

Generates source.csv + target.parquet pairs with realistic contact-style data.
The target dataset has ~1% mismatches and ~0.5% missing records for realistic benchmarks.
"""

from __future__ import annotations

import argparse
import random
import string
from pathlib import Path


def _parse_size(size_str: str) -> int:
    s = size_str.lower().strip()
    if s.endswith("m"):
        return int(float(s[:-1]) * 1_000_000)
    if s.endswith("k"):
        return int(float(s[:-1]) * 1_000)
    return int(s)


_FIRST_NAMES = [
    "Alice", "Bob", "Carol", "David", "Eve", "Frank", "Grace", "Henry",
    "Iris", "Jack", "Karen", "Liam", "Mia", "Noah", "Olivia", "Paul",
    "Quinn", "Rachel", "Sam", "Tina", "Uma", "Victor", "Wendy", "Xavier",
    "Yara", "Zane",
]
_LAST_NAMES = [
    "Smith", "Jones", "Williams", "Brown", "Taylor", "Davies", "Evans",
    "Wilson", "Thomas", "Roberts", "Johnson", "Lewis", "Walker", "Hall",
    "Allen", "Young", "King", "Wright", "Scott", "Green",
]
_STATUSES = ["Active", "Inactive", "Pending"]


def _rand_dob(rng: random.Random) -> str:
    y = rng.randint(1950, 2000)
    m = rng.randint(1, 12)
    d = rng.randint(1, 28)
    return f"{y:04d}-{m:02d}-{d:02d}"


def _rand_phone(rng: random.Random) -> str:
    return "555-" + "".join(rng.choices(string.digits, k=4))


def _rand_email(first: str, last: str, rng: random.Random) -> str:
    domains = ["example.com", "test.org", "demo.net", "sample.io"]
    return f"{first.lower()}.{last.lower()}{rng.randint(1, 999)}@{rng.choice(domains)}"


def generate(n: int, output_dir: Path, seed: int = 42) -> None:
    """Generate ``source.csv`` and ``target.parquet`` in *output_dir*.

    Parameters
    ----------
    n:
        Number of records to generate.
    output_dir:
        Directory where files are written (created if it does not exist).
    seed:
        Random seed for reproducibility.
    """
    try:
        import polars as pl
    except ImportError:
        raise ImportError("polars is required — install with: pip install polars")

    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    # Build source records
    source_rows = []
    for i in range(n):
        first = rng.choice(_FIRST_NAMES)
        last = rng.choice(_LAST_NAMES)
        dob = _rand_dob(rng)
        phone = _rand_phone(rng)
        email = _rand_email(first, last, rng)
        status = rng.choice(_STATUSES)
        source_rows.append({
            "FirstName": first,
            "LastName": last,
            "DateOfBirth": dob,
            "Phone": phone,
            "Email": email,
            "Status": status,
        })

    source_df = pl.DataFrame(source_rows)

    # Target: copy source, introduce ~1% value mismatches and ~0.5% missing
    target_rows = [dict(row) for row in source_df.to_dicts()]
    n_missing = max(1, n // 200)   # 0.5%
    n_mismatch = max(1, n // 100)  # 1.0%

    # Shuffle a copy of indices for missing/mismatch selection
    indices = list(range(n))
    rng.shuffle(indices)

    missing_indices = set(indices[:n_missing])
    mismatch_indices = set(indices[n_missing: n_missing + n_mismatch])

    target_rows_filtered = []
    for i, row in enumerate(target_rows):
        if i in missing_indices:
            continue  # drop record from target
        if i in mismatch_indices:
            row = dict(row)  # copy
            row["Email"] = _rand_email(row["FirstName"], row["LastName"], rng)
        target_rows_filtered.append(row)

    # Shuffle target to ensure row-order independence
    rng.shuffle(target_rows_filtered)
    target_df = pl.DataFrame(target_rows_filtered)

    source_path = output_dir / "source.csv"
    target_csv_path = output_dir / "target.csv"
    target_parquet_path = output_dir / "target.parquet"
    source_parquet_path = output_dir / "source.parquet"

    source_df.write_csv(source_path)
    target_df.write_csv(target_csv_path)
    source_df.write_parquet(source_parquet_path)
    target_df.write_parquet(target_parquet_path)

    print(f"Generated {n:,} source records → {source_path}")
    print(f"Generated {len(target_rows_filtered):,} target records → {target_csv_path}")
    print(f"Parquet: {source_parquet_path}, {target_parquet_path}")
    print(f"Missing: {n_missing}, Mismatches (email): {n_mismatch}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic benchmark fixtures.")
    parser.add_argument("--size", default="10k", help="Dataset size: 10k, 100k, 1m")
    parser.add_argument("--output", default="tests/fixtures/bench", help="Output directory")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    n = _parse_size(args.size)
    generate(n, Path(args.output), seed=args.seed)


if __name__ == "__main__":
    main()
