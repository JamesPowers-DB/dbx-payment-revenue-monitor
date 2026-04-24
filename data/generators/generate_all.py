"""Run every seed data generator in dependency order.

    python -m data.generators.generate_all

Order:
    1. merchants   (foundation; writes internal _merchant_behavior.parquet)
    2. macro       (independent monthly indicators)
    3. gateway     (depends on merchant behavior)
    4. settlements (depends on gateway)
    5. batches     (depends on gateway + merchant behavior)
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable

# Make the repo root importable so the absolute imports below resolve.
# Handles both regular Python execution (where __file__ is defined) and
# Databricks serverless notebook execution (where it isn't — fall back to
# the dbutils notebook-context API).
_REPO_ROOT = None
try:
    _REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
except NameError:
    try:
        _nb = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()  # noqa: F821
        _REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(_nb), "..", ".."))
    except Exception:
        pass
if _REPO_ROOT and _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from data.generators import (
    generate_batches,
    generate_gateway,
    generate_macro,
    generate_merchants,
    generate_settlements,
)


STEPS: tuple[tuple[str, Callable[[], None]], ...] = (
    ("merchants", generate_merchants.generate),
    ("macro", generate_macro.generate),
    ("gateway", generate_gateway.generate),
    ("settlements", generate_settlements.generate),
    ("batches", generate_batches.generate),
)


def main() -> None:
    for name, fn in STEPS:
        print(f"\n=== {name} ===")
        t0 = time.time()
        fn()
        print(f"  → completed in {time.time() - t0:0.1f}s")


if __name__ == "__main__":
    main()
