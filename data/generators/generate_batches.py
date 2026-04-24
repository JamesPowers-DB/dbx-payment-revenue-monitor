"""Generate daily merchant batches.

One row per (merchant, batch_date) derived from gateway transactions. The
demo uses this table to drive volume-trend dashboards and the attrition
alert pipeline. Most batches are `normal`; a small share of declining /
at-risk merchants in the recent window show `held` to give the risk-team
dashboard something to react to.

Output: seed/merchant_batches/YYYY-MM.csv

Schema:
    batch_id, merchant_id, batch_date, transaction_count,
    approved_transaction_count, gross_amount, net_funded_amount, hold_status
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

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


def _process_month(
    gateway_path: Path,
    at_risk_ids: set[str],
    rng: np.random.Generator,
) -> tuple[int, Path]:
    gw = pd.read_csv(
        gateway_path,
        usecols=["batch_id", "merchant_id", "timestamp_utc", "amount", "auth_response_code"],
        dtype={"auth_response_code": "string"},
    )
    if gw.empty:
        out = C.BATCH_DIR / gateway_path.name
        pd.DataFrame(columns=[
            "batch_id", "merchant_id", "batch_date", "transaction_count",
            "approved_transaction_count", "gross_amount", "net_funded_amount",
            "hold_status",
        ]).to_csv(out, index=False)
        return 0, out

    gw["batch_date"] = pd.to_datetime(gw["timestamp_utc"]).dt.date
    gw["is_approved"] = gw["auth_response_code"] == "00"
    gw["net_amount"] = np.where(
        gw["is_approved"],
        gw["amount"] * (1 - C.INTERCHANGE_RATE - C.NETWORK_FEE_RATE) - C.INTERCHANGE_PER_TXN,
        0.0,
    )
    gw["approved_amount"] = np.where(gw["is_approved"], gw["amount"], 0.0)

    grp = gw.groupby(["batch_id", "merchant_id", "batch_date"], as_index=False).agg(
        transaction_count=("amount", "size"),
        approved_transaction_count=("is_approved", "sum"),
        gross_amount=("approved_amount", "sum"),
        net_funded_amount=("net_amount", "sum"),
    )
    grp["gross_amount"] = grp["gross_amount"].round(2)
    grp["net_funded_amount"] = grp["net_funded_amount"].round(2)

    # Hold logic: at-risk merchants within the final 30 days of history
    # occasionally get flagged (10% chance per batch in window) — gives the
    # risk dashboard a visible signal.
    hold_window_start = C.AS_OF_DATE - timedelta(days=30)
    is_at_risk = grp["merchant_id"].isin(at_risk_ids).to_numpy()
    in_window = (grp["batch_date"] >= hold_window_start).to_numpy()
    roll = rng.random(len(grp)) < 0.10
    grp["hold_status"] = np.where(is_at_risk & in_window & roll, "held", "normal")

    grp["batch_date"] = grp["batch_date"].astype(str)
    grp = grp.sort_values(["batch_date", "merchant_id"]).reset_index(drop=True)

    out = C.BATCH_DIR / gateway_path.name
    grp.to_csv(out, index=False)
    return len(grp), out


def generate() -> None:
    C.ensure_dirs()
    rng = np.random.default_rng(C.RANDOM_SEED + 303)

    if not C.MERCHANT_BEHAVIOR_FILE.exists():
        raise SystemExit(f"Missing {C.MERCHANT_BEHAVIOR_FILE}; run generate_merchants first.")
    behavior = pd.read_parquet(C.MERCHANT_BEHAVIOR_FILE)
    at_risk_ids = set(
        behavior[behavior["archetype"].isin(["declining_at_risk", "churned"])]["merchant_id"]
    )

    gateway_files = sorted(C.GATEWAY_DIR.glob("*.csv"))
    if not gateway_files:
        raise SystemExit(f"No gateway CSVs in {C.GATEWAY_DIR}; run generate_gateway first.")

    total_batches = 0
    total_held = 0
    for path in gateway_files:
        n, out = _process_month(path, at_risk_ids, rng)
        held = 0
        if n:
            held = int((pd.read_csv(out, usecols=["hold_status"])["hold_status"] == "held").sum())
        total_batches += n
        total_held += held
        held_note = f" (held: {held})" if held else ""
        print(f"  {path.stem}: {n:>7,} batches{held_note} → {out.name}")

    print(f"\nTotal batches: {total_batches:,}")
    print(f"Total held batches: {total_held}")


if __name__ == "__main__":
    generate()
