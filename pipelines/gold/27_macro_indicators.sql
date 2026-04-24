-- Gold: Macro indicators — pass-through from silver.
-- Kept at month × segment_detail grain. Used as a join dimension on the
-- Payments Operations / Executive Readout dashboards for "our volume vs
-- industry benchmark" overlays.

CREATE OR REFRESH MATERIALIZED VIEW gold.macro_indicators
COMMENT 'Monthly macro indicators by segment. Used as an industry-benchmark overlay for dashboards and as a forecasting exogenous input.'
TBLPROPERTIES ('quality' = 'gold')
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
  is_divergence_window
FROM silver.macro_indicators;
