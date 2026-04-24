-- Silver: Merchant master — typed and validated. No joins here;
-- enrichment happens in gold.merchant_profile.

CREATE OR REFRESH MATERIALIZED VIEW silver.merchant_master (
  CONSTRAINT valid_merchant_id EXPECT (merchant_id IS NOT NULL)    ON VIOLATION DROP ROW,
  CONSTRAINT known_status      EXPECT (status IN ('active','closed')),
  CONSTRAINT known_segment     EXPECT (industry_segment IN ('discretionary','non-discretionary')),
  CONSTRAINT closure_logic     EXPECT ((status = 'closed' AND closure_date IS NOT NULL) OR (status = 'active' AND closure_date IS NULL))
)
COMMENT 'Conformed merchant master. Dedup by latest _ingested_at per merchant_id.'
TBLPROPERTIES (
  'quality' = 'silver',
  'source' = 'crm_merchant_master'
)
AS
WITH ranked AS (
  SELECT
    *,
    row_number() OVER (
      PARTITION BY merchant_id
      ORDER BY _ingested_at DESC
    ) AS _rn
  FROM bronze.merchant_master
)
SELECT
  merchant_id,
  legal_name,
  dba_name,
  mcc_code,
  industry_segment_detail,
  industry_segment,
  city,
  state,
  onboarding_date,
  contract_start_date,
  contract_end_date,
  exclusivity_flag,
  liquidated_damages_amount,
  pricing_tier,
  status,
  closure_date,
  _ingested_at,
  _source_file
FROM ranked
WHERE _rn = 1;
