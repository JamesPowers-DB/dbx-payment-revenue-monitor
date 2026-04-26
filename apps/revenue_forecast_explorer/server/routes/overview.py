"""Forecast overview — summary + monthly history + forecast + macro overlay.

All heavy lifting is pushed to SQL so the app stays a thin routing layer.

History + summary read from `daily_merchant_volume` joined to `merchant_profile`
rather than `customer_health_metrics`. The health-metrics table is per-day-dense
(zero-filled across the full 24-month window) and does not surface
`ncr_net_revenue`; the volume table is sparse, smaller, and has both columns.
"""

from __future__ import annotations

from fastapi import APIRouter

from ..config import GOLD
from ..db import execute

router = APIRouter()


@router.get("/forecast/overview")
def overview() -> dict:
    # Historical monthly totals — per-segment rows. Aggregate ("all") rows are
    # supplied by the forecast table, which already unions history + forecast.
    history = execute(
        f"""
        SELECT
          date_trunc('MONTH', v.activity_date)::DATE AS revenue_month,
          m.industry_segment,
          SUM(v.gross_volume)                         AS gross_volume,
          SUM(v.ncr_net_revenue)                      AS ncr_net_revenue
        FROM {GOLD}.daily_merchant_volume v
          JOIN {GOLD}.merchant_profile m USING (merchant_id)
        GROUP BY 1, 2
        ORDER BY revenue_month, industry_segment
        """
    )

    # Forecast (materialized by the pipeline via AI_FORECAST). The table holds
    # both history (is_history = true) and forecast (is_history = false) rows
    # at month × segment grain (segment includes 'all' for the aggregate).
    forecast = execute(
        f"""
        SELECT
          revenue_month,
          industry_segment,
          forecast_gross_volume,
          forecast_lower_bound,
          forecast_upper_bound,
          is_history
        FROM {GOLD}.revenue_forecast
        WHERE is_history = false
        ORDER BY revenue_month, industry_segment
        """
    )

    # Macro overlay — month × segment_detail, already in gold
    macro = execute(
        f"""
        SELECT
          indicator_date,
          industry_segment,
          industry_segment_detail,
          retail_sales_index,
          consumer_spending_index,
          yoy_change_pct,
          is_divergence_window
        FROM {GOLD}.macro_indicators
        ORDER BY indicator_date, industry_segment_detail
        """
    )

    # Summary — MTD vs prior month vs YoY, plus projected month-end for the
    # aggregate forecast (current-month forecast row from revenue_forecast).
    summary = execute(
        f"""
        WITH
        cur AS (
          SELECT SUM(gross_volume) AS mtd_volume
          FROM {GOLD}.daily_merchant_volume
          WHERE activity_date >= date_trunc('MONTH', current_date())
        ),
        prior AS (
          SELECT SUM(gross_volume) AS prior_month_volume
          FROM {GOLD}.daily_merchant_volume
          WHERE activity_date BETWEEN date_trunc('MONTH', add_months(current_date(), -1))
                               AND    last_day(add_months(current_date(), -1))
        ),
        same_month_prior_year AS (
          SELECT SUM(gross_volume) AS prior_year_volume
          FROM {GOLD}.daily_merchant_volume
          WHERE activity_date BETWEEN date_trunc('MONTH', add_months(current_date(), -12))
                               AND    last_day(add_months(current_date(), -12))
        ),
        projected AS (
          SELECT
            forecast_gross_volume  AS projected_month_end,
            forecast_lower_bound   AS projected_month_end_lower,
            forecast_upper_bound   AS projected_month_end_upper
          FROM {GOLD}.revenue_forecast
          WHERE is_history = false
            AND industry_segment = 'all'
            AND revenue_month = date_trunc('MONTH', current_date())::DATE
          LIMIT 1
        )
        SELECT
          (SELECT mtd_volume FROM cur)                                   AS mtd_volume,
          (SELECT prior_month_volume FROM prior)                          AS prior_month_volume,
          (SELECT prior_year_volume FROM same_month_prior_year)           AS prior_year_volume,
          (SELECT projected_month_end FROM projected)                     AS projected_month_end,
          (SELECT projected_month_end_lower FROM projected)               AS projected_month_end_lower,
          (SELECT projected_month_end_upper FROM projected)               AS projected_month_end_upper
        """
    )

    return {
        "summary": summary[0] if summary else {},
        "history": history,
        "forecast": forecast,
        "macro": macro,
    }
