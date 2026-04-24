-- Bronze: Merchant master / contract data
-- Small JSON file, reloaded on each pipeline run.
-- Exposed as a materialized view (full refresh) rather than streaming table —
-- the small size makes incremental ingest unnecessary and simplifies SCD handling.

CREATE OR REFRESH MATERIALIZED VIEW bronze.merchant_master
COMMENT 'Raw merchant master: accounts, contracts, segment, liquidated damages, status. Reloaded each run from merchants.json in the raw volume.'
TBLPROPERTIES (
  'quality' = 'bronze',
  'source' = 'crm_merchant_master'
)
AS SELECT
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
  _metadata.file_modification_time AS _ingested_at,
  _metadata.file_path              AS _source_file
FROM read_files(
  '/Volumes/${catalog}/${schema_raw}/${raw_volume}/merchant_master',
  format => 'json',
  multiLine => true,
  schema  => '
    merchant_id STRING,
    legal_name STRING,
    dba_name STRING,
    mcc_code INT,
    industry_segment_detail STRING,
    industry_segment STRING,
    city STRING,
    state STRING,
    onboarding_date DATE,
    contract_start_date DATE,
    contract_end_date DATE,
    exclusivity_flag BOOLEAN,
    liquidated_damages_amount DECIMAL(12,2),
    pricing_tier STRING,
    status STRING,
    closure_date DATE
  '
);
