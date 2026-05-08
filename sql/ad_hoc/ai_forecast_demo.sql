-- ────────────────────────────────────────────────────────────────────────────
-- AI_FORECAST() demo — ad-hoc queries for live SQL Editor walkthrough
-- ────────────────────────────────────────────────────────────────────────────

-- ============================================================================
-- Q0 · Warm the warehouse + verify the data window (don't talk through this)
-- ============================================================================
SELECT
  MIN(activity_date) AS first_day,
  MAX(activity_date) AS last_day,
  COUNT(DISTINCT merchant_id) AS active_merchants,
  ROUND(SUM(gross_volume) / 1e9, 2) AS lifetime_gross_volume_billions
FROM payments_demo.gold.daily_merchant_volume
WHERE activity_date >= add_months(current_date(), -24);


-- ============================================================================
-- Q1 · Aggregate gross volume forecast — 3-month horizon
-- ----------------------------------------------------------------------------
-- This is total processed volume, 3 months forward, with
--  a 90% confidence band. The query is 12 lines of SQL. No data scientist
--  required.
-- ============================================================================
WITH monthly AS (
  SELECT
    DATE_TRUNC('MONTH', activity_date)::DATE AS revenue_month,
    SUM(gross_volume)                         AS gross_volume
  FROM payments_demo.gold.daily_merchant_volume
  WHERE activity_date >= add_months(current_date(), -24)
  GROUP BY 1
)
SELECT
  revenue_month,
  ROUND(gross_volume_forecast, 2) AS gross_volume_forecast,
  ROUND(gross_volume_lower,    2) AS lower_90,
  ROUND(gross_volume_upper,    2) AS upper_90
FROM AI_FORECAST(
  TABLE(monthly),
  horizon                   => add_months(current_date(), 3),
  time_col                  => 'revenue_month',
  value_col                 => 'gross_volume',
  prediction_interval_width => 0.90
)
ORDER BY revenue_month;

-- ============================================================================
-- Q2 · Backtest — forecast accuracy vs actuals
-- ----------------------------------------------------------------------------
-- How accurate is it? We hold out the last three months, fit on
--  everything before, and forecast forward. Then compare to what
--  actually happened. The error column is the percentage difference
--  between forecast and actual.
-- ============================================================================
WITH train AS (
  SELECT
    DATE_TRUNC('MONTH', activity_date)::DATE AS revenue_month,
    SUM(gross_volume)                         AS gross_volume
  FROM payments_demo.gold.daily_merchant_volume
  WHERE activity_date >= add_months(current_date(), -24)
    AND activity_date <  DATE_TRUNC('MONTH', add_months(current_date(), -3))
  GROUP BY 1
),
forecast AS (
  SELECT
    revenue_month,
    gross_volume_forecast,
    gross_volume_lower,
    gross_volume_upper
  FROM AI_FORECAST(
    TABLE(train),
    horizon                   => DATE_TRUNC('MONTH', current_date()),
    time_col                  => 'revenue_month',
    value_col                 => 'gross_volume',
    prediction_interval_width => 0.90
  )
),
actuals AS (
  SELECT
    DATE_TRUNC('MONTH', activity_date)::DATE AS revenue_month,
    SUM(gross_volume)                         AS actual_volume
  FROM payments_demo.gold.daily_merchant_volume
  WHERE activity_date >= DATE_TRUNC('MONTH', add_months(current_date(), -3))
    AND activity_date <  DATE_TRUNC('MONTH', current_date())
  GROUP BY 1
)
SELECT
  f.revenue_month,
  ROUND(f.gross_volume_forecast, 2)                    AS forecast,
  ROUND(f.gross_volume_lower,    2)                    AS lower_90,
  ROUND(f.gross_volume_upper,    2)                    AS upper_90,
  ROUND(a.actual_volume,         2)                    AS actual,
  ROUND(100.0 * (a.actual_volume - f.gross_volume_forecast)
              / NULLIF(f.gross_volume_forecast, 0), 2) AS error_pct,
  CASE
    WHEN a.actual_volume BETWEEN f.gross_volume_lower AND f.gross_volume_upper
      THEN 'within_band' ELSE 'outside_band'
  END                                                  AS coverage
FROM forecast f
  LEFT JOIN actuals a USING (revenue_month)
WHERE f.revenue_month >= DATE_TRUNC('MONTH', add_months(current_date(), -3))
ORDER BY f.revenue_month;
