# NCR Voyix Payments Demo — Build Tasks & Notes

## Context

**Customer:** NCR Voyix — Payments division
**Primary contact:** Daniel Bathke (Finance lead, Payments)
**Source call:** `voyix_DanielBathke_20260414.md` (2026-04-14)
**Target workspace:** `e2-demo-field-eng.cloud.databricks.com` (profile: `DEFAULT`)
**Target catalog:** `payments_demo`

### Customer background
- Daniel leads finance for NCR Voyix Payments (gateway/switch + acquiring).
- Background: 10+ years at Evo Payments, then Global Payments. Strong SQL skills.
- Currently builds monthly exec readouts by hand in Excel from CSV exports.
- Believes in single source of truth + standardized metric definitions across the business.

### Customer environment
- ~10k companies on Connected Payments, ~70k stores, max 1000 txn/s.
- Data migration into Databricks in progress; end of April target for SQL Server / Oracle sources.
- Key champions already using Databricks: Koon Zu (champion), Brian Caudle (Koon's team).
- Gerald Lannon leads credit/risk — former Evo colleague of Daniel's.
- Internal reporting is PowerBI today (low adoption); external consumption via React app.

### Primary use cases (from the call)
1. **Revenue forecasting** — per-customer transaction/volume forecasting. Benchmark +/- 5% accuracy. Must support macro overlays (industry inflation, discretionary vs non-discretionary).
2. **Customer attrition / churn monitoring** — detect volume decline 3 months before formal closure. Alert thresholds: 7-day trailing vs prior 7-day: 10% decline = monitor, 20% = hold batches.
3. **Fraud / risk monitoring** — today done manually in an Access database by a non-developer.
4. **Financial close automation** — journal entry generation from platform data into Oracle Cloud (Daniel had this automated at Global).

---

## Demo Story Arc

Daniel's world today: CSV → Excel → manual monthly readout → no early warning when customers churn.
Demo destination: Raw data → automated pipelines → governed metrics → AI-powered forecasting + risk detection → self-service analytics → operational action.

### Demo flow sequence
1. Unity Catalog — governed single source of truth
2. Lakeflow Pipelines — raw → gold in readable SQL
3. Lakeflow Jobs — automated orchestration
4. SQL Editor + `ai_forecast()` — monthly close forecasting
5. MLflow attrition model — 3-month early warning
6. Dashboards — exec readout + risk team view
7. Genie — natural-language queries over governed metrics
8. Apps — operationalize action, not just reporting

---

## Data Model

### Bronze — raw ingestion
- `bronze.connected_payments.transactions` — gateway/switch data (card present flag, auth responses)
- `bronze.payment_acquiring.clearing` — outbound clearing records
- `bronze.payment_acquiring.settlements` — inbound settlement records (~1M rec/day)
- `bronze.payment_acquiring.network` — network/interchange records (~5M/day, doubled on 1st of month)
- `bronze.customer_master.accounts` — merchant accounts, contract terms, agreement dates

### Silver — cleaned and joined
- `silver.payments.unified_transactions` — joins Connected Payments ↔ Acquiring on shared key (batch ID / transaction token)
- `silver.payments.daily_customer_volume` — per-customer daily aggregates
- `silver.payments.customer_profiles` — enriched with contract terms, segment (discretionary vs non-discretionary), tenure

### Gold — business-ready
- `gold.payments.monthly_revenue_summary` — replaces Daniel's Excel file
- `gold.payments.customer_health_metrics` — rolling 7/14/30-day volume, WoW and MoM deltas
- `gold.payments.daily_volume_anomalies` — flags customers with 10% / 20% volume decline
- `gold.payments.attrition_risk_scores` — ML model output
- `gold.payments.revenue_forecast` — `ai_forecast()` output

---

## Build Components

### 1. Unity Catalog
- Three-schema medallion: `bronze`, `silver`, `gold` under catalog `payments_demo`
- Column-level descriptions and tags on all gold tables
- Tags to demonstrate governance (e.g. `PII`, `finance-restricted`, `public-metric`)
- Show lineage graph bronze → gold

### 2. Lakeflow Pipelines (SQL-only)
- Bronze → Silver transformations with `EXPECT` data quality constraints
  - `EXPECT (transaction_amount > 0)`
  - `EXPECT (merchant_id IS NOT NULL)`
  - Dedup logic for reprocessing/retransmissions
  - Join Connected Payments ↔ Acquiring; enrich with card-present/not-present flag
- Silver → Gold aggregates
  - `monthly_revenue_summary` by customer, month, segment
  - `customer_health_metrics` with 7/14/30-day rolling windows
  - `daily_volume_anomalies` with 10% / 20% thresholds
- All transformations in pure SQL (no Python) — Daniel should be able to read every step

### 3. Lakeflow Jobs
- **Daily refresh** (06:00 ET)
  1. Run Lakeflow Pipeline (bronze → silver → gold)
  2. Score attrition risk model (batch inference)
  3. Refresh dashboards
- **Intraday monitor** (every 4 hours)
  1. Refresh customer_health_metrics + daily_volume_anomalies
  2. Trigger alerts if any customer crosses 20% threshold

### 4. MLflow — Customer Attrition Risk Model
- Features (per customer, weekly):
  - Trailing 7/14/30-day transaction count vs historical average
  - WoW volume change (%)
  - MoM volume change (%)
  - Days since last transaction
  - Ratio of current volume to contract-period average
  - Segment (discretionary vs non-discretionary)
  - Tenure (months since onboarding)
- Target: binary — customer closed account within next 90 days
- Model: gradient boosted classifier (LightGBM/XGBoost); logistic regression baseline
- Showcase: MLflow experiment tracking, model registry, Production promotion, feature importance
- Output: `gold.payments.attrition_risk_scores` with probability + tier (Low/Med/High/Critical)

### 5. SQL Editor
- **Ad-hoc queries** — monthly revenue by segment, top customers, YoY growth (things Daniel writes in SQL today)
- **`ai_forecast()` showcase**
  - Aggregate revenue forecast (3-month horizon)
  - By customer segment (discretionary vs non-discretionary — tie back to COVID example Daniel gave)
  - Per-customer forecast
  - Show confidence intervals — map to Daniel's +/- 5% benchmark
  - Query pattern:
    ```
    SELECT * FROM AI_FORECAST(
      TABLE(gold.payments.monthly_revenue_summary),
      horizon => '3 months',
      time_col => 'revenue_month',
      value_col => 'net_revenue',
      group_col => 'customer_segment',
      parameters => '{"prediction_interval_width": 0.90}'
    )
    ```

### 6. Dashboards
- **Executive Monthly Revenue Readout** — replaces Daniel's Excel
  - Revenue, txn count, avg ticket — current vs prior month vs prior year
  - Revenue by segment
  - Top 10 customers with MoM trend
  - Forecast vs actual overlay
- **Customer Health & Attrition Monitor** — for Gerald's risk/retention team
  - Sortable customer list by attrition risk score
  - Sparklines per customer
  - Color-coded rows: yellow (10% decline), red (20% decline)
  - Drill-down to individual customer history
- **Payments Operations Overview**
  - Card present vs not present volume split
  - Auth approval rates
  - Settlement/clearing status
  - CP ↔ Acquiring customer coverage %

### 7. Metric Views + Genie Space
- **Metric Views** (semantic layer — addresses Daniel's "standardized definitions" ask)
  - `net_revenue` — revenue minus interchange and network fees
  - `gross_volume` — total txn dollar volume
  - `transaction_count` — settled txn count
  - `average_ticket` — gross_volume / transaction_count
  - `customer_churn_rate` — % of prior-period active customers that closed
  - `volume_growth_rate` — MoM gross volume change
- **Genie Space** — connected to gold tables + metric views
  - Sample questions to script for demo:
    - "What was our net revenue last month by customer segment?"
    - "Which customers had the largest volume decline in the last 30 days?"
    - "Show me the top 10 customers by transaction count this quarter"
    - "What's the average ticket size for restaurants vs retail?"
    - "How many customers are flagged as high attrition risk?"
- Note: Genie was already approved at NCR Voyix (per Michael on the call)

### 8. Databricks Apps
- **Retention Command Center** (priority)
  - For Gerald's risk/retention team
  - Ranked list of at-risk customers with probability + risk factors
  - Per-customer: volume trend chart, contract end date, liquidated damages amount
  - Action buttons: Hold Batches, Flag for Review, Assign to Retention Rep
  - Operationalizes the manual Access-database workflow
- **Revenue Forecast Explorer** (priority)
  - For Daniel's finance team
  - Select horizon / segment / customer
  - Forecast + confidence bands
  - Toggle macro assumptions (inflation by industry)
  - Forecast vs actual tracking for mid-month close projection
- **Payment Reconciliation Hub** (stretch)
  - CP ↔ Acquiring reconciliation status
  - Mismatch flagging (maps to Atlas App workflow)

---

## Project Structure

```
dbx-payment-revenue-monitor/
├── databricks.yml                    # Asset Bundle root (DEFAULT profile, prod target)
├── _demo_build_tasks.md              # this file
├── data/seed/                        # mock CSVs for bronze seeding
├── pipelines/{bronze,silver,gold}/   # SQL-based Lakeflow Pipelines
├── jobs/
│   ├── daily_refresh.yml
│   └── intraday_monitor.yml
├── ml/{notebooks,models}/            # attrition model training + inference
├── sql/
│   ├── metric_views/                 # semantic layer
│   ├── ad_hoc/                       # ai_forecast() + demo queries
│   └── genie/                        # Genie space config + sample questions
├── dashboards/                       # Lakeview dashboard JSON
├── apps/
│   ├── retention_command_center/
│   └── revenue_forecast_explorer/
├── resources/
│   ├── catalog.yml                   # bronze/silver/gold schema defs
│   └── warehouse.yml                 # serverless PRO warehouse
└── docs/
```

---

## Build Tasks (sequenced)

### Phase 1 — Foundation
- [ ] Generate mock seed data (CSVs) reflecting Connected Payments + Acquiring shape
- [ ] Land seed CSVs into `data/seed/`
- [ ] Deploy `payments_demo` catalog + bronze/silver/gold schemas via DAB
- [ ] Deploy serverless warehouse via DAB

### Phase 2 — Pipelines
- [ ] Build bronze ingestion SQL (one file per source table)
- [ ] Build silver transformation SQL (dedup, join, enrich) with `EXPECT` constraints
- [ ] Build gold aggregate SQL (revenue summary, health metrics, anomalies)
- [ ] Wire Lakeflow Pipeline definition
- [ ] Validate end-to-end pipeline run

### Phase 3 — ML
- [ ] Feature engineering notebook
- [ ] Train attrition classifier with MLflow tracking
- [ ] Register model, promote to Production
- [ ] Batch inference notebook writing to `gold.payments.attrition_risk_scores`

### Phase 4 — Orchestration
- [ ] Populate `jobs/daily_refresh.yml` with pipeline_id + notebook paths
- [ ] Populate `jobs/intraday_monitor.yml`
- [ ] Validate scheduled runs

### Phase 5 — Consumption
- [ ] Metric View definitions in `sql/metric_views/`
- [ ] `ai_forecast()` queries in `sql/ad_hoc/`
- [ ] Executive Monthly Revenue Readout dashboard
- [ ] Customer Health & Attrition Monitor dashboard
- [ ] Payments Operations Overview dashboard
- [ ] Genie space + sample-question script

### Phase 6 — Apps
- [ ] Retention Command Center (React + FastAPI)
- [ ] Revenue Forecast Explorer

### Phase 7 — Demo prep
- [ ] Write demo script
- [ ] Architecture diagram
- [ ] Rehearse full flow end-to-end

---

## Open Questions / Dependencies

- Confirm with Brian Caudle which tables from Connected Payments + Acquiring are already landed in Databricks (per call, most done by end of April)
- Confirm primary key between Connected Payments and Acquiring (Daniel was hopeful this exists — critical for silver join)
- Confirm whether authorization data is ingested (Daniel flagged this as potentially missing)
- Financial ledger data — Michael said it's already in or arriving by end of April; confirm for journal-entry automation use case
- Invite Gerald Lannon to a follow-up for the risk/attrition demo
