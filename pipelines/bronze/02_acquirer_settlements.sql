-- Bronze: Acquirer clearing & settlement records (Oracle / NPP)
-- One row per approved transaction that reached settlement.
-- `transaction_token` is the key back to gateway_transactions.

CREATE OR REFRESH STREAMING TABLE bronze.acquirer_settlements
COMMENT 'Raw settlements from the acquirer side (Oracle NPP). One row per settled transaction. Joins to gateway via transaction_token.'
TBLPROPERTIES (
  'quality' = 'bronze',
  'source' = 'acquirer_npp'
)
AS SELECT
  settlement_id,
  transaction_token,
  merchant_id,
  settlement_date,
  card_network,
  gross_amount,
  interchange_fee,
  network_fee,
  net_funded_amount,
  _metadata.file_modification_time AS _ingested_at,
  _metadata.file_path              AS _source_file
FROM STREAM read_files(
  '/Volumes/${catalog}/${schema_raw}/${raw_volume}/acquirer_settlements',
  format => 'csv',
  header => true,
  schema  => '
    settlement_id STRING,
    transaction_token STRING,
    merchant_id STRING,
    settlement_date DATE,
    card_network STRING,
    gross_amount DECIMAL(12,2),
    interchange_fee DECIMAL(12,2),
    network_fee DECIMAL(12,2),
    net_funded_amount DECIMAL(12,2)
  '
);
