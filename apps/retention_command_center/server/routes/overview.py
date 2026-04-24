"""Overview metrics — headline counts + strip-plot data for the landing view."""

from __future__ import annotations

from fastapi import APIRouter

from ..config import GOLD
from ..db import execute

router = APIRouter()


@router.get("/overview")
def overview() -> dict:
    """Return summary counts by tier, total liquidated damages exposure, and
    the full probability-per-merchant array the strip plot renders from."""

    tier_rows = execute(
        f"""
        SELECT
          risk_tier,
          COUNT(*)                                  AS merchant_count,
          SUM(liquidated_damages_amount)            AS liq_damages_exposure,
          AVG(attrition_probability)                AS avg_probability
        FROM {GOLD}.attrition_risk_scores
        GROUP BY risk_tier
        """
    )

    totals = execute(
        f"""
        SELECT
          COUNT(*)                                                            AS total_merchants,
          SUM(CASE WHEN risk_tier IN ('Critical','High') THEN 1 ELSE 0 END)   AS at_risk_merchants,
          SUM(CASE WHEN risk_tier IN ('Critical','High')
                   THEN liquidated_damages_amount ELSE 0 END)                 AS at_risk_exposure,
          SUM(CASE WHEN risk_tier = 'Critical' THEN 1 ELSE 0 END)             AS critical_merchants
        FROM {GOLD}.attrition_risk_scores
        """
    )

    # One row per scored merchant for the strip plot (lightweight: id + probability + tier + segment).
    strip = execute(
        f"""
        SELECT
          merchant_id,
          attrition_probability,
          risk_tier,
          industry_segment
        FROM {GOLD}.attrition_risk_scores
        ORDER BY attrition_probability DESC
        """
    )

    # Small-multiples data: last-30-day at-risk count per segment per day.
    # Rolling count of merchants whose daily alert_tier is monitor/hold_batches.
    segment_series = execute(
        f"""
        SELECT
          activity_date,
          industry_segment,
          SUM(CASE WHEN alert_tier IN ('monitor','hold_batches') THEN 1 ELSE 0 END) AS at_risk_count
        FROM {GOLD}.customer_health_metrics
        WHERE activity_date >= date_sub(current_date(), 30)
        GROUP BY activity_date, industry_segment
        ORDER BY activity_date, industry_segment
        """
    )

    return {
        "totals": totals[0] if totals else {},
        "by_tier": tier_rows,
        "strip": strip,
        "segment_series": segment_series,
    }
