-- Gold: Merchant batches, enriched.
-- One row per (merchant, batch_date) with merchant + contract context for
-- the risk team's daily batch-review workflow.

CREATE OR REFRESH MATERIALIZED VIEW gold.merchant_batches
COMMENT 'Daily merchant batches enriched with merchant segment, pricing tier, contract terms, and liquidated damages. Feeds the risk team dashboard.'
TBLPROPERTIES ('quality' = 'gold')
AS SELECT
  b.batch_id,
  b.merchant_id,
  b.batch_date,
  b.transaction_count,
  b.approved_transaction_count,
  b.gross_amount,
  b.net_funded_amount,
  b.hold_status,
  b.is_held,
  m.legal_name,
  m.dba_name,
  m.industry_segment,
  m.industry_segment_detail,
  m.pricing_tier,
  m.state                 AS merchant_state,
  m.contract_end_date,
  m.liquidated_damages_amount,
  datediff(m.contract_end_date, b.batch_date) AS days_to_contract_end,
  datediff(b.batch_date, m.onboarding_date)   AS days_since_onboarding
FROM silver.merchant_batches b
  LEFT JOIN silver.merchant_master m
    ON b.merchant_id = m.merchant_id;
