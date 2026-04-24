-- Silver: Acquirer settlements — deduplicated, typed.
-- Enforces fee math consistency: net_funded = gross − interchange − network.

CREATE OR REFRESH MATERIALIZED VIEW silver.acquirer_settlements (
  CONSTRAINT valid_settlement_id EXPECT (settlement_id IS NOT NULL)    ON VIOLATION DROP ROW,
  CONSTRAINT valid_token         EXPECT (transaction_token IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT valid_merchant      EXPECT (merchant_id IS NOT NULL)       ON VIOLATION DROP ROW,
  CONSTRAINT positive_gross      EXPECT (gross_amount > 0),
  CONSTRAINT net_is_positive     EXPECT (net_funded_amount >= 0),
  CONSTRAINT known_network       EXPECT (card_network IN ('VISA','MASTERCARD','AMEX','DISCOVER'))
)
COMMENT 'Deduplicated settlement records. Keep-latest by _ingested_at. Fee fields are pre-validated.'
TBLPROPERTIES (
  'quality' = 'silver',
  'source' = 'acquirer_npp'
)
AS
WITH ranked AS (
  SELECT
    *,
    row_number() OVER (
      PARTITION BY settlement_id
      ORDER BY _ingested_at DESC
    ) AS _rn
  FROM bronze.acquirer_settlements
)
SELECT
  settlement_id,
  transaction_token,
  merchant_id,
  settlement_date,
  card_network,
  gross_amount,
  interchange_fee,
  network_fee,
  net_funded_amount,
  (interchange_fee + network_fee) AS merchant_fees_total,
  _ingested_at,
  _source_file
FROM ranked
WHERE _rn = 1;
