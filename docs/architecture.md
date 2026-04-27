# Architecture — NCR Voyix Payments demo

End-to-end view of every component in this repo and how they connect.
Read this if you're picking the project up cold or fielding architecture
questions during the demo.

## One-page diagram

```mermaid
flowchart LR
    %% ────────────────────────────────────────────────────────────────
    %% Sources (synthetic for the demo; real shape in NCR's environment)
    %% ────────────────────────────────────────────────────────────────
    subgraph S[Source data]
        direction TB
        S1[gateway_transactions.csv<br/>25 monthly files · 16.4M rows]
        S2[settlements.csv<br/>15.7M rows · T+1 pairing]
        S3[merchant_batches.csv<br/>337k batches · 127 held]
        S4[merchant_master.json<br/>500 merchants · 9 archetypes]
        S5[macro_indicators.csv<br/>24 months × 7 segments]
    end

    %% ────────────────────────────────────────────────────────────────
    %% Lakeflow pipeline — bronze → silver → gold
    %% ────────────────────────────────────────────────────────────────
    subgraph P[Lakeflow Pipeline · serverless · pure Spark SQL]
        direction TB
        B[bronze · 5 streaming tables<br/>Auto Loader · _ingested_at audit]
        SI[silver · 5 cleaned + typed<br/>EXPECT constraints · dedup]
        G[gold · 9 business tables<br/>settled_transactions · merchant_profile<br/>customer_health_metrics · revenue_forecast]
    end

    %% ────────────────────────────────────────────────────────────────
    %% Semantic layer
    %% ────────────────────────────────────────────────────────────────
    subgraph M[Metric views · semantic layer]
        direction TB
        MV1[mv_payments_core]
        MV2[mv_payments_auth]
        MV3[mv_customer_lifecycle]
        MV4[mv_risk_operational]
        MV5[mv_daily_volume]
    end

    %% ────────────────────────────────────────────────────────────────
    %% ML — trained + scored daily
    %% ────────────────────────────────────────────────────────────────
    subgraph ML[ML · attrition risk]
        direction TB
        F[ml.attrition_features_train<br/>weekly Monday snapshots]
        I[ml.attrition_features_infer<br/>latest per active merchant]
        REG[(payments_demo.ml.attrition_risk<br/>UC registry · @Champion alias)]
        SCORE[gold.attrition_risk_scores<br/>per-merchant probability + 3 reasons]
    end

    %% ────────────────────────────────────────────────────────────────
    %% Consumption surfaces
    %% ────────────────────────────────────────────────────────────────
    subgraph C[Consumption]
        direction TB
        D[Lakeview dashboard<br/>Revenue & Action Center]
        N[Genie space<br/>NCR Voyix · Payments Analytics]
        AR[Retention Command Center<br/>FastAPI + React]
        AF[Revenue Forecast Explorer<br/>FastAPI + React]
    end

    %% ────────────────────────────────────────────────────────────────
    %% Orchestration
    %% ────────────────────────────────────────────────────────────────
    subgraph O[Orchestration · Lakeflow Jobs]
        J1[attrition_scoring · daily 06:30 ET<br/>features → train → batch_inference]
    end

    %% Edges — data flow
    S1 --> B
    S2 --> B
    S3 --> B
    S4 --> B
    S5 --> B
    B --> SI
    SI --> G

    G --> MV1
    G --> MV2
    G --> MV3
    G --> MV4
    G --> MV5

    G --> F
    G --> I
    F --> REG
    REG --> SCORE
    I --> SCORE
    SCORE --> G

    MV1 & MV2 & MV3 & MV4 & MV5 --> D
    MV1 & MV2 & MV3 & MV4 & MV5 --> N
    G --> N
    G --> AR
    G --> AF
    SCORE --> AR

    %% Orchestration triggers
    O -.-> ML

    %% Styling
    classDef source fill:#0f172a,stroke:#475569,color:#cbd5e1
    classDef pipe fill:#1e293b,stroke:#334155,color:#e2e8f0
    classDef sem fill:#15302a,stroke:#16a34a,color:#bbf7d0
    classDef ml fill:#3a1d2e,stroke:#be185d,color:#fbcfe8
    classDef con fill:#3b2a0f,stroke:#ca8a04,color:#fde68a
    classDef orc fill:#1c2a3a,stroke:#3b82f6,color:#bfdbfe

    class S1,S2,S3,S4,S5 source
    class B,SI,G pipe
    class MV1,MV2,MV3,MV4,MV5 sem
    class F,I,REG,SCORE ml
    class D,N,AR,AF con
    class J1 orc
```

