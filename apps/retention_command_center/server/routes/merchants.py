"""Merchant list + detail."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..config import GOLD
from ..db import execute

router = APIRouter()


@router.get("/merchants")
def list_merchants(
    tier: str | None = Query(default=None, description="Critical | High | Medium | Low"),
    segment: str | None = Query(default=None),
    state: str | None = Query(default=None),
    sort_by: str = Query(default="attrition_probability"),
    direction: str = Query(default="desc"),
    limit: int = Query(default=100, le=500),
) -> list[dict]:
    """Filtered, sortable merchant list for the main table view."""

    allowed_sort = {
        "attrition_probability", "wow_change_pct", "mom_change_pct",
        "days_to_contract_end", "liquidated_damages_amount", "legal_name",
    }
    if sort_by not in allowed_sort:
        raise HTTPException(status_code=400, detail=f"sort_by must be one of {sorted(allowed_sort)}")
    if direction.lower() not in {"asc", "desc"}:
        raise HTTPException(status_code=400, detail="direction must be asc or desc")

    wheres = []
    params: dict = {}
    if tier:
        wheres.append("risk_tier = :tier")
        params["tier"] = tier
    if segment:
        wheres.append("industry_segment_detail = :segment")
        params["segment"] = segment
    if state:
        wheres.append("merchant_state = :state")
        params["state"] = state
    where_sql = f"WHERE {' AND '.join(wheres)}" if wheres else ""

    # Sort direction is validated against a fixed set, so safe to inline.
    sql = f"""
        SELECT
          merchant_id,
          legal_name,
          dba_name,
          industry_segment,
          industry_segment_detail,
          merchant_state,
          attrition_probability,
          risk_tier,
          wow_change_pct,
          mom_change_pct,
          days_since_last_txn,
          held_batches_14d,
          contract_end_date,
          days_to_contract_end,
          liquidated_damages_amount,
          risk_reason_1,
          risk_reason_2,
          risk_reason_3
        FROM {GOLD}.attrition_risk_scores
        {where_sql}
        ORDER BY {sort_by} {direction.upper()}
        LIMIT :lim
    """
    params["lim"] = limit
    return execute(sql, params)


@router.get("/merchants/{merchant_id}")
def merchant_detail(merchant_id: str) -> dict:
    """Single merchant detail with a 90-day daily volume history for the sparkline."""
    score_rows = execute(
        f"""
        SELECT *
        FROM {GOLD}.attrition_risk_scores
        WHERE merchant_id = :mid
        """,
        {"mid": merchant_id},
    )
    if not score_rows:
        raise HTTPException(status_code=404, detail=f"No risk score for {merchant_id}")

    profile_rows = execute(
        f"""
        SELECT
          merchant_id, legal_name, dba_name, mcc_code,
          industry_segment, industry_segment_detail,
          city, state, pricing_tier, status,
          onboarding_date, contract_start_date, contract_end_date,
          liquidated_damages_amount, closure_date,
          tenure_months, contract_status,
          lifetime_gross_volume, lifetime_ncr_net_revenue, lifetime_txn_count,
          latest_wow_change_pct, latest_mom_change_pct, latest_alert_tier
        FROM {GOLD}.merchant_profile
        WHERE merchant_id = :mid
        """,
        {"mid": merchant_id},
    )

    volume_history = execute(
        f"""
        SELECT
          activity_date,
          gross_volume,
          txn_count,
          held_batch_count,
          any_batch_held
        FROM {GOLD}.daily_merchant_volume
        WHERE merchant_id = :mid
          AND activity_date >= date_sub(current_date(), 90)
        ORDER BY activity_date
        """,
        {"mid": merchant_id},
    )

    return {
        "score": score_rows[0],
        "profile": profile_rows[0] if profile_rows else {},
        "volume_history": volume_history,
    }
