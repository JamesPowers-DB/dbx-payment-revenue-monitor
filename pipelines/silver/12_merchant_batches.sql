-- Silver: Merchant batches — deduplicated, typed.

CREATE OR REFRESH MATERIALIZED VIEW silver.merchant_batches (
  CONSTRAINT valid_batch_id   EXPECT (batch_id IS NOT NULL)      ON VIOLATION DROP ROW,
  CONSTRAINT valid_merchant   EXPECT (merchant_id IS NOT NULL)   ON VIOLATION DROP ROW,
  CONSTRAINT known_hold       EXPECT (hold_status IN ('normal','held'))
)
COMMENT 'Deduplicated daily merchant batches. Keep-latest by _ingested_at.'
TBLPROPERTIES (
  'quality' = 'silver',
  'source' = 'payments_platform'
)
AS
WITH ranked AS (
  SELECT
    *,
    row_number() OVER (
      PARTITION BY batch_id
      ORDER BY _ingested_at DESC
    ) AS _rn
  FROM bronze.merchant_batches
)
SELECT
  batch_id,
  merchant_id,
  batch_date,
  transaction_count,
  approved_transaction_count,
  gross_amount,
  net_funded_amount,
  hold_status,
  (hold_status = 'held') AS is_held,
  _ingested_at,
  _source_file
FROM ranked
WHERE _rn = 1;
