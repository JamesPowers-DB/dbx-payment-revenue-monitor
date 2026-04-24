-- Bronze: Daily merchant batches
-- Pre-aggregated per (merchant, batch_date) by the payments platform.
-- hold_status flags batches that risk/retention has held for review —
-- a strong churn signal when concentrated on one merchant.

CREATE OR REFRESH STREAMING TABLE bronze.merchant_batches
COMMENT 'Raw daily merchant batches. One row per (merchant, batch_date). hold_status drives the risk team workflow.'
TBLPROPERTIES (
  'quality' = 'bronze',
  'source' = 'payments_platform'
)
AS SELECT
  batch_id,
  merchant_id,
  batch_date,
  transaction_count,
  approved_transaction_count,
  gross_amount,
  net_funded_amount,
  hold_status,
  _metadata.file_modification_time AS _ingested_at,
  _metadata.file_path              AS _source_file
FROM STREAM read_files(
  '/Volumes/${catalog}/${schema_raw}/${raw_volume}/merchant_batches',
  format => 'csv',
  header => true,
  schema  => '
    batch_id STRING,
    merchant_id STRING,
    batch_date DATE,
    transaction_count INT,
    approved_transaction_count INT,
    gross_amount DECIMAL(14,2),
    net_funded_amount DECIMAL(14,2),
    hold_status STRING
  '
);
