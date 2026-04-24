"""Generate gateway transaction history (Connected Payments / Epsilon).

Driven by the merchant behavior baselines written by `generate_merchants`.
Emits one CSV per year-month covering the full 24-month history window.

Daily transaction count per merchant is modeled as a Poisson draw with
mean = base_daily * growth * seasonal * weekend * macro_overlay * lifecycle,
then gated by the merchant's active window (onboarding → closure).

Schema:
    transaction_id, transaction_token, merchant_id, timestamp_utc, amount,
    card_present_flag, auth_response_code, batch_id, mcc_code
"""

from __future__ import annotations

import calendar
import os
import sys
import uuid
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


# ---------------------------------------------------------------------------
# Daily rate modeling
# ---------------------------------------------------------------------------

def _month_distance(a: date, b: date) -> int:
    return (a.year - b.year) * 12 + (a.month - b.month)


def _segment_seasonal(segment_name: str, month: int) -> float:
    """Monthly multiplier for segment seasonality. Mean ~1.0 over the year."""
    peak_month, amp = {
        "restaurants": (6, 0.10),
        "retail_apparel": (11, 0.20),
        "entertainment": (7, 0.15),
        "grocery": (12, 0.08),
        "fuel": (7, 0.06),
        "healthcare": (1, 0.05),
        "utilities": (1, 0.08),
    }[segment_name]
    return 1.0 + amp * np.cos(2 * np.pi * (month - peak_month) / 12)


def _macro_overlay(dt: date, discretionary: bool) -> float:
    """Divergence window overlay mirroring generate_macro."""
    if not (C.DIVERGENCE_START <= dt <= C.DIVERGENCE_END):
        return 1.0
    span = _month_distance(C.DIVERGENCE_END, C.DIVERGENCE_START)
    into = _month_distance(dt, C.DIVERGENCE_START)
    shape = 1 - abs((into / max(span, 1)) - 0.5) * 2   # 0 at edges, 1 at center
    return (1 - 0.10 * shape) if discretionary else (1 + 0.05 * shape)


def _lifecycle_factor(
    archetype: str,
    dt: date,
    onboarding: date,
    closure: date | None,
) -> float:
    """Per-day factor that captures onboarding ramp, decline, churn, etc."""
    if dt < onboarding:
        return 0.0
    if closure is not None and dt > closure:
        return 0.0

    if archetype == "new_onboard":
        days_in = (dt - onboarding).days
        # Ramp from 0.2 to 1.0 over the first 90 days
        return float(min(1.0, 0.2 + 0.8 * (days_in / 90)))

    if archetype == "declining_at_risk":
        # Smooth decline over the trailing 75 days of the history window
        decline_start = C.AS_OF_DATE - timedelta(days=75)
        if dt < decline_start:
            return 1.0
        progress = (dt - decline_start).days / 75
        return float(max(0.4, 1.0 - 0.6 * progress))

    if archetype == "churned" and closure is not None:
        # Mirror the same 3-month decline leading into closure
        decline_start = closure - timedelta(days=90)
        if dt < decline_start:
            return 1.0
        progress = (dt - decline_start).days / 90
        return float(max(0.05, 1.0 - 0.95 * progress))

    return 1.0


def _daily_means(
    behavior: pd.DataFrame,
    month_start: date,
    month_end: date,
    rng: np.random.Generator,
) -> tuple[np.ndarray, list[date]]:
    """Return (means[merchants, days], day_list) for the given month window."""
    day_list = [month_start + timedelta(days=i) for i in range((month_end - month_start).days + 1)]
    n_merchants = len(behavior)
    n_days = len(day_list)

    means = np.zeros((n_merchants, n_days), dtype=np.float64)

    # Prepare vectorized pieces that don't depend on merchant.
    day_of_week = np.array([d.weekday() for d in day_list])      # 0 = Monday
    month_nums = np.array([d.month for d in day_list])
    is_weekend = day_of_week >= 5

    # Precompute macro overlay per (disc flag, day) — two vectors.
    macro_disc = np.array([_macro_overlay(d, True) for d in day_list])
    macro_nondisc = np.array([_macro_overlay(d, False) for d in day_list])

    for i, (_, row) in enumerate(behavior.iterrows()):
        arch = row["archetype"]
        seg_name = row["industry_segment_detail"]
        discretionary = bool(row["discretionary"])
        base = float(row["base_daily_txn"])
        weekend_mult = float(row["weekend_multiplier"])
        trend = float(row["trend_monthly"])
        volatility = float(row["volatility"])

        onboarding = row["onboarding_date"]
        closure = row["closure_date"]
        if isinstance(onboarding, pd.Timestamp):
            onboarding = onboarding.date()
        if isinstance(closure, pd.Timestamp):
            closure = closure.date()
        elif closure is pd.NaT or closure is None:
            closure = None

        # Secular trend based on whole-month distance from history start
        # (so growth stays smooth across month boundaries)
        months_in = np.array([_month_distance(d, C.HISTORY_START_DATE) + (d.day - 1) / 30 for d in day_list])
        growth = (1 + trend) ** months_in

        # Seasonal and weekend factors
        seasonal = np.array([_segment_seasonal(seg_name, m) for m in month_nums])
        weekend = np.where(is_weekend, weekend_mult, 1.0)

        # Macro overlay
        macro = macro_disc if discretionary else macro_nondisc

        # Lifecycle gating (pointwise)
        lifecycle = np.array([_lifecycle_factor(arch, d, onboarding, closure) for d in day_list])

        # Merchant-specific daily noise ~ lognormal(0, volatility)
        noise = rng.lognormal(mean=0.0, sigma=volatility, size=n_days)

        means[i, :] = base * growth * seasonal * weekend * macro * lifecycle * noise

    return means, day_list


