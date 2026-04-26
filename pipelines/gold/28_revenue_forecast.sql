-- Gold: Revenue forecast.
-- Materialized output of AI_FORECAST() over monthly aggregated revenue.
-- Separate rows for aggregate + per-segment forecasts so dashboards can
-- filter without re-invoking forecasting on every page load.
--
-- Horizon: 3 months out. Prediction interval: 90%.
-- Per-merchant variant is handled as an ad-hoc SQL Editor query for the demo;
-- materializing forecasts for all 500 merchants inflates the table without
-- adding much demo value.

CREATE OR REFRESH MATERIALIZED VIEW gold.revenue_forecast
COMMENT 'Forward-looking revenue forecast via AI_FORECAST() over monthly gross volume. Aggregate and per-segment variants.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH monthly AS (
  SELECT
    date_trunc('MONTH', v.activity_date)::DATE AS revenue_month,
    m.industry_segment,
    SUM(v.gross_volume)                        AS gross_volume,
    SUM(v.ncr_net_revenue)                     AS ncr_net_revenue
  FROM gold.daily_merchant_volume v
    JOIN silver.merchant_master m USING (merchant_id)
  GROUP BY 1, 2
),
aggregate AS (
  SELECT
    revenue_month,
    'all' AS industry_segment,
    SUM(gross_volume)    AS gross_volume,
    SUM(ncr_net_revenue) AS ncr_net_revenue
  FROM monthly
  GROUP BY revenue_month
),
history AS (
  SELECT * FROM monthly
  UNION ALL
  SELECT * FROM aggregate
),
forecast AS (
  SELECT *
  FROM AI_FORECAST(
    TABLE(history),
    horizon     => (SELECT MAX(revenue_month) + INTERVAL 3 MONTHS FROM history),
    time_col    => 'revenue_month',
    value_col   => 'gross_volume',
    group_col   => ARRAY('industry_segment'),
    prediction_interval_width => 0.90
  )
)
SELECT
  revenue_month,
  industry_segment,
  gross_volume_forecast                  AS forecast_gross_volume,
  gross_volume_lower                     AS forecast_lower_bound,
  gross_volume_upper                     AS forecast_upper_bound,
  false                                  AS is_history
FROM forecast
UNION ALL
SELECT
  revenue_month,
  industry_segment,
  gross_volume                           AS forecast_gross_volume,
  NULL                                   AS forecast_lower_bound,
  NULL                                   AS forecast_upper_bound,
  true                                   AS is_history
FROM history;