## Layer-by-layer breakdown

### 1. Source data
Synthetic for the demo, sized to feel real. Generators in
`data/generators/` produce CSV/JSON drops; `data/upload_seed.sh` pushes
them into the UC volume `payments_demo.raw_data.files`.

The shapes intentionally mirror what NCR Voyix would land:
- **Gateway transactions** = Connected Payments side. Auth-grain, with
  card-present flag and ISO-8583 response codes.
- **Settlements** = Acquiring side. One row per settled transaction, T+1
  business-day relative to the gateway record.
- **Batches** = settlement batches with hold flags. The risk-team workflow.
- **Merchant master** = onboarding records, contract terms, segment.
- **Macro indicators** = retail sales / consumer spending / CPI by segment.

### 2. Bronze (`pipelines/bronze/`)
Auto-loader streaming tables. One file per source. Each table has audit
columns (`_ingested_at`, `_source_file`) and is the first place the data
is queryable. No transformations beyond schema inference.

### 3. Silver (`pipelines/silver/`)
Per-source cleaning. Dedup, type coercion, derived flags
(`is_approved`, `is_held`, `is_divergence_window`). `EXPECT` constraints
quarantine bad rows. **No cross-source joins yet** — silver is still
per-source, just clean.

### 4. Gold (`pipelines/gold/`)
The business-ready layer. This is what dashboards/apps/Genie consume.
Notable tables:
- `settled_transactions` — the Connected Payments ↔ Acquiring join
  Daniel asked for. Auth + settlement, one row per settled transaction.
- `customer_health_metrics` — per-merchant per-day rolling 7/14/30-day
  context with `wow_change_pct`, `mom_change_pct`, and the `alert_tier`
  (ok/monitor/hold_batches) tied to Daniel's 10%/20% thresholds.
- `merchant_profile` — one row per merchant. Lifetime aggregates +
  latest health snapshot.
- `attrition_risk_scores` — written by the ML batch job (not by the
  pipeline). One row per active merchant with calibrated probability +
  rule-based risk reasons.
- `revenue_forecast` — `AI_FORECAST()` materialization. Aggregate +
  per-segment, with 90% confidence band.

### 5. Metric views (`sql/metric_views/`)
The semantic layer. Each view is a `CREATE OR REPLACE VIEW … WITH METRICS
LANGUAGE YAML` block defining dimensions + measures over a gold source
table. Why this matters:
- **Standardized definitions**. "NCR Net Revenue" is defined once, used
  everywhere. Daniel's "single source of truth" ask, made concrete.
- **Safe re-aggregation**. Measures use `SUM/NULLIF` patterns so they
  give correct numbers at any dimension grain (day/week/month/quarter,
  segment/state, etc.).
- **Genie-friendly**. The space declares these as the preferred surface;
  natural-language queries hit the views before raw tables.

### 6. ML (`ml/notebooks/`)
Three notebooks chained as a daily job:
- `01_feature_engineering.py` — builds `attrition_features_train`
  (weekly Monday snapshots, 90-day close labels) and
  `attrition_features_infer` (latest per active merchant).
- `02_train_model.py` — trains a logistic-regression baseline + an
  isotonic-calibrated GBM. Logs both to MLflow; registers the GBM in UC
  with the `Champion` alias.
- `03_batch_inference.py` — loads the Champion, scores active merchants,
  attaches up to 3 rule-based risk reasons per row, writes
  `gold.attrition_risk_scores`.

The model is tuned for distribution shape, not strict calibration. Raw
unweighted GBM produces 0/1-pinned probabilities; isotonic calibration
introduces step-function plateaus; sigmoid (Platt) calibration produces a
smooth distribution but caps the high-risk tail at the empirical closure
rate (~0.5 with this synthetic data). Final choice: **class-weighted GBM
without calibration** — 5× upweighting on the positive class makes the
model more confident on positives so probabilities span ~0–0.95, with
regularization (max_depth=3, lr=0.05) keeping the middle smooth. Score is
monotonic with closure likelihood — used for ranking and tier-based
actions, not as a strict empirical rate.

