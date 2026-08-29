"""
Engine sub-package.

The deterministic core of Migration Lens. Performs composite key matching,
duplicate detection, field comparison, transformation application, and
relationship validation — all using vectorized Polars operations.

No AI logic lives here. No row-by-row iteration. No positional assumptions.
"""