# ---------------------------------------------------------------------------
# Transaction-level generation
# ---------------------------------------------------------------------------

def _sample_amounts(base_tickets: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Gamma-distributed amounts around each merchant's base ticket."""
    # Gamma shape k=4 gives moderate right-skew (realistic ticket distribution).
    k = 4.0
    scale = base_tickets / k
    raw = rng.gamma(shape=k, scale=scale)
    # Snap to cents and enforce a $1 minimum.
    return np.round(np.maximum(raw, 1.00), 2)


def _sample_timestamps(day: date, n: int, segment_name: str, rng: np.random.Generator) -> np.ndarray:
    """Intraday timestamps biased toward the segment's peak hours."""
    # Default weights across 24 hours (weight = relative probability)
    weights = np.ones(24)
    if segment_name == "restaurants":
        for h, w in [(11, 2.0), (12, 3.0), (13, 2.5), (17, 2.5), (18, 3.5), (19, 3.0), (20, 2.0)]:
            weights[h] = w
    elif segment_name in ("retail_apparel", "entertainment"):
        for h, w in [(11, 1.5), (12, 1.8), (13, 2.0), (14, 2.2), (15, 2.2), (16, 2.0), (17, 1.8), (18, 1.5), (19, 1.2)]:
            weights[h] = w
    elif segment_name == "grocery":
        for h, w in [(10, 1.5), (11, 1.8), (16, 2.0), (17, 2.5), (18, 2.5), (19, 2.0)]:
            weights[h] = w
    elif segment_name == "fuel":
        for h, w in [(7, 2.2), (8, 2.5), (9, 1.8), (16, 2.0), (17, 2.5), (18, 2.2)]:
            weights[h] = w
    elif segment_name == "healthcare":
        for h, w in [(9, 2.0), (10, 2.3), (11, 2.3), (13, 1.8), (14, 2.0), (15, 1.8)]:
            weights[h] = w
    # Zero out overnight hours except for 24-hour segments.
    for h in (0, 1, 2, 3, 4, 5):
        weights[h] = 0.05

    p = weights / weights.sum()
    hours = rng.choice(24, size=n, p=p)
    minutes = rng.integers(0, 60, size=n)
    seconds = rng.integers(0, 60, size=n)
    base_ts = datetime(day.year, day.month, day.day)
    return np.array([
        base_ts + timedelta(hours=int(h), minutes=int(m), seconds=int(s))
        for h, m, s in zip(hours, minutes, seconds)
    ])


def _sample_auth_codes(n: int, rng: np.random.Generator) -> np.ndarray:
    codes, weights = zip(*C.AUTH_CODES)
    p = np.array(weights) / sum(weights)
    return np.array(codes)[rng.choice(len(codes), size=n, p=p)]


# ---------------------------------------------------------------------------
# Monthly writer
# ---------------------------------------------------------------------------

def _write_month(
    behavior: pd.DataFrame,
    year: int,
    month: int,
    rng: np.random.Generator,
) -> tuple[int, Path]:
    """Generate and write one month of gateway transactions. Returns (row_count, path)."""
    first = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    last = date(year, month, last_day)
    # Clamp against the history window edges
    month_start = max(first, C.HISTORY_START_DATE)
    month_end = min(last, C.HISTORY_END_DATE)
    if month_start > month_end:
        return 0, C.GATEWAY_DIR / f"{C.format_month_key(year, month)}.csv"

    means, day_list = _daily_means(behavior, month_start, month_end, rng)
    # Poisson-sample integer counts
    counts = rng.poisson(np.clip(means, 0.0, None)).astype(np.int64)

    total = int(counts.sum())
    if total == 0:
        empty_path = C.GATEWAY_DIR / f"{C.format_month_key(year, month)}.csv"
        pd.DataFrame(columns=[
            "transaction_id", "transaction_token", "merchant_id", "timestamp_utc",
            "amount", "card_present_flag", "auth_response_code", "batch_id", "mcc_code",
        ]).to_csv(empty_path, index=False)
        return 0, empty_path

    merchant_ids = behavior["merchant_id"].to_numpy()
    mcc_codes = behavior["mcc_code"].to_numpy()
    base_tickets = behavior["base_ticket"].to_numpy()
    segment_detail = behavior["industry_segment_detail"].to_numpy()
    card_present_bias = np.array([
        0.99 if s in ("fuel", "grocery") else 0.96 if s in ("restaurants", "retail_apparel") else 0.92
        for s in segment_detail
    ])

    # Build long arrays via np.repeat where possible.
    merchant_idx_long = np.repeat(np.arange(len(behavior)), counts.sum(axis=1))
    day_idx_per_merchant = np.concatenate([
        np.repeat(np.arange(len(day_list)), counts[m]) for m in range(len(behavior))
    ])

    merchant_id_long = merchant_ids[merchant_idx_long]
    mcc_long = mcc_codes[merchant_idx_long]
    base_ticket_long = base_tickets[merchant_idx_long]
    card_present_p_long = card_present_bias[merchant_idx_long]

    amounts = _sample_amounts(base_ticket_long, rng)

    # Timestamps must be generated per (merchant, day) cell so we can weight hours by segment.
    timestamps = np.empty(total, dtype=object)
    cursor = 0
    for m in range(len(behavior)):
        row_counts = counts[m]
        if row_counts.sum() == 0:
            continue
        seg = segment_detail[m]
        for d_i, n_ij in enumerate(row_counts):
            if n_ij == 0:
                continue
            timestamps[cursor:cursor + n_ij] = _sample_timestamps(day_list[d_i], int(n_ij), seg, rng)
            cursor += int(n_ij)

    # Card present flag — Bernoulli with per-segment bias.
    card_present_flag = rng.random(total) < card_present_p_long

    auth_codes = _sample_auth_codes(total, rng)

    # UUIDs: use numpy-sampled ints to build hex strings (faster than uuid4 per row).
    def _uuid_batch(n: int) -> np.ndarray:
        hi = rng.integers(0, 2**64, size=n, dtype=np.uint64)
        lo = rng.integers(0, 2**64, size=n, dtype=np.uint64)
        return np.array([f"{int(a):016x}{int(b):016x}" for a, b in zip(hi, lo)])

    txn_ids = _uuid_batch(total)
    txn_tokens = _uuid_batch(total)

    # Batch id: one per (merchant, day)
    batch_ids = np.array([
        f"BAT-{mid}-{day_list[d_i].strftime('%Y%m%d')}"
        for mid, d_i in zip(merchant_id_long, day_idx_per_merchant)
    ])

    df = pd.DataFrame({
        "transaction_id": txn_ids,
        "transaction_token": txn_tokens,
        "merchant_id": merchant_id_long,
        "timestamp_utc": [t.isoformat() for t in timestamps],
        "amount": amounts,
        "card_present_flag": card_present_flag,
        "auth_response_code": auth_codes,
        "batch_id": batch_ids,
        "mcc_code": mcc_long,
    })
    df = df.sort_values("timestamp_utc").reset_index(drop=True)

    out = C.GATEWAY_DIR / f"{C.format_month_key(year, month)}.csv"
    df.to_csv(out, index=False)
    return total, out


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def generate() -> None:
    C.ensure_dirs()
    if not C.MERCHANT_BEHAVIOR_FILE.exists():
        raise SystemExit(
            f"Missing {C.MERCHANT_BEHAVIOR_FILE}. Run generate_merchants first."
        )

    behavior = pd.read_parquet(C.MERCHANT_BEHAVIOR_FILE)
    rng = np.random.default_rng(C.RANDOM_SEED + 101)

    months = C.iter_history_months()
    total_rows = 0
    for (y, m) in months:
        n, path = _write_month(behavior, y, m, rng)
        total_rows += n
        print(f"  {C.format_month_key(y, m)}: {n:>10,} rows → {path.name}")

    print(f"\nTotal gateway transactions: {total_rows:,} across {len(months)} months")


if __name__ == "__main__":
    generate()
