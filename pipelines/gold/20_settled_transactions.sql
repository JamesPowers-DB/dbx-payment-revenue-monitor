-- Gold: Unified settled transactions.
-- The Connected-Payments ↔ Acquiring join Daniel explicitly asked for on the call:
-- brings card-present flag + auth code from the gateway side together with
-- settlement amounts + fees from the acquiring side, plus full merchant context.
-- Detail grain: one row per approved + settled transaction.

CREATE OR REFRESH MATERIALIZED VIEW gold.settled_transactions
COMMENT 'Unified gateway ↔ acquiring view. One row per approved+settled transaction, enriched with merchant segment, pricing tier, and contract context. The foundational detail table for revenue analysis.'
TBLPROPERTIES ('quality' = 'gold')
AS SELECT
  g.transaction_token,
  g.transaction_id,
  g.merchant_id,
  g.timestamp_utc                        AS transaction_timestamp,
  CAST(g.timestamp_utc AS DATE)          AS transaction_date,
  s.settlement_date,
  s.card_network,
  g.card_present_flag,
  g.auth_response_code,
  g.mcc_code,
  s.gross_amount,
  s.interchange_fee,
  s.network_fee,
  s.net_funded_amount,
  s.merchant_fees_total,
  -- Demo revenue convention: NCR keeps ~40% markup on processing fees
  ROUND(s.merchant_fees_total * 0.40, 4) AS ncr_net_revenue,
  m.industry_segment,
  m.industry_segment_detail,
  m.pricing_tier,
  m.state                                AS merchant_state,
  m.city                                 AS merchant_city,
  g.batch_id
FROM silver.gateway_transactions g
  INNER JOIN silver.acquirer_settlements s
    ON g.transaction_token = s.transaction_token
  LEFT JOIN silver.merchant_master m
    ON g.merchant_id = m.merchant_id
WHERE g.is_approved = true;
