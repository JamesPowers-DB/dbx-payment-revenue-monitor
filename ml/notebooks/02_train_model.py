# Databricks notebook source
# MAGIC %md
# MAGIC # Attrition risk — training
# MAGIC
# MAGIC Trains two models on `payments_demo.ml.attrition_features_train`:
# MAGIC
# MAGIC 1. **Logistic regression** — simple baseline for interpretability.
# MAGIC 2. **Gradient boosted classifier** — better-performing model we promote to Champion.
# MAGIC
# MAGIC Both are logged to MLflow; the winner is registered in the Unity Catalog
# MAGIC model registry at `payments_demo.ml.attrition_risk` with the `Champion` alias.
# MAGIC
# MAGIC Time-based split (80/20 by `snapshot_date`) to reflect the production inference
# MAGIC pattern — train on older snapshots, evaluate on newer ones.

# COMMAND ----------

import mlflow
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

CATALOG = "payments_demo"
ML_SCHEMA = f"{CATALOG}.ml"
MODEL_NAME = f"{ML_SCHEMA}.attrition_risk"

# Anchor the experiment under the running user's home folder so it works in any
# workspace without requiring a pre-created /Shared/payments_demo/ directory.
_current_user = spark.sql("SELECT current_user()").collect()[0][0]
EXPERIMENT_NAME = f"/Users/{_current_user}/demos/payments_demo/models/attrition_risk"

mlflow.set_registry_uri("databricks-uc")
mlflow.set_experiment(EXPERIMENT_NAME)

NUMERIC_FEATURES = [
    "wow_change_pct",
    "mom_change_pct",
    "gross_volume_7d",
    "gross_volume_14d",
    "gross_volume_30d",
    "gross_volume_prior_7d",
    "gross_volume_prior_30d",
    "txn_count_7d",
    "held_batches_14d",
    "days_since_last_txn",
    "tenure_months",
    "days_to_contract_end",
    "volume_ratio_30d",
    "daily_hold_rate_14d",
]
CATEGORICAL_FEATURES = [
    "industry_segment",
    "industry_segment_detail",
    "pricing_tier",
]
FEATURE_COLS = NUMERIC_FEATURES + CATEGORICAL_FEATURES
LABEL_COL = "label_closed_90d"

# COMMAND ----------
# MAGIC %md
# MAGIC ## Load + split

# COMMAND ----------

df = spark.table(f"{ML_SCHEMA}.attrition_features_train").toPandas()
print(f"Rows loaded: {len(df):,}")

# Spark DECIMAL → pandas object (Decimal); MLflow JSON-serialization of the
# input_example chokes on those. Cast numeric features to float up front.
for col in NUMERIC_FEATURES:
    df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

# Drop rows with a missing label — features can be imputed by the pipeline,
# but a NaN target breaks any classifier.
n_pre = len(df)
df = df.dropna(subset=[LABEL_COL]).copy()
df[LABEL_COL] = df[LABEL_COL].astype(int)
n_dropped = n_pre - len(df)
if n_dropped:
    print(f"Dropped {n_dropped:,} rows with NaN {LABEL_COL}")
print(f"Rows after clean: {len(df):,}   positive rate: {df[LABEL_COL].mean():.4f}")

# Time-based split
df = df.sort_values("snapshot_date").reset_index(drop=True)
cutoff = df["snapshot_date"].quantile(0.80)
train = df[df["snapshot_date"] <= cutoff]
test = df[df["snapshot_date"] > cutoff]
print(f"Train: {len(train):,}  (cutoff ≤ {cutoff})")
print(f"Test:  {len(test):,}")
print(f"Train positive rate: {train[LABEL_COL].mean():.4f}")
print(f"Test  positive rate: {test[LABEL_COL].mean():.4f}")

X_train, y_train = train[FEATURE_COLS], train[LABEL_COL]
X_test, y_test = test[FEATURE_COLS], test[LABEL_COL]

# COMMAND ----------
# MAGIC %md
# MAGIC ## Preprocessing pipeline (shared by both models)

