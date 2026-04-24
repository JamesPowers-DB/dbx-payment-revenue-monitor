-- Silver: Macro indicators — conformed pass-through.
-- Adds a boolean flag for the divergence window so downstream analysis
-- can filter or highlight that period without rehardcoding dates.

CREATE OR REFRESH MATERIALIZED VIEW silver.macro_indicators (
  CONSTRAINT valid_date    EXPECT (indicator_date IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT valid_segment EXPECT (industry_segment IN ('discretionary','non-discretionary')),
  CONSTRAINT nonneg_index  EXPECT (retail_sales_index > 0 AND consumer_spending_index > 0 AND cpi_index > 0)
)
COMMENT 'Typed, validated macro indicators. Used as a forecasting overlay and for industry-benchmark dashboards.'
TBLPROPERTIES (
  'quality' = 'silver',
  'source' = 'delta_share_macro_feed'
)
AS
SELECT
  indicator_date,
  industry_segment,
  industry_segment_detail,
  mcc_category,
  cpi_category,
  retail_sales_index,
  consumer_spending_index,
  cpi_index,
  yoy_change_pct,
  (indicator_date BETWEEN DATE'2025-02-01' AND DATE'2025-06-30') AS is_divergence_window,
  _ingested_at
FROM bronze.macro_indicators;
