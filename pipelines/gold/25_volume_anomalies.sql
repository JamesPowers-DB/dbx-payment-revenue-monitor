-- Gold: Volume anomalies.
-- Filtered slice of customer_health_metrics — one row per (merchant, date) that
-- triggered either Daniel's `monitor` or `hold_batches` alert tier. Used as the
-- primary feed for the Retention Command Center app.

CREATE OR REFRESH MATERIALIZED VIEW gold.volume_anomalies
COMMENT 'Rows where rolling volume dropped past Daniel''s 10% / 20% thresholds. One row per triggered (merchant, activity_date).'
TBLPROPERTIES ('quality' = 'gold')
AS SELECT
  h.merchant_id,
  h.activity_date,
  h.alert_tier,
  h.wow_change_pct,
  h.gross_volume_7d,
  h.gross_volume_prior_7d,
  h.gross_volume_30d,
  h.gross_volume_prior_30d,
  h.mom_change_pct,
  h.days_since_last_txn,
  h.held_batches_14d,
  -- Denormalized merchant context for quick dashboard / app consumption
  h.industry_segment,
  h.industry_segment_detail,
  h.merchant_state,
  h.contract_end_date,
  h.days_to_contract_end,
  h.liquidated_damages_amount,
  m.legal_name,
  m.dba_name,
  m.pricing_tier
FROM gold.customer_health_metrics h
  LEFT JOIN silver.merchant_master m
    ON h.merchant_id = m.merchant_id
WHERE h.alert_tier IN ('monitor', 'hold_batches');
