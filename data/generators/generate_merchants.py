"""Generate the merchant master dataset.

Outputs:
  - seed/merchant_master/merchants.json
        Customer-facing merchant master, ingested into bronze.
  - seed/_merchant_behavior.parquet
        Internal file consumed by downstream generators. Carries per-merchant
        archetype, baseline daily transaction count, average ticket, and
        onboarding / closure dates so gateway / settlement / batch generators
        stay consistent with this master.

Archetype and segment shares come from config.ARCHETYPES / config.SEGMENTS.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# Self-bootstrap: when run directly, make the repo root importable. Handles
# notebook execution where __file__ isn't defined by falling back to
# dbutils' notebook context.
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
from data.generators._names import NameFactory


# ---------------------------------------------------------------------------
# Allocation helpers
# ---------------------------------------------------------------------------

def _allocate_counts(total: int, shares: dict[str, float]) -> dict[str, int]:
    """Split `total` across keys by share, adjusting last bucket to sum exactly."""
    raw = {k: int(round(total * v)) for k, v in shares.items()}
    drift = total - sum(raw.values())
    if drift:
        last = list(shares)[-1]
        raw[last] += drift
    return raw


def _assign_archetypes(rng: np.random.Generator) -> list[str]:
    counts = _allocate_counts(C.MERCHANT_COUNT, C.ARCHETYPES)
    assignments: list[str] = []
    for name, n in counts.items():
        assignments.extend([name] * n)
    rng.shuffle(assignments)
    return assignments


def _assign_segments(archetypes: list[str], rng: np.random.Generator) -> list[C.Segment]:
    """Assign industry segments, respecting archetype ↔ segment affinity."""
    disc_segments = [s for s in C.SEGMENTS if s.discretionary]
    nondisc_segments = [s for s in C.SEGMENTS if not s.discretionary]

    disc_weights = np.array([s.share for s in disc_segments])
    disc_weights = disc_weights / disc_weights.sum()
    nondisc_weights = np.array([s.share for s in nondisc_segments])
    nondisc_weights = nondisc_weights / nondisc_weights.sum()
    all_weights = np.array([s.share for s in C.SEGMENTS])
    all_weights = all_weights / all_weights.sum()

    out: list[C.Segment] = []
    for arch in archetypes:
        if arch == "seasonal_discretionary":
            idx = rng.choice(len(disc_segments), p=disc_weights)
            out.append(disc_segments[idx])
        elif arch == "seasonal_nondiscretionary":
            idx = rng.choice(len(nondisc_segments), p=nondisc_weights)
            out.append(nondisc_segments[idx])
        else:
            idx = rng.choice(len(C.SEGMENTS), p=all_weights)
            out.append(C.SEGMENTS[idx])
    return out


# ---------------------------------------------------------------------------
# Behavior baselines
# ---------------------------------------------------------------------------

def _baseline_daily_txn(archetype: str, rng: np.random.Generator) -> float:
    lo, hi = C.BASE_DAILY_TXN[archetype]
    # log-normal around the midpoint to get a long-tailed distribution
    mid = (lo + hi) / 2
    sigma = 0.35
    val = rng.lognormal(mean=np.log(mid), sigma=sigma)
    return float(np.clip(val, lo * 0.5, hi * 1.8))


def _baseline_ticket(segment: C.Segment, rng: np.random.Generator) -> float:
    lo, hi = segment.avg_ticket_range
    return float(rng.uniform(lo, hi))


def _onboarding_date(archetype: str, rng: np.random.Generator) -> date:
    """New onboards start mid-window; everyone else before the window starts."""
    if archetype == "new_onboard":
        # Uniform over months 6..20 of the history window
        days_in = int(rng.integers(180, 600))
        return C.HISTORY_START_DATE + timedelta(days=days_in)
    # Everyone else onboarded prior to the history window (so we have full history)
    years_before = float(rng.uniform(1.5, 9.0))
    return C.HISTORY_START_DATE - timedelta(days=int(365 * years_before))


def _closure_date(
    archetype: str,
    onboarding: date,
    rng: np.random.Generator,
) -> date | None:
    """Closure date for the `churned` archetype only. Distribute across window."""
    if archetype != "churned":
        return None
    # Closure happens anywhere from month 4 through month 22 of the window
    earliest = max(onboarding + timedelta(days=120), C.HISTORY_START_DATE + timedelta(days=90))
    latest = C.HISTORY_END_DATE - timedelta(days=30)
    span = (latest - earliest).days
    offset = int(rng.integers(0, max(span, 1)))
    return earliest + timedelta(days=offset)


def _contract_dates(
    onboarding: date,
    closure: date | None,
    rng: np.random.Generator,
) -> tuple[date, date]:
    """Return (contract_start, contract_end).

    3-year term by convention, auto-renewed if it would have expired before the
    as-of date. Closed accounts still carry the renewed term on paper
    (liquidated damages apply through contract_end_date).
    """
    contract_start = onboarding
    term_years = int(rng.choice([2, 3, 3, 3, 5]))
    contract_end = contract_start + timedelta(days=365 * term_years)
    # Auto-renew any term that would have expired before as-of.
    while contract_end < C.AS_OF_DATE:
        contract_end = contract_end + timedelta(days=365 * term_years)
    return contract_start, contract_end


def _liquidated_damages(base_daily: float, tier: str, rng: np.random.Generator) -> float:
    """A flat-ish dollar figure that scales with merchant size."""
    size_factor = 1 + np.log1p(base_daily) / 3
    tier_mult = {"basic": 1.0, "standard": 1.4, "premium": 2.0}[tier]
    return round(2500 * size_factor * tier_mult * rng.uniform(0.85, 1.15), 2)


# ---------------------------------------------------------------------------
# Main generation
# ---------------------------------------------------------------------------

def generate() -> None:
    C.ensure_dirs()
    rng = np.random.default_rng(C.RANDOM_SEED)
    names = NameFactory(rng)

    archetypes = _assign_archetypes(rng)
    segments = _assign_segments(archetypes, rng)

    merchants: list[dict] = []
    behavior_rows: list[dict] = []

    for i, (arch, seg) in enumerate(zip(archetypes, segments), start=1):
        merchant_id = f"MRC-{i:05d}"
        onboarding = _onboarding_date(arch, rng)
        closure = _closure_date(arch, onboarding, rng)
        contract_start, contract_end = _contract_dates(onboarding, closure, rng)

        tier = rng.choice(C.PRICING_TIERS, p=C.PRICING_TIER_WEIGHTS)
        mcc = int(rng.choice(seg.mcc_codes))
        base_daily = _baseline_daily_txn(arch, rng)
        base_ticket = _baseline_ticket(seg, rng)
        volatility = {
            "healthy_grower": 0.12,
            "steady_performer": 0.10,
            "seasonal_discretionary": 0.18,
            "seasonal_nondiscretionary": 0.12,
            "declining_at_risk": 0.15,
            "churned": 0.18,
            "new_onboard": 0.22,
            "high_volatility": 0.55,
            "whale": 0.14,
        }[arch]

        # Monthly trend used by gateway generator. Positive = growth, negative = decline.
        trend_monthly = {
            "healthy_grower": float(rng.uniform(0.005, 0.020)),
            "steady_performer": float(rng.uniform(-0.002, 0.003)),
            "seasonal_discretionary": float(rng.uniform(-0.001, 0.008)),
            "seasonal_nondiscretionary": float(rng.uniform(0.000, 0.006)),
            "declining_at_risk": 0.0,   # decline is a late-window overlay, not secular
            "churned": 0.0,
            "new_onboard": float(rng.uniform(0.020, 0.060)),
            "high_volatility": float(rng.uniform(-0.005, 0.010)),
            "whale": float(rng.uniform(0.002, 0.010)),
        }[arch]

        legal_name = names.company(seg.name)
        dba_name = legal_name if rng.random() < 0.65 else names.company(seg.name)
        city, state = names.city_state()

        status = "closed" if closure else "active"

        merchants.append({
            "merchant_id": merchant_id,
            "legal_name": legal_name,
            "dba_name": dba_name,
            "mcc_code": mcc,
            "industry_segment_detail": seg.name,
            "industry_segment": "discretionary" if seg.discretionary else "non-discretionary",
            "city": city,
            "state": state,
            "onboarding_date": onboarding.isoformat(),
            "contract_start_date": contract_start.isoformat(),
            "contract_end_date": contract_end.isoformat(),
            "exclusivity_flag": True,
            "liquidated_damages_amount": _liquidated_damages(base_daily, str(tier), rng),
            "pricing_tier": str(tier),
            "status": status,
            "closure_date": closure.isoformat() if closure else None,
        })

        behavior_rows.append({
            "merchant_id": merchant_id,
            "archetype": arch,
            "industry_segment_detail": seg.name,
            "industry_segment": "discretionary" if seg.discretionary else "non-discretionary",
            "discretionary": seg.discretionary,
            "mcc_code": mcc,
            "onboarding_date": onboarding,
            "closure_date": closure,
            "base_daily_txn": base_daily,
            "base_ticket": base_ticket,
            "weekend_multiplier": seg.weekend_multiplier,
            "volatility": volatility,
            "trend_monthly": trend_monthly,
        })

    # Write user-facing JSON (one file — bronze ingestion can read as JSON array)
    merchants_path = C.MERCHANT_DIR / "merchants.json"
    merchants_path.write_text(json.dumps(merchants, indent=2))

    # Write internal behavior baselines as parquet for the other generators
    behavior_df = pd.DataFrame(behavior_rows)
    behavior_df.to_parquet(C.MERCHANT_BEHAVIOR_FILE, index=False)

    print(f"Wrote {len(merchants)} merchants → {merchants_path}")
    print(f"  active:  {sum(1 for m in merchants if m['status'] == 'active')}")
    print(f"  closed:  {sum(1 for m in merchants if m['status'] == 'closed')}")
    print(f"  discretionary:     {sum(1 for m in merchants if m['industry_segment'] == 'discretionary')}")
    print(f"  non-discretionary: {sum(1 for m in merchants if m['industry_segment'] == 'non-discretionary')}")
    print(f"Wrote behavior baselines → {C.MERCHANT_BEHAVIOR_FILE}")


if __name__ == "__main__":
    generate()
