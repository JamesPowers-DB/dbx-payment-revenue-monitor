# Attrition risk model

Three-notebook workflow that trains and scores a merchant attrition classifier
on top of the gold layer. Registered in Unity Catalog at
`payments_demo.ml.attrition_risk` with the `Champion` alias pointing at the
latest winning model. Scores are materialized to
`payments_demo.gold.attrition_risk_scores` for consumption by the attrition
dashboard and the Retention Command Center app.

## Notebooks

| # | Notebook | Role |
|---|---|---|
| 01 | `01_feature_engineering.py` | Builds `ml.attrition_features_train` (weekly snapshots + 90-day close labels) and `ml.attrition_features_infer` (one row per active merchant, latest health snapshot). Pure Spark SQL. |
| 02 | `02_train_model.py` | Trains a logistic regression baseline and a gradient boosted classifier; logs both to MLflow; registers the GBM in UC and sets the `Champion` alias. |
| 03 | `03_batch_inference.py` | Loads `Champion`, scores every active merchant, buckets into risk tiers, attaches rule-based reasons, and writes `gold.attrition_risk_scores`. |

## Feature set (17 columns)

**Numeric (14)** — from `gold.customer_health_metrics` + derived:
`wow_change_pct`, `mom_change_pct`, `gross_volume_7d/14d/30d`,
`gross_volume_prior_7d/30d`, `txn_count_7d`, `held_batches_14d`,
`days_since_last_txn`, `tenure_months`, `days_to_contract_end`,
`volume_ratio_30d`, `daily_hold_rate_14d`.

**Categorical (3)** — `industry_segment`, `industry_segment_detail`, `pricing_tier`.

## Label

Binary: did the merchant close their account within **90 days after the
snapshot date**? Only weekly snapshots (Mondays) are used for training to limit
autocorrelation between adjacent rows.

## Run order

Standalone:

```
01_feature_engineering → 02_train_model → 03_batch_inference
```

All three are wired into the `payments-demo-attrition-scoring` job
(`jobs/attrition_scoring.yml`). For a production cadence you'd split training
onto a weekly schedule and only run feature engineering + inference daily.

## Risk tiers

| Probability | Tier |
|---|---|
| ≥ 0.75 | Critical |
| ≥ 0.50 | High |
| ≥ 0.25 | Medium |
| < 0.25 | Low |

## Rule-based reasons

Each scored record carries up to three human-readable strings
(`risk_reason_1/2/3`) generated from simple rules over the feature values —
far more interpretable for the risk/retention team than raw SHAP values and
aligned with how Daniel framed the use case on the discovery call ("7-day
volume dropped 24%…", "contract ends in 45 days…").
