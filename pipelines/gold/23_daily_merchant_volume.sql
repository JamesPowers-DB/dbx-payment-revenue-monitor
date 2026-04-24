-- Gold: Daily merchant volume.
-- One row per (merchant, activity_date). Atom for all time-series metrics
-- downstream (health metrics, forecasts, anomaly detection).
-- Combines settled transactions (for revenue) with batch stats (hold flag).

CREATE OR REFRESH MATERIALIZED VIEW gold.daily_merchant_volume
COMMENT 'Per-merchant per-day rollup of settled transactions and batch metadata. The grain every downstream time-series metric is computed from.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH daily_txn AS (
  SELECT
    merchant_id,
    transaction_date                         AS activity_date,
    COUNT(*)                                 AS txn_count,
    SUM(gross_amount)                        AS gross_volume,
    SUM(net_funded_amount)                   AS net_funded,
    SUM(interchange_fee)                     AS interchange_total,
    SUM(network_fee)                         AS network_total,
    SUM(merchant_fees_total)                 AS merchant_fees_total,
    SUM(ncr_net_revenue)                     AS ncr_net_revenue,
    AVG(gross_amount)                        AS avg_ticket,
    SUM(CASE WHEN card_present_flag THEN 1 ELSE 0 END) AS card_present_count,
    SUM(CASE WHEN NOT card_present_flag THEN 1 ELSE 0 END) AS card_not_present_count
  FROM gold.settled_transactions
  GROUP BY merchant_id, transaction_date
),
daily_batches AS (
  SELECT
    merchant_id,
    batch_date                               AS activity_date,
    MAX(is_held::int)                        AS any_batch_held,
    SUM(CASE WHEN is_held THEN 1 ELSE 0 END) AS held_batch_count,
    SUM(transaction_count)                   AS attempt_count,
    SUM(approved_transaction_count)          AS approved_count
  FROM silver.merchant_batches
  GROUP BY merchant_id, batch_date
)
SELECT
  COALESCE(t.merchant_id, b.merchant_id)   AS merchant_id,
  COALESCE(t.activity_date, b.activity_date) AS activity_date,
  COALESCE(t.txn_count, 0)                 AS txn_count,
  COALESCE(t.gross_volume, 0)              AS gross_volume,
  COALESCE(t.net_funded, 0)                AS net_funded,
  COALESCE(t.interchange_total, 0)         AS interchange_total,
  COALESCE(t.network_total, 0)             AS network_total,
  COALESCE(t.merchant_fees_total, 0)       AS merchant_fees_total,
  COALESCE(t.ncr_net_revenue, 0)           AS ncr_net_revenue,
  t.avg_ticket,
  COALESCE(t.card_present_count, 0)        AS card_present_count,
  COALESCE(t.card_not_present_count, 0)    AS card_not_present_count,
  COALESCE(b.attempt_count, 0)             AS attempt_count,
  COALESCE(b.approved_count, 0)            AS approved_count,
  COALESCE(b.held_batch_count, 0)          AS held_batch_count,
  (COALESCE(b.any_batch_held, 0) = 1)      AS any_batch_held
FROM daily_txn t
  FULL OUTER JOIN daily_batches b
    ON t.merchant_id = b.merchant_id
   AND t.activity_date = b.activity_date;
