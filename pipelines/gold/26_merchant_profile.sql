-- Gold: Merchant profile.
-- Full per-merchant picture: master fields + lifetime activity aggregates.
-- Detail grain (one row per merchant) — aggregations over lifetime are
-- per-merchant summaries, not cross-merchant reporting metrics.

CREATE OR REFRESH MATERIALIZED VIEW gold.merchant_profile
COMMENT 'One row per merchant. Master attributes plus lifetime volume, last-activity, and contract status. Primary detail table for Daniel''s customer-level drilldowns.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH lifetime AS (
  SELECT
    merchant_id,
    MIN(activity_date)        AS first_active_date,
    MAX(activity_date)        AS last_active_date,
    SUM(gross_volume)         AS lifetime_gross_volume,
    SUM(ncr_net_revenue)      AS lifetime_ncr_net_revenue,
    SUM(txn_count)            AS lifetime_txn_count,
    SUM(held_batch_count)     AS lifetime_held_batches
  FROM gold.daily_merchant_volume
  GROUP BY merchant_id
),
recent_health AS (
  SELECT
    merchant_id,
    wow_change_pct,
    mom_change_pct,
    gross_volume_30d,
    alert_tier,
    days_since_last_txn
  FROM gold.customer_health_metrics
  QUALIFY row_number() OVER (PARTITION BY merchant_id ORDER BY activity_date DESC) = 1
)
SELECT
  m.merchant_id,
  m.legal_name,
  m.dba_name,
  m.mcc_code,
  m.industry_segment,
  m.industry_segment_detail,
  m.city,
  m.state,
  m.pricing_tier,
  m.status,
  m.exclusivity_flag,
  m.onboarding_date,
  m.contract_start_date,
  m.contract_end_date,
  m.closure_date,
  m.liquidated_damages_amount,
  datediff(COALESCE(m.closure_date, current_date()), m.onboarding_date) / 30 AS tenure_months,
  datediff(m.contract_end_date, current_date()) AS days_to_contract_end,
  CASE
    WHEN m.status = 'closed' THEN 'closed'
    WHEN datediff(m.contract_end_date, current_date()) <= 90 THEN 'near_expiry'
    ELSE 'active'
  END                                         AS contract_status,
  -- Lifetime activity
  l.first_active_date,
  l.last_active_date,
  l.lifetime_gross_volume,
  l.lifetime_ncr_net_revenue,
  l.lifetime_txn_count,
  l.lifetime_held_batches,
  -- Most-recent health snapshot
  rh.wow_change_pct                           AS latest_wow_change_pct,
  rh.mom_change_pct                           AS latest_mom_change_pct,
  rh.gross_volume_30d                         AS latest_gross_volume_30d,
  rh.alert_tier                               AS latest_alert_tier,
  rh.days_since_last_txn
FROM silver.merchant_master m
  LEFT JOIN lifetime l      ON m.merchant_id = l.merchant_id
  LEFT JOIN recent_health rh ON m.merchant_id = rh.merchant_id;
