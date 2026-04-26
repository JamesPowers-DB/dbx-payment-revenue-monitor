# Databricks notebook source
# MAGIC %md
# MAGIC # Attrition risk — feature engineering
# MAGIC
# MAGIC Builds two Delta tables from the gold layer:
# MAGIC
# MAGIC | Table | Grain | Purpose |
# MAGIC | --- | --- | --- |
# MAGIC | `payments_demo.ml.attrition_features_train` | (merchant, snapshot_date) | Historical training examples with a binary label: did the merchant close within 90 days of the snapshot? |
# MAGIC | `payments_demo.ml.attrition_features_infer` | (merchant) | One row per currently-active merchant with features computed from their most recent `customer_health_metrics` row. |
# MAGIC
# MAGIC Training snapshots are taken **weekly** (on Mondays) to limit autocorrelation between adjacent rows.
# MAGIC
# MAGIC All transforms are Spark SQL — this notebook is a thin driver.

# COMMAND ----------

CATALOG = "payments_demo"
GOLD = f"{CATALOG}.gold"
ML = f"{CATALOG}.ml"
LABEL_HORIZON_DAYS = 90

# COMMAND ----------
# MAGIC %md
# MAGIC ## Training feature table
# MAGIC
# MAGIC One row per (merchant, snapshot_date) on weekly cadence where snapshot_date is far enough
# MAGIC in the past that we can look 90 days forward to compute the label.

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {ML}.attrition_features_train AS
WITH weekly_snapshots AS (
  SELECT *
  FROM {GOLD}.customer_health_metrics
  WHERE dayofweek(activity_date) = 2                                    -- Mondays only
    AND activity_date <= current_date() - INTERVAL {LABEL_HORIZON_DAYS} DAY
),
labeled AS (
  SELECT
    w.merchant_id,
    w.activity_date                                    AS snapshot_date,
    -- Raw features from the health metrics view
    w.wow_change_pct,
    w.mom_change_pct,
    w.gross_volume_7d,
    w.gross_volume_14d,
    w.gross_volume_30d,
    w.gross_volume_prior_7d,
    w.gross_volume_prior_30d,
    w.txn_count_7d,
    w.held_batches_14d,
    w.days_since_last_txn,
    w.tenure_months,
    w.days_to_contract_end,
    w.industry_segment,
    w.industry_segment_detail,
    w.pricing_tier,
    -- Derived features
    CASE WHEN w.gross_volume_prior_30d > 0
         THEN w.gross_volume_30d / w.gross_volume_prior_30d END         AS volume_ratio_30d,
    CASE WHEN w.gross_volume_30d > 0
         THEN w.held_batches_14d / 14.0 END                             AS daily_hold_rate_14d,
    -- Label: closed within 90 days of snapshot. COALESCE protects against
    -- three-valued-logic edge cases producing NULL when closure_date is NULL.
    COALESCE(CAST(
      m.closure_date IS NOT NULL
      AND m.closure_date > w.activity_date
      AND m.closure_date <= DATE_ADD(w.activity_date, {LABEL_HORIZON_DAYS})
    AS INT), 0)                                                         AS label_closed_90d
  FROM weekly_snapshots w
  JOIN {GOLD}.merchant_profile m USING (merchant_id)
  WHERE
    -- Only include rows where the merchant was active at snapshot
    (m.closure_date IS NULL OR m.closure_date > w.activity_date)
    -- Need at least a month of history to have meaningful rolling windows
    AND w.tenure_months >= 1
)
SELECT * FROM labeled
""")

display(spark.sql(f"""
  SELECT
    COUNT(*)                     AS total_rows,
    SUM(label_closed_90d)        AS positive_labels,
    SUM(label_closed_90d) / COUNT(*) AS positive_rate,
    MIN(snapshot_date)           AS earliest_snapshot,
    MAX(snapshot_date)           AS latest_snapshot
  FROM {ML}.attrition_features_train
"""))

# COMMAND ----------
# MAGIC %md
# MAGIC ## Inference feature table
# MAGIC
# MAGIC Most recent health-metrics row per currently active merchant. One row per merchant.
# MAGIC This is what batch inference scores each day.

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {ML}.attrition_features_infer AS
WITH latest AS (
  SELECT *
  FROM {GOLD}.customer_health_metrics
  QUALIFY row_number() OVER (PARTITION BY merchant_id ORDER BY activity_date DESC) = 1
)
SELECT
  l.merchant_id,
  l.activity_date                                     AS snapshot_date,
  l.wow_change_pct,
  l.mom_change_pct,
  l.gross_volume_7d,
  l.gross_volume_14d,
  l.gross_volume_30d,
  l.gross_volume_prior_7d,
  l.gross_volume_prior_30d,
  l.txn_count_7d,
  l.held_batches_14d,
  l.days_since_last_txn,
  l.tenure_months,
  l.days_to_contract_end,
  l.industry_segment,
  l.industry_segment_detail,
  l.pricing_tier,
  CASE WHEN l.gross_volume_prior_30d > 0
       THEN l.gross_volume_30d / l.gross_volume_prior_30d END   AS volume_ratio_30d,
  l.held_batches_14d / 14.0                                     AS daily_hold_rate_14d,
  m.legal_name,
  m.dba_name,
  m.state AS merchant_state,
  m.contract_end_date,
  m.liquidated_damages_amount
FROM latest l
JOIN {GOLD}.merchant_profile m USING (merchant_id)
WHERE m.status = 'active'
""")

display(spark.sql(f"""
  SELECT industry_segment, COUNT(*) AS merchants
  FROM {ML}.attrition_features_infer
  GROUP BY ALL ORDER BY ALL
"""))

# COMMAND ----------
# MAGIC %md
# MAGIC ## Feature documentation
# MAGIC
# MAGIC Kept alongside the tables so downstream training + dashboards can reference a single source of truth.

# COMMAND ----------

spark.sql(f"""
ALTER TABLE {ML}.attrition_features_train SET TBLPROPERTIES (
  'quality' = 'ml',
  'purpose' = 'training',
  'label' = 'closed within 90 days of snapshot_date',
  'snapshot_cadence' = 'weekly (Mondays)'
)
""")
spark.sql(f"""
ALTER TABLE {ML}.attrition_features_infer SET TBLPROPERTIES (
  'quality' = 'ml',
  'purpose' = 'inference',
  'snapshot_cadence' = 'latest active day per merchant'
)
""")

print("Feature tables ready:")
print(f"  {ML}.attrition_features_train")
print(f"  {ML}.attrition_features_infer")
