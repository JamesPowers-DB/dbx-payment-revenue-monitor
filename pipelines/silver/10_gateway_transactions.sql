-- Silver: Gateway transactions — deduplicated, typed, with derived approval flag.
-- Per-source cleanup only; no cross-source joins (those live in gold).
-- EXPECTs enforce baseline quality and will surface issues in the pipeline UI.

CREATE OR REFRESH MATERIALIZED VIEW silver.gateway_transactions (
  CONSTRAINT valid_transaction_id  EXPECT (transaction_id IS NOT NULL)    ON VIOLATION DROP ROW,
  CONSTRAINT valid_token           EXPECT (transaction_token IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT valid_merchant        EXPECT (merchant_id IS NOT NULL)       ON VIOLATION DROP ROW,
  CONSTRAINT positive_amount       EXPECT (amount > 0),
  CONSTRAINT known_auth_code       EXPECT (auth_response_code RLIKE '^[0-9]{2}$')
)
COMMENT 'Deduplicated gateway transactions with derived approval flag. Keep-latest by _ingested_at.'
TBLPROPERTIES (
  'quality' = 'silver',
  'source' = 'connected_payments_epsilon'
)
AS
WITH ranked AS (
  SELECT
    *,
    row_number() OVER (
      PARTITION BY transaction_id
      ORDER BY _ingested_at DESC
    ) AS _rn
  FROM bronze.gateway_transactions
)
SELECT
  transaction_id,
  transaction_token,
  merchant_id,
  timestamp_utc,
  amount,
  card_present_flag,
  auth_response_code,
  (auth_response_code = '00') AS is_approved,
  CASE WHEN auth_response_code = '00' THEN amount ELSE CAST(0 AS DECIMAL(12,2)) END AS approved_amount,
  batch_id,
  mcc_code,
  _ingested_at,
  _source_file
FROM ranked
WHERE _rn = 1;
