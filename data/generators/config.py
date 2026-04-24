"""Shared configuration for NCR Voyix payments demo data generators.

All generators read from this module so the generated datasets stay
internally consistent (merchant IDs, date windows, segment mix, etc.).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_ROOT = Path(__file__).resolve().parent.parent
SEED_ROOT = DATA_ROOT / "seed"

MERCHANT_DIR = SEED_ROOT / "merchant_master"
GATEWAY_DIR = SEED_ROOT / "gateway_transactions"
SETTLEMENT_DIR = SEED_ROOT / "acquirer_settlements"
BATCH_DIR = SEED_ROOT / "merchant_batches"
MACRO_DIR = SEED_ROOT / "macro_indicators"

# Internal file the generators use to carry per-merchant behavioral baselines
# between steps. Not part of the bronze ingestion — consumed by generators only.
MERCHANT_BEHAVIOR_FILE = SEED_ROOT / "_merchant_behavior.parquet"

# ---------------------------------------------------------------------------
# Time window
# ---------------------------------------------------------------------------

# "Today" for the demo. Held constant so regenerations are reproducible.
AS_OF_DATE = date(2026, 4, 21)

HISTORY_MONTHS = 24
HISTORY_START_DATE = date(2024, 4, 22)  # AS_OF_DATE - ~24 months
HISTORY_END_DATE = AS_OF_DATE

# Macro divergence window — echoes Daniel's COVID example.
# Place it around months 10–14 of the history window.
DIVERGENCE_START = date(2025, 2, 1)
DIVERGENCE_END = date(2025, 6, 30)

# ---------------------------------------------------------------------------
# Merchant population
# ---------------------------------------------------------------------------

MERCHANT_COUNT = 500

# Archetype name -> (share, description)
ARCHETYPES: dict[str, float] = {
    "healthy_grower": 0.25,          # 125 — +0.5–2%/mo, low variance
    "steady_performer": 0.25,        # 125 — flat
    "seasonal_discretionary": 0.12,  #  60 — weekend peaks, holiday spikes
    "seasonal_nondiscretionary": 0.10,  # 50 — mild monthly cycles
    "declining_at_risk": 0.08,       #  40 — still active, declining 60–90 days
    "churned": 0.05,                 #  25 — closed within the window
    "new_onboard": 0.10,             #  50 — onboarded mid-window
    "high_volatility": 0.03,         #  15 — erratic, possible fraud
    "whale": 0.02,                   #  10 — 10–50x typical volume
}

# Industry segment → (share, discretionary flag, MCC codes it draws from)
@dataclass(frozen=True)
class Segment:
    name: str
    share: float
    discretionary: bool
    mcc_codes: tuple[int, ...]
    avg_ticket_range: tuple[float, float]
    weekend_multiplier: float  # applied to daily txn counts


SEGMENTS: tuple[Segment, ...] = (
    # Discretionary (~55%)
    Segment("restaurants", 0.28, True, (5812, 5813, 5814), (18.0, 85.0), 1.45),
    Segment("retail_apparel", 0.15, True, (5651, 5661, 5691, 5699), (45.0, 180.0), 1.35),
    Segment("entertainment", 0.12, True, (7832, 7922, 7929, 7999), (22.0, 90.0), 1.70),
    # Non-discretionary (~45%)
    Segment("grocery", 0.16, False, (5411, 5422, 5441), (35.0, 120.0), 1.10),
    Segment("fuel", 0.12, False, (5541, 5542), (30.0, 75.0), 1.05),
    Segment("healthcare", 0.10, False, (8011, 8021, 8041, 8062), (65.0, 280.0), 0.70),
    Segment("utilities", 0.07, False, (4900, 4812, 4814, 4816), (55.0, 240.0), 0.85),
)

PRICING_TIERS = ("basic", "standard", "premium")
PRICING_TIER_WEIGHTS = (0.55, 0.35, 0.10)

# ---------------------------------------------------------------------------
# Transaction behavior
# ---------------------------------------------------------------------------

# Base daily transaction count range per archetype (before segment/seasonal mods).
BASE_DAILY_TXN: dict[str, tuple[int, int]] = {
    "healthy_grower":            (8, 40),
    "steady_performer":          (8, 40),
    "seasonal_discretionary":    (10, 50),
    "seasonal_nondiscretionary": (10, 50),
    "declining_at_risk":         (10, 40),
    "churned":                   (10, 40),
    "new_onboard":               (3, 20),
    "high_volatility":           (5, 60),
    "whale":                     (250, 900),
}

# Auth response codes (ISO-8583-ish) and their weights. "00" = approved.
AUTH_CODES: tuple[tuple[str, float], ...] = (
    ("00", 0.955),   # approved
    ("05", 0.018),   # do not honor
    ("51", 0.012),   # insufficient funds
    ("14", 0.006),   # invalid card number
    ("54", 0.004),   # expired card
    ("41", 0.003),   # lost card
    ("57", 0.002),   # transaction not permitted
)

# Card network distribution.
CARD_NETWORKS: tuple[tuple[str, float], ...] = (
    ("VISA", 0.45),
    ("MASTERCARD", 0.35),
    ("AMEX", 0.12),
    ("DISCOVER", 0.08),
)

# Fee structure used by settlement generator.
INTERCHANGE_RATE = 0.018        # 1.8% of gross
INTERCHANGE_PER_TXN = 0.12      # flat per transaction
NETWORK_FEE_RATE = 0.0014       # 0.14% of gross

# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------

RANDOM_SEED = 20260421


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ensure_dirs() -> None:
    """Create all seed output directories."""
    for d in (SEED_ROOT, MERCHANT_DIR, GATEWAY_DIR, SETTLEMENT_DIR, BATCH_DIR, MACRO_DIR):
        d.mkdir(parents=True, exist_ok=True)


def iter_history_months() -> list[tuple[int, int]]:
    """Return (year, month) pairs covering the full history window."""
    out: list[tuple[int, int]] = []
    y, m = HISTORY_START_DATE.year, HISTORY_START_DATE.month
    while (y, m) <= (HISTORY_END_DATE.year, HISTORY_END_DATE.month):
        out.append((y, m))
        m += 1
        if m == 13:
            m = 1
            y += 1
    return out


def format_month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def as_of_datetime() -> datetime:
    return datetime.combine(AS_OF_DATE, datetime.min.time())
