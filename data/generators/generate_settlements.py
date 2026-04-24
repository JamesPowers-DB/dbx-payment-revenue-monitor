"""Generate acquirer clearing & settlement records.

Derived from approved gateway transactions (one settlement per approved
transaction, joined by `transaction_token`). Applies interchange and
network fees and sets a T+1 business-day settlement date.

Output: seed/acquirer_settlements/YYYY-MM.csv (one file per transaction month).

Schema:
    settlement_id, transaction_token, merchant_id, settlement_date,
    card_network, gross_amount, interchange_fee, network_fee,
    net_funded_amount
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta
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


def _next_business_day(d: date) -> date:
    """T+1 funding, skipping weekends (no holiday calendar for demo)."""
    nd = d + timedelta(days=1)
    while nd.weekday() >= 5:
        nd += timedelta(days=1)
    return nd


def _sample_networks(n: int, rng: np.random.Generator) -> np.ndarray:
    names, weights = zip(*C.CARD_NETWORKS)
    p = np.array(weights) / sum(weights)
    return np.array(names)[rng.choice(len(names), size=n, p=p)]


def _uuid_batch(n: int, rng: np.random.Generator) -> np.ndarray:
    hi = rng.integers(0, 2**64, size=n, dtype=np.uint64)
    lo = rng.integers(0, 2**64, size=n, dtype=np.uint64)
    return np.array([f"{int(a):016x}{int(b):016x}" for a, b in zip(hi, lo)])


def _process_month(path: Path, rng: np.random.Generator) -> tuple[int, Path]:
    """Read one gateway month CSV, emit the corresponding settlements CSV."""
    gw = pd.read_csv(
        path,
        usecols=["transaction_token", "merchant_id", "timestamp_utc", "amount", "auth_response_code"],
        dtype={"auth_response_code": "string"},
    )
    # Only approved transactions clear + settle.
    gw = gw[gw["auth_response_code"] == "00"].reset_index(drop=True)
    n = len(gw)
    out_path = C.SETTLEMENT_DIR / path.name
    if n == 0:
        pd.DataFrame(columns=[
            "settlement_id", "transaction_token", "merchant_id", "settlement_date",
            "card_network", "gross_amount", "interchange_fee", "network_fee",
            "net_funded_amount",
        ]).to_csv(out_path, index=False)
        return 0, out_path

    # Settlement dates: T+1 business day of transaction date.
    txn_dates = pd.to_datetime(gw["timestamp_utc"]).dt.date.to_numpy()
    settlement_dates = np.array([_next_business_day(d).isoformat() for d in txn_dates])

    gross = gw["amount"].to_numpy(dtype=np.float64)
    interchange = np.round(gross * C.INTERCHANGE_RATE + C.INTERCHANGE_PER_TXN, 2)
    network = np.round(gross * C.NETWORK_FEE_RATE, 2)
    # Tiny jitter per transaction to reflect card-type variability (±15% of interchange).
    jitter = 1 + rng.uniform(-0.15, 0.15, size=n)
    interchange = np.round(interchange * jitter, 2)
    net_funded = np.round(gross - interchange - network, 2)

    df = pd.DataFrame({
        "settlement_id": _uuid_batch(n, rng),
        "transaction_token": gw["transaction_token"].to_numpy(),
        "merchant_id": gw["merchant_id"].to_numpy(),
        "settlement_date": settlement_dates,
        "card_network": _sample_networks(n, rng),
        "gross_amount": gross,
        "interchange_fee": interchange,
        "network_fee": network,
        "net_funded_amount": net_funded,
    })
    df = df.sort_values(["settlement_date", "merchant_id"]).reset_index(drop=True)
    df.to_csv(out_path, index=False)
    return n, out_path


def generate() -> None:
    C.ensure_dirs()
    rng = np.random.default_rng(C.RANDOM_SEED + 202)

    gateway_files = sorted(C.GATEWAY_DIR.glob("*.csv"))
    if not gateway_files:
        raise SystemExit(
            f"No gateway CSVs found in {C.GATEWAY_DIR}. Run generate_gateway first."
        )

    total = 0
    for path in gateway_files:
        n, out = _process_month(path, rng)
        total += n
        print(f"  {path.stem}: {n:>10,} rows → {out.name}")

    print(f"\nTotal settlement records: {total:,}")


if __name__ == "__main__":
    generate()
