-- Gold: Transaction attempts (every gateway authorization, approved or declined).
-- Drives auth-approval-rate analysis and decline-reason breakdowns.
-- Detail grain: one row per authorization attempt.

CREATE OR REFRESH MATERIALIZED VIEW gold.transaction_attempts
COMMENT 'All gateway authorization attempts, enriched with merchant context. Drives auth approval and decline-reason analytics.'
TBLPROPERTIES ('quality' = 'gold')
AS SELECT
  g.transaction_id,
  g.transaction_token,
  g.merchant_id,
  g.timestamp_utc                    AS attempt_timestamp,
  CAST(g.timestamp_utc AS DATE)      AS attempt_date,
  g.amount,
  g.is_approved,
  g.card_present_flag,
  g.auth_response_code,
  CASE g.auth_response_code
    WHEN '00' THEN 'approved'
    WHEN '05' THEN 'do_not_honor'
    WHEN '14' THEN 'invalid_card'
    WHEN '41' THEN 'lost_card'
    WHEN '51' THEN 'insufficient_funds'
    WHEN '54' THEN 'expired_card'
    WHEN '57' THEN 'not_permitted'
    ELSE 'other'
  END                                AS auth_response_label,
  g.mcc_code,
  m.industry_segment,
  m.industry_segment_detail,
  m.pricing_tier,
  m.state                            AS merchant_state,
  g.batch_id
FROM silver.gateway_transactions g
  LEFT JOIN silver.merchant_master m
    ON g.merchant_id = m.merchant_id;
