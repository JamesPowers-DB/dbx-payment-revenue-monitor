-- Bronze: Gateway transactions from Connected Payments (Epsilon)
-- Ingestion: Auto Loader streaming ingest of monthly CSV files.
-- Audit columns (_ingested_at, _source_file) track lineage back to the
-- originating file in the raw_data volume.

CREATE OR REFRESH STREAMING TABLE bronze.gateway_transactions
COMMENT 'Raw gateway transactions from Connected Payments. One row per authorization event. Card-present flag and auth_response_code originate here and are missing from the acquirer side.'
TBLPROPERTIES (
  'quality' = 'bronze',
  'source' = 'connected_payments_epsilon'
)
AS SELECT
  transaction_id,
  transaction_token,
  merchant_id,
  timestamp_utc,
  amount,
  card_present_flag,
  auth_response_code,
  batch_id,
  mcc_code,
  _metadata.file_modification_time AS _ingested_at,
  _metadata.file_path              AS _source_file
FROM STREAM read_files(
  '/Volumes/${catalog}/${schema_raw}/${raw_volume}/gateway_transactions',
  format => 'csv',
  header => true,
  schema  => '
    transaction_id STRING,
    transaction_token STRING,
    merchant_id STRING,
    timestamp_utc TIMESTAMP,
    amount DECIMAL(12,2),
    card_present_flag BOOLEAN,
    auth_response_code STRING,
    batch_id STRING,
    mcc_code INT
  '
);