# COMMAND ----------

def make_preprocessor() -> ColumnTransformer:
    numeric = Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
    ])
    categorical = Pipeline([
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    return ColumnTransformer([
        ("num", numeric, NUMERIC_FEATURES),
        ("cat", categorical, CATEGORICAL_FEATURES),
    ])


def evaluate(pipe, X, y, label: str) -> dict:
    proba = pipe.predict_proba(X)[:, 1]
    pred = (proba >= 0.5).astype(int)
    prec, rec, f1, _ = precision_recall_fscore_support(
        y, pred, average="binary", zero_division=0
    )
    metrics = {
        f"{label}_auc": float(roc_auc_score(y, proba)),
        f"{label}_avg_precision": float(average_precision_score(y, proba)),
        f"{label}_brier": float(brier_score_loss(y, proba)),
        f"{label}_proba_p10": float(np.quantile(proba, 0.10)),
        f"{label}_proba_p50": float(np.quantile(proba, 0.50)),
        f"{label}_proba_p90": float(np.quantile(proba, 0.90)),
        f"{label}_share_extreme": float(((proba < 0.05) | (proba > 0.95)).mean()),
        f"{label}_precision_0.5": float(prec),
        f"{label}_recall_0.5": float(rec),
        f"{label}_f1_0.5": float(f1),
    }
    for thr in (0.25, 0.5, 0.75):
        thr_pred = (proba >= thr).astype(int)
        p, r, _, _ = precision_recall_fscore_support(
            y, thr_pred, average="binary", zero_division=0
        )
        metrics[f"{label}_precision_{thr}"] = float(p)
        metrics[f"{label}_recall_{thr}"] = float(r)
    return metrics

# COMMAND ----------
# MAGIC %md
# MAGIC ## Baseline — logistic regression

# COMMAND ----------

with mlflow.start_run(run_name="attrition_logreg_baseline") as run:
    pipe = Pipeline([
        ("pre", make_preprocessor()),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])
    pipe.fit(X_train, y_train)

    metrics = {**evaluate(pipe, X_train, y_train, "train"),
               **evaluate(pipe, X_test,  y_test,  "test")}
    mlflow.log_params({
        "model": "logistic_regression",
        "class_weight": "balanced",
        "numeric_features": len(NUMERIC_FEATURES),
        "categorical_features": len(CATEGORICAL_FEATURES),
        "n_train": len(X_train),
        "n_test": len(X_test),
    })
    mlflow.log_metrics(metrics)
    sig = infer_signature(X_train, pipe.predict_proba(X_train))
    mlflow.sklearn.log_model(pipe, artifact_path="model", signature=sig,
                             input_example=X_train.head(3))
    logreg_test_auc = metrics["test_auc"]
    logreg_run_id = run.info.run_id

print(f"Logistic test AUC: {logreg_test_auc:.4f}")

# COMMAND ----------
# MAGIC %md
# MAGIC ## Gradient boosted classifier — class-weighted, uncalibrated
# MAGIC
# MAGIC Iteration history on this notebook:
# MAGIC
# MAGIC 1. **Vanilla GBM (200 trees, depth 4)** — produced bimodal probability
# MAGIC    distribution pinned at 0/1. Polarized strip plot.
# MAGIC 2. **GBM + isotonic calibration (cv=3)** — broke the 0/1 pinning but
# MAGIC    introduced step-function plateaus (cohorts of merchants stacked at
# MAGIC    identical calibrated values, e.g. 18 at exactly 0.76).
# MAGIC 3. **GBM + sigmoid calibration (cv=3)** — smooth distribution with good
# MAGIC    middle-population variability, but capped the high-risk tail at ~0.53
# MAGIC    because even the highest-signal merchants only close at ~50% within
# MAGIC    90 days, and Platt scaling can't map past empirical closure rates.
# MAGIC 4. **Current: class-weighted GBM, no calibration.** Mild positive-class
# MAGIC    upweighting (5×, not full balanced ~19×) makes the model more
# MAGIC    confident on positives, so raw probabilities span ~0–0.95 with a
# MAGIC    visible high-risk tail. We pay for this by giving up strict
# MAGIC    calibration (a 0.8 score doesn't literally mean 80% closure rate),
# MAGIC    but in practice the score is still monotonic with closure
# MAGIC    likelihood — useful for ranking and tier-based action workflows.
# MAGIC
# MAGIC Capacity stays at n_estimators=120, max_depth=3, learning_rate=0.05 —
# MAGIC enough signal, regularized enough that the middle of the distribution
# MAGIC stays smooth.

# COMMAND ----------

# Mild positive-class upweighting. Full "balanced" (~19× with 5% positive
# rate) overfits to positives and pushes everyone toward the high end.
# 5× expands the tail without flattening the middle.
SAMPLE_WEIGHT = {0: 1.0, 1: 5.0}

with mlflow.start_run(run_name="attrition_gbm_weighted") as run:
    sample_weights = compute_sample_weight(SAMPLE_WEIGHT, y_train)

    pipe = Pipeline([
        ("pre", make_preprocessor()),
        ("clf", GradientBoostingClassifier(
            n_estimators=120,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.9,
            random_state=42,
        )),
    ])
    pipe.fit(X_train, y_train, clf__sample_weight=sample_weights)

    metrics = {**evaluate(pipe, X_train, y_train, "train"),
               **evaluate(pipe, X_test,  y_test,  "test")}

    # Feature importance from the fitted tree ensemble
    feature_names_out = pipe.named_steps["pre"].get_feature_names_out().tolist()
    importances = pipe.named_steps["clf"].feature_importances_
    fi = pd.DataFrame({"feature": feature_names_out, "importance": importances}) \
           .sort_values("importance", ascending=False) \
           .reset_index(drop=True)
    mlflow.log_table(fi, "feature_importance.json")

    mlflow.log_params({
        "model": "gradient_boosting_weighted",
        "n_estimators": 120,
        "max_depth": 3,
        "learning_rate": 0.05,
        "subsample": 0.9,
        "sample_weight_neg": SAMPLE_WEIGHT[0],
        "sample_weight_pos": SAMPLE_WEIGHT[1],
        "calibration": "none",
        "n_train": len(X_train),
        "n_test": len(X_test),
    })
    mlflow.log_metrics(metrics)

    sig = infer_signature(X_train, pipe.predict_proba(X_train))
    model_info = mlflow.sklearn.log_model(
        pipe,
        artifact_path="model",
        signature=sig,
        input_example=X_train.head(3),
        registered_model_name=MODEL_NAME,
    )
    gbm_test_auc = metrics["test_auc"]
    gbm_run_id = run.info.run_id

print(f"GBM test AUC:       {gbm_test_auc:.4f}")
print(f"Registered as:      {MODEL_NAME} v{model_info.registered_model_version}")

display(fi.head(10))

# COMMAND ----------
# MAGIC %md
# MAGIC ## Promote winner to `Champion` alias

# COMMAND ----------

from mlflow import MlflowClient

client = MlflowClient()
version = model_info.registered_model_version
client.set_registered_model_alias(
    name=MODEL_NAME,
    alias="Champion",
    version=version,
)
# Also annotate the version so reviewers can see which run produced it
client.update_model_version(
    name=MODEL_NAME,
    version=version,
    description=(
        f"Class-weighted gradient boosted attrition classifier (5x positive). "
        f"Test AUC {gbm_test_auc:.4f}. "
        f"Trained on {len(X_train):,} weekly snapshots with a 90-day label horizon. "
        f"Uncalibrated — probabilities are model-native; high-risk tail extends "
        f"to ~0.95 with smooth middle-of-population variability. "
        f"Use for ranking + tier-based actions; not strictly interpretable as "
        f"empirical closure rate."
    ),
)

print(f"Champion: {MODEL_NAME} v{version}  (test AUC {gbm_test_auc:.4f})")
