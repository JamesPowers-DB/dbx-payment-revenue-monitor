"""Run every seed data generator in dependency order.

This package is designed to run locally — it produces ~4 GB of CSV / JSON / Parquet
under `data/seed/` which is then uploaded to Unity Catalog via `data/upload_seed.sh`.

    python -m data.generators.generate_all

Order:
    1. merchants   (foundation; writes internal _merchant_behavior.parquet)
    2. macro       (independent monthly indicators)
    3. gateway     (depends on merchant behavior)
    4. settlements (depends on gateway)
    5. batches     (depends on gateway + merchant behavior)
"""

from __future__ import annotations

import time
from collections.abc import Callable

from . import (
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
