# Databricks notebook source
# MAGIC %md
# MAGIC # Attrition risk — batch inference
# MAGIC
# MAGIC Scores every currently-active merchant with the `Champion` model and writes
# MAGIC results to `payments_demo.gold.attrition_risk_scores`. The scores table
# MAGIC feeds the Retention Command Center app and the attrition dashboard.
# MAGIC
# MAGIC For each scored record we also attach up to three **rule-based risk
# MAGIC reasons** (e.g. "7-day volume dropped 24% week-over-week"). These are
# MAGIC much more interpretable for the risk/retention team than raw SHAP values
# MAGIC and directly mirror Daniel's framing on the discovery call.

# COMMAND ----------

import mlflow
import numpy as np
import pandas as pd

CATALOG = "payments_demo"
ML_SCHEMA = f"{CATALOG}.ml"
GOLD = f"{CATALOG}.gold"
MODEL_NAME = f"{ML_SCHEMA}.attrition_risk"
MODEL_URI = f"models:/{MODEL_NAME}@Champion"

mlflow.set_registry_uri("databricks-uc")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Load model + features

# COMMAND ----------

model = mlflow.sklearn.load_model(MODEL_URI)
print(f"Loaded {MODEL_URI}")

features = spark.table(f"{ML_SCHEMA}.attrition_features_infer").toPandas()
print(f"Scoring {len(features):,} active merchants")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Score + bucket

# COMMAND ----------

FEATURE_COLS = [
    "wow_change_pct", "mom_change_pct",
    "gross_volume_7d", "gross_volume_14d", "gross_volume_30d",
    "gross_volume_prior_7d", "gross_volume_prior_30d",
    "txn_count_7d", "held_batches_14d",
    "days_since_last_txn", "tenure_months", "days_to_contract_end",
    "volume_ratio_30d", "daily_hold_rate_14d",
    "industry_segment", "industry_segment_detail", "pricing_tier",
]

proba = model.predict_proba(features[FEATURE_COLS])[:, 1]
features["attrition_probability"] = proba

# Tiering aligned with the alert tiers used in gold.customer_health_metrics,
# biased slightly stricter so Daniel's team sees a tight "Critical" list.
bins   = [-np.inf, 0.25, 0.50, 0.75, np.inf]
labels = ["Low", "Medium", "High", "Critical"]
features["risk_tier"] = pd.cut(proba, bins=bins, labels=labels).astype(str)

# COMMAND ----------
# MAGIC %md
# MAGIC ## Per-record risk reasons (rule-based)

# COMMAND ----------

def risk_reasons(row: pd.Series) -> list[str]:
    reasons: list[tuple[float, str]] = []

    wow = row.get("wow_change_pct")
    if wow is not None and not pd.isna(wow) and wow <= -10:
        sev = abs(wow) / 30
        reasons.append((sev, f"7-day volume dropped {abs(wow):.0f}% week-over-week"))

    mom = row.get("mom_change_pct")
    if mom is not None and not pd.isna(mom) and mom <= -15:
        sev = abs(mom) / 40
        reasons.append((sev, f"30-day volume dropped {abs(mom):.0f}% month-over-month"))

    dsl = row.get("days_since_last_txn")
    if dsl is not None and not pd.isna(dsl) and dsl >= 3:
        sev = min(dsl, 30) / 10
        reasons.append((sev, f"No transactions in {int(dsl)} days"))

    held = row.get("held_batches_14d") or 0
    if held >= 1:
        sev = min(held, 10) / 3
        reasons.append((sev, f"{int(held)} batch{'es' if held != 1 else ''} held in the last 14 days"))

    dte = row.get("days_to_contract_end")
    if dte is not None and not pd.isna(dte) and 0 < dte <= 120:
        sev = (120 - dte) / 120
        reasons.append((sev, f"Contract ends in {int(dte)} days"))

    vr30 = row.get("volume_ratio_30d")
    if vr30 is not None and not pd.isna(vr30) and vr30 < 0.7:
        sev = (1 - vr30) * 2
        reasons.append((sev, f"30-day volume at {vr30*100:.0f}% of prior-period level"))

    # Sort by severity, return top 3 human-readable strings
    reasons.sort(key=lambda x: x[0], reverse=True)
    return [r[1] for r in reasons[:3]]

reason_lists = features.apply(risk_reasons, axis=1)
features["risk_reason_1"] = reason_lists.str[0]
features["risk_reason_2"] = reason_lists.str[1]
features["risk_reason_3"] = reason_lists.str[2]

# COMMAND ----------
# MAGIC %md
# MAGIC ## Persist to gold

# COMMAND ----------

out = features[[
    "merchant_id",
    "snapshot_date",
    "attrition_probability",
    "risk_tier",
    "wow_change_pct",
    "mom_change_pct",
    "days_since_last_txn",
    "held_batches_14d",
    "days_to_contract_end",
    "liquidated_damages_amount",
    "industry_segment",
    "industry_segment_detail",
    "merchant_state",
    "legal_name",
    "dba_name",
    "contract_end_date",
    "risk_reason_1",
    "risk_reason_2",
    "risk_reason_3",
]].rename(columns={"snapshot_date": "score_date"})

out["score_date"] = pd.to_datetime(out["score_date"]).dt.date
out["attrition_probability"] = out["attrition_probability"].round(4)

sdf = spark.createDataFrame(out)
(
    sdf.write
       .mode("overwrite")
       .option("mergeSchema", "true")
       .saveAsTable(f"{GOLD}.attrition_risk_scores")
)

spark.sql(f"""
ALTER TABLE {GOLD}.attrition_risk_scores SET TBLPROPERTIES (
  'quality' = 'gold',
  'source_model' = '{MODEL_NAME}@Champion'
)
""")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Quick validation

# COMMAND ----------

display(spark.sql(f"""
  SELECT risk_tier, COUNT(*) AS merchants,
         ROUND(AVG(attrition_probability), 3) AS avg_prob,
         ROUND(SUM(liquidated_damages_amount), 2) AS total_liq_damages_exposure
  FROM {GOLD}.attrition_risk_scores
  GROUP BY ALL
  ORDER BY avg_prob DESC
"""))

display(spark.sql(f"""
  SELECT merchant_id, legal_name, industry_segment,
         attrition_probability, risk_tier,
         risk_reason_1, risk_reason_2
  FROM {GOLD}.attrition_risk_scores
  ORDER BY attrition_probability DESC
  LIMIT 20
"""))
