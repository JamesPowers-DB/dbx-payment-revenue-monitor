"""Generate the macro economic indicators dataset.

One row per (indicator month × industry segment detail). The window matches
the rest of the demo; a COVID-era divergence pattern is embedded around
months 10–14 to echo Daniel's example (discretionary drops, non-discretionary
rises during the divergence window).

Output:
  seed/macro_indicators/macro_indicators.csv

Per project decisions, this table is intended to land as a Delta table in
`payments_demo.raw_data` (simulating a Delta Sharing feed). The generator
emits CSV locally; the bronze load step will materialize it as Delta.
"""

from __future__ import annotations

import os
import sys
from datetime import date

import numpy as np
import pandas as pd

# Self-bootstrap: handles regular execution and Databricks notebook context.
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

from data.generators import config as C


# Human-readable category mapping for each industry segment detail.
_SEGMENT_CATEGORY: dict[str, str] = {
    "restaurants": "Food Services & Drinking Places",
    "retail_apparel": "Clothing & Accessories Retail",
    "entertainment": "Arts, Entertainment & Recreation",
    "grocery": "Food & Beverage Stores",
    "fuel": "Gasoline Stations",
    "healthcare": "Healthcare & Social Assistance",
    "utilities": "Utilities & Telecom",
}

# CPI category names mirror BLS groupings loosely.
_CPI_CATEGORY: dict[str, str] = {
    "restaurants": "Food away from home",
    "retail_apparel": "Apparel",
    "entertainment": "Recreation",
    "grocery": "Food at home",
    "fuel": "Motor fuel",
    "healthcare": "Medical care",
    "utilities": "Energy services",
}


def _month_index(y: int, m: int) -> date:
    return date(y, m, 1)


def _month_distance(d: date, ref: date) -> int:
    return (d.year - ref.year) * 12 + (d.month - ref.month)


def generate() -> None:
    C.ensure_dirs()
    rng = np.random.default_rng(C.RANDOM_SEED + 17)

    months = C.iter_history_months()
    # Build in a two-pass structure so YoY can look back cleanly.
    indices_by_segment: dict[str, list[dict]] = {}

    # Secular inflation drift (~3% annual) applied consistently across segments.
    annual_inflation = 0.03
    # Base indices anchored at 100 at the start of the window.
    base_start = 100.0

    for segment in C.SEGMENTS:
        seg_rows: list[dict] = []
        # Each segment gets its own annual growth baseline and seasonal shape.
        segment_growth_annual = rng.uniform(0.005, 0.035) if not segment.discretionary else rng.uniform(-0.010, 0.025)
        # Seasonal amplitudes: discretionary (entertainment, apparel) swing more.
        seasonal_amp = {
            "restaurants": 0.025,
            "retail_apparel": 0.060,
            "entertainment": 0.045,
            "grocery": 0.015,
            "fuel": 0.030,
            "healthcare": 0.010,
            "utilities": 0.020,
        }[segment.name]

        # Persistent monthly noise series for realism (small random walk).
        walk = np.cumsum(rng.normal(0, 0.004, size=len(months)))

        for i, (y, m) in enumerate(months):
            dt = _month_index(y, m)
            # Secular growth
            growth = (1 + segment_growth_annual) ** (i / 12)
            # Seasonal (peak varies by segment)
            peak_month = {
                "restaurants": 6,      # summer
                "retail_apparel": 11,  # holiday
                "entertainment": 7,
                "grocery": 12,
                "fuel": 7,
                "healthcare": 1,       # flu season / deductible resets
                "utilities": 1,
            }[segment.name]
            seasonal = 1 + seasonal_amp * np.cos(2 * np.pi * (m - peak_month) / 12)

            # Inflation drift (applied to CPI signal)
            cpi_drift = (1 + annual_inflation) ** (i / 12)

            # Divergence overlay: weaken discretionary, boost non-discretionary.
            divergence = 1.0
            if C.DIVERGENCE_START <= dt <= C.DIVERGENCE_END:
                # Ramp up then down for a smooth bowl/peak shape within the window.
                months_into = _month_distance(dt, C.DIVERGENCE_START)
                span = _month_distance(C.DIVERGENCE_END, C.DIVERGENCE_START)
                # 0 at edges, 1 at center
                shape = 1 - abs((months_into / max(span, 1)) - 0.5) * 2
                if segment.discretionary:
                    divergence = 1 - 0.10 * shape      # up to 10% drop
                else:
                    divergence = 1 + 0.05 * shape      # up to 5% lift

            retail_idx = base_start * growth * seasonal * divergence * (1 + walk[i])
            consumer_idx = base_start * growth * (1 + 0.6 * (seasonal - 1)) * divergence * (1 + walk[i] * 0.8)

            # CPI category — reflects the inflation drift plus category-specific noise.
            cpi_noise = rng.normal(0, 0.003)
            cpi_val = base_start * cpi_drift * (1 + cpi_noise)

            # YoY change filled in a second pass below.
            seg_rows.append({
                "indicator_date": dt.isoformat(),
                "industry_segment": "discretionary" if segment.discretionary else "non-discretionary",
                "industry_segment_detail": segment.name,
                "mcc_category": _SEGMENT_CATEGORY[segment.name],
                "cpi_category": _CPI_CATEGORY[segment.name],
                "retail_sales_index": round(retail_idx, 3),
                "consumer_spending_index": round(consumer_idx, 3),
                "cpi_index": round(cpi_val, 3),
                "yoy_change_pct": None,
            })

        indices_by_segment[segment.name] = seg_rows

    # Second pass: fill YoY where we have 12+ months of prior data.
    rows: list[dict] = []
    for seg_rows in indices_by_segment.values():
        for i, row in enumerate(seg_rows):
            if i >= 12:
                prior = seg_rows[i - 12]["retail_sales_index"]
                row["yoy_change_pct"] = round((row["retail_sales_index"] / prior - 1) * 100, 3)
            rows.append(row)

    df = pd.DataFrame(rows).sort_values(["indicator_date", "industry_segment_detail"]).reset_index(drop=True)
    out = C.MACRO_DIR / "macro_indicators.csv"
    df.to_csv(out, index=False)

    print(f"Wrote {len(df)} macro rows → {out}")
    print(f"  months: {df.indicator_date.min()} → {df.indicator_date.max()}")
    print(f"  segments: {df.industry_segment_detail.nunique()}")


if __name__ == "__main__":
    generate()
