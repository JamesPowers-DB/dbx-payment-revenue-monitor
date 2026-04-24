-- Bronze: Macro economic indicators
-- Delivered as a Delta table in raw_data (simulating a Delta Sharing feed).
-- Pass-through to bronze with ingestion timestamp; the downstream silver
-- layer is responsible for any normalization or type adjustments.

CREATE OR REFRESH MATERIALIZED VIEW bronze.macro_indicators
COMMENT 'Industry macro indicators (retail sales, consumer spending, CPI) delivered via Delta Sharing. Used as a forecasting overlay and for industry-benchmark dashboards.'
TBLPROPERTIES (
  'quality' = 'bronze',
  'source' = 'delta_share_macro_feed'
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
  current_timestamp() AS _ingested_at,
  '${catalog}.${schema_raw}.macro_indicators' AS _source_file
FROM ${catalog}.${schema_raw}.macro_indicators;
