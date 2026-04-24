-- Gold: Customer health metrics.
-- Per (merchant, activity_date) with rolling 7/14/30-day context computed via
-- window functions. Still detail grain — each row decorates a single day with
-- its lookback; aggregation happens in metric views on top of this.
--
-- Alert thresholds come straight from Daniel's ask on the call:
--   WoW decline ≥ 10% → `monitor`
--   WoW decline ≥ 20% → `hold_batches`

CREATE OR REFRESH MATERIALIZED VIEW gold.customer_health_metrics
COMMENT 'Per-merchant per-day rolling-window metrics. Drives the attrition dashboard, the volume-anomalies view, and the ML model feature set.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH dense AS (
  -- Expand to one row per merchant per day over the history window so that
  -- rolling windows don't skip days with zero activity.
  SELECT
    m.merchant_id,
    d.activity_date,
    COALESCE(v.gross_volume, 0)       AS gross_volume,
    COALESCE(v.txn_count, 0)          AS txn_count,
    COALESCE(v.held_batch_count, 0)   AS held_batch_count,
    COALESCE(v.any_batch_held, false) AS any_batch_held,
    v.ncr_net_revenue
  FROM silver.merchant_master m
    CROSS JOIN (
      SELECT explode(sequence(
        (SELECT min(activity_date) FROM gold.daily_merchant_volume),
        (SELECT max(activity_date) FROM gold.daily_merchant_volume),
        INTERVAL 1 DAY
      )) AS activity_date
    ) d
    LEFT JOIN gold.daily_merchant_volume v
      ON v.merchant_id = m.merchant_id
     AND v.activity_date = d.activity_date
  WHERE (m.closure_date IS NULL OR d.activity_date <= m.closure_date)
    AND d.activity_date >= m.onboarding_date
),
windowed AS (
  SELECT
    merchant_id,
    activity_date,
    gross_volume,
    txn_count,
    held_batch_count,
    any_batch_held,
    -- Trailing 7 / 14 / 30 day sums (inclusive of current day)
    SUM(gross_volume) OVER w7   AS gross_volume_7d,
    SUM(gross_volume) OVER w14  AS gross_volume_14d,
    SUM(gross_volume) OVER w30  AS gross_volume_30d,
    SUM(txn_count) OVER w7      AS txn_count_7d,
    SUM(held_batch_count) OVER w14 AS held_batches_14d,
    -- Prior period sums for change %
    SUM(gross_volume) OVER w7_prior  AS gross_volume_prior_7d,
    SUM(gross_volume) OVER w30_prior AS gross_volume_prior_30d,
    -- Days since last txn / batch
    MAX(CASE WHEN txn_count > 0 THEN activity_date END)
      OVER (PARTITION BY merchant_id ORDER BY activity_date
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS last_activity_date
  FROM dense
  WINDOW
    w7       AS (PARTITION BY merchant_id ORDER BY activity_date
                 ROWS BETWEEN 6 PRECEDING AND CURRENT ROW),
    w14      AS (PARTITION BY merchant_id ORDER BY activity_date
                 ROWS BETWEEN 13 PRECEDING AND CURRENT ROW),
    w30      AS (PARTITION BY merchant_id ORDER BY activity_date
                 ROWS BETWEEN 29 PRECEDING AND CURRENT ROW),
    w7_prior AS (PARTITION BY merchant_id ORDER BY activity_date
                 ROWS BETWEEN 13 PRECEDING AND 7 PRECEDING),
    w30_prior AS (PARTITION BY merchant_id ORDER BY activity_date
                  ROWS BETWEEN 59 PRECEDING AND 30 PRECEDING)
),
with_pct AS (
  SELECT
    w.*,
    CASE WHEN gross_volume_prior_7d  > 0
         THEN (gross_volume_7d  / gross_volume_prior_7d  - 1) * 100 END AS wow_change_pct,
    CASE WHEN gross_volume_prior_30d > 0
         THEN (gross_volume_30d / gross_volume_prior_30d - 1) * 100 END AS mom_change_pct,
    datediff(activity_date, last_activity_date) AS days_since_last_txn
  FROM windowed w
)
SELECT
  h.merchant_id,
  h.activity_date,
  h.gross_volume,
  h.txn_count,
  h.any_batch_held,
  h.gross_volume_7d,
  h.gross_volume_prior_7d,
  h.wow_change_pct,
  h.gross_volume_14d,
  h.gross_volume_30d,
  h.gross_volume_prior_30d,
  h.mom_change_pct,
  h.txn_count_7d,
  h.held_batches_14d,
  h.days_since_last_txn,
  -- Enrichment from master for dashboard context
  m.industry_segment,
  m.industry_segment_detail,
  m.pricing_tier,
  m.state                              AS merchant_state,
  m.onboarding_date,
  m.contract_end_date,
  m.liquidated_damages_amount,
  datediff(h.activity_date, m.onboarding_date)     AS tenure_days,
  datediff(h.activity_date, m.onboarding_date) / 30 AS tenure_months,
  datediff(m.contract_end_date, h.activity_date)    AS days_to_contract_end,
  -- Alert tiering — Daniel's thresholds
  CASE
    WHEN h.wow_change_pct <= -20 THEN 'hold_batches'
    WHEN h.wow_change_pct <= -10 THEN 'monitor'
    ELSE 'ok'
  END                                   AS alert_tier
FROM with_pct h
  LEFT JOIN silver.merchant_master m
    ON h.merchant_id = m.merchant_id;