### 7. Dashboards (`dashboards/_build/`)
One unified Lakeview dashboard, narrative shape: top-line metric →
dissected by segment → records that need attention → recommended action.
Built programmatically from `dashboards/_build/build_dashboards.py`. The
`ACTION_QUEUE_CTE` is the single source of truth for action priority +
labels.

### 8. Genie space (`sql/genie/`)
Natural-language layer over the same gold tables + metric views. Built
programmatically via `sql/genie/_build/build_genie_space.py` using the
official `/api/2.0/genie/spaces` endpoint. 15 sample questions across 3
personas, 6 trusted `example_question_sqls` for the highest-stakes
questions where Genie cannot afford to miss.

### 9. Apps (`apps/`)
Two Databricks Apps, both FastAPI + React + TypeScript with no UI
library — hand-written ~700-line CSS design system shared between them.
- `retention_command_center` — Gerald's morning view. Strip plot, small
  multiples, ranked merchant list with detail drill-in, action buttons.
- `revenue_forecast_explorer` — Daniel's monthly close. KPI cards,
  24-month history + 3-month forecast with confidence band, macro
  overlay, scenario slider, top-movers tables.

Both apps authenticate via the runtime `WorkspaceClient()` in production
(`DATABRICKS_APP_NAME` is set), or via the `DATABRICKS_PROFILE` profile
locally. Warehouse is wired in via `app.yaml` resource binding:
`valueFrom: warehouse`.

### 10. Orchestration (`jobs/`)
Today: one job, `attrition_scoring.yml` — daily 06:30 ET, three chained
notebook tasks. Refreshes features, retrains the model, scores active
merchants.

Outstanding: a `daily_refresh.yml` that runs the Lakeflow Pipeline first,
then the metric views, then the attrition job. See `_demo_todo.md`.

## Cross-cutting concerns

### Authentication / identity
- **Lakeflow Pipelines / Jobs**: run as the workspace identity defined
  in `databricks.yml`.
- **Apps in production**: the runtime injects a service-principal
  `WorkspaceClient()` automatically.
- **Apps locally**: `DATABRICKS_PROFILE` env var picks the right `~/.databrickscfg` profile.
- **Genie + dashboards**: respect UC permissions of the viewing user.

### Catalog/schema permissions
- `payments_demo.raw_data` — restricted (`finance-restricted` tag).
- `payments_demo.bronze` / `silver` — engineering-team read.
- `payments_demo.gold` — broad analyst read.
- `payments_demo.ml` — model registry; engineering write, analyst read.

### Data freshness
- Pipeline: triggered by job (or on-demand). Demo cadence: daily.
- Metric views: stateless — refresh implicit (re-deployed when SQL changes).
- ML scoring: daily 06:30 ET via attrition_scoring job.
- Apps + dashboards: live (read-through against gold).
- Genie: live (uses warehouse for every query).

### Failure isolation
- Bad source row → caught by an `EXPECT` in silver → quarantined.
- Bad model → Champion alias still points at last-known-good version.
- Bad app deploy → DAB rolls back; `databricks.yml` is the source of truth.
- Bad dashboard → re-run `dashboards/_build/build_dashboards.py` to
  PATCH the live dashboard back to known-good state.

## Tech stack summary

| Layer | Technology |
|---|---|
| Pipelines | Lakeflow Pipelines (Spark SQL, serverless) |
| Storage | Unity Catalog Delta tables, managed volumes |
| Orchestration | Lakeflow Jobs |
| Forecasting | `AI_FORECAST()` (built-in SQL function) |
| ML | Python scikit-learn, MLflow, UC model registry |
| Semantic layer | Metric views (YAML) |
| BI | Lakeview dashboards |
| NL analytics | Genie spaces |
| Apps | FastAPI + React + TS, Databricks Apps |
| Deploy | Databricks Asset Bundles (DAB) |
| Auth in apps | `WorkspaceClient()` (SP in prod, profile locally) |
| Apps SQL | Statement Execution API via Databricks SDK |
