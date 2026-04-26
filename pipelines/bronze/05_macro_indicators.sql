-- Bronze: Macro economic indicators
-- Auto Loader streaming ingest of monthly macro CSV(s) from the raw_data volume.
-- Audit columns track lineage back to the originating file.

CREATE OR REFRESH STREAMING TABLE bronze.macro_indicators
COMMENT 'Industry macro indicators (retail sales, consumer spending, CPI). Used as a forecasting overlay and for industry-benchmark dashboards.'
TBLPROPERTIES (
  'quality' = 'bronze',
  'source' = 'macro_feed'
)
AS SELECT
  indicator_date,
  industry_segment,
  industry_segment_detail,
  mcc_category,
  cpi_category,
  retail_sales_index,
  consumer_spending_index,
  cpi_index,
  yoy_change_pct,
  _metadata.file_modification_time AS _ingested_at,
  _metadata.file_path              AS _source_file
FROM STREAM read_files(
  '/Volumes/${catalog}/${schema_raw}/${raw_volume}/macro_indicators',
  format => 'csv',
  header => true,
  schema  => '
    indicator_date DATE,
    industry_segment STRING,
    industry_segment_detail STRING,
    mcc_category STRING,
    cpi_category STRING,
    retail_sales_index DECIMAL(10,4),
    consumer_spending_index DECIMAL(10,4),
    cpi_index DECIMAL(10,4),
    yoy_change_pct DECIMAL(10,4)
  '
);
