"""Top movers — merchants driving the forecast up / down.

Ranks merchants by comparing the most recent 30-day volume to the prior
30-day period. Surfaces both the biggest positive contributors and the
biggest drags so Daniel can see who is shaping the portfolio view.
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from ..config import GOLD
from ..db import execute

router = APIRouter()


@router.get("/forecast/top-movers")
def top_movers(limit: int = Query(default=10, le=50)) -> dict:
    # Compare trailing-30-day volume to the 30-day period before that.
    base = f"""
        WITH recent AS (
          SELECT merchant_id, SUM(gross_volume) AS recent_30d
          FROM {GOLD}.daily_merchant_volume
          WHERE activity_date >= date_sub(current_date(), 30)
          GROUP BY merchant_id
        ),
        prior AS (
          SELECT merchant_id, SUM(gross_volume) AS prior_30d
          FROM {GOLD}.daily_merchant_volume
          WHERE activity_date BETWEEN date_sub(current_date(), 60)
                               AND    date_sub(current_date(), 31)
          GROUP BY merchant_id
        ),
        joined AS (
          SELECT
            COALESCE(r.merchant_id, p.merchant_id) AS merchant_id,
            COALESCE(r.recent_30d, 0)               AS recent_30d,
            COALESCE(p.prior_30d, 0)                AS prior_30d,
            COALESCE(r.recent_30d, 0) - COALESCE(p.prior_30d, 0)              AS delta_volume,
            CASE WHEN COALESCE(p.prior_30d, 0) > 0
                 THEN (COALESCE(r.recent_30d, 0) / p.prior_30d - 1) * 100 END AS delta_pct
          FROM recent r
          FULL OUTER JOIN prior p USING (merchant_id)
        )
        SELECT
          j.merchant_id,
          m.legal_name,
          m.industry_segment,
          m.industry_segment_detail,
          m.state AS merchant_state,
          j.recent_30d,
          j.prior_30d,
          j.delta_volume,
          j.delta_pct
        FROM joined j
        LEFT JOIN {GOLD}.merchant_profile m USING (merchant_id)
        WHERE m.status = 'active'
    """

    gainers = execute(
        base + " ORDER BY j.delta_volume DESC LIMIT :lim",
        {"lim": limit},
    )
    decliners = execute(
        base + " ORDER BY j.delta_volume ASC LIMIT :lim",
        {"lim": limit},
    )
    top_volume = execute(
        base + " ORDER BY j.recent_30d DESC LIMIT :lim",
        {"lim": limit},
    )
    return {
        "top_volume": top_volume,
        "gainers": gainers,
        "decliners": decliners,
    }
