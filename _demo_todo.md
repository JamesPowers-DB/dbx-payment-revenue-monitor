# Demo TODO — Active Work

Short-horizon working task list. For the full build plan see `_demo_build_tasks.md`.

## Completed — Raw data generation (Phase 1)

All 5 generators live under `data/generators/`. Runner: `python -m data.generators.generate_all`.
Full regeneration ~3 min, ~4 GB output under `data/seed/` (gitignored).

### Source 1: Gateway Transactions — **done**
- Schema: transaction_id, transaction_token, merchant_id, timestamp_utc, amount, card_present_flag, auth_response_code, batch_id, mcc_code
- Daily-rate model: Poisson with mean = base × growth × seasonal × weekend × macro × lifecycle × noise
- Output: `data/seed/gateway_transactions/YYYY-MM.csv` × 25 months, ~16.4M rows

### Source 2: Acquirer Clearing & Settlement — **done**
- Schema: settlement_id, transaction_token, merchant_id, settlement_date, card_network, gross_amount, interchange_fee, network_fee, net_funded_amount
- Only approved gateway txns settle; T+1 business day; interchange 1.8% + $0.12 with ±15% jitter, network 0.14%
- Output: `data/seed/acquirer_settlements/YYYY-MM.csv`, ~15.7M rows

### Source 3: Merchant Master / Contracts — **done**
- 500 merchants across 9 archetypes × 7 industry segments
- 475 active / 25 churned; contracts auto-renewed past the as-of date
- Output: `data/seed/merchant_master/merchants.json`
- Internal companion: `_merchant_behavior.parquet` (archetype baselines for downstream generators)

### Source 4: Daily Merchant Batches — **done**
- Schema: batch_id, merchant_id, batch_date, transaction_count, approved_transaction_count, gross_amount, net_funded_amount, hold_status
- Aggregated from gateway; at-risk cohort gets ~10% held batches in the trailing 30 days
- Output: `data/seed/merchant_batches/YYYY-MM.csv`, ~337k rows

### Source 5: Macro Economic Indicators — **done**
- Schema: indicator_date, industry_segment, industry_segment_detail, mcc_category, cpi_category, retail_sales_index, consumer_spending_index, cpi_index, yoy_change_pct
- 24 months × 7 segments with Feb–Jun 2025 divergence window (disc -10%, non-disc +5%)
- Output: `data/seed/macro_indicators/macro_indicators.csv`

### Smoke-test results
- Gateway merchants not in master: **0**
- Settlement tokens matched vs gateway: **15,683,118 / 15,683,118**
- Batch IDs not in gateway: **0**
- Attrition signal: declining_at_risk archetype shows ~-52% recent-30 vs prior-30 volume vs ~-30% baseline — usable demo signal

## Next up
- [ ] Create `payments_demo` catalog + `raw_data`/`bronze`/`silver`/`gold` schemas via DAB
- [ ] Create managed volume under `payments_demo.raw_data` and upload seed files
- [ ] Bronze ingestion SQL (one per source) + Auto Loader config
- [ ] Silver transformations + `EXPECT` constraints
- [ ] Gold aggregates

## Backlog
- [ ] Metric views
- [ ] Attrition model
- [ ] Dashboards
- [ ] Genie space
- [ ] Apps

## Decisions / notes
- Target workspace: `e2-demo-field-eng.cloud.databricks.com` (DEFAULT profile)
- Catalog: `payments_demo`
- All pipelines SQL-only (per user direction + Daniel's SQL background)
- Seed data window: 24 months of history
- Merchant count: 500, with behavioral archetypes for variability
- Landing zone: Unity Catalog **managed volume** in `payments_demo.raw_data` schema
- File formats:
  - **CSV** — large transactional datasets (gateway, settlements, batches) → volume
  - **JSON** — small config/reference datasets (merchant master) → volume
  - **Delta** — macro indicators, to simulate ingestion via Delta Sharing → table in `raw_data` schema

## Merchant archetypes (500 total)
Distribution chosen to make the demo show both forecasting seasonality and attrition patterns:

| Archetype | % | Count | Behavior |
|---|---|---|---|
| Healthy growers | 25% | 125 | Steady upward trend (+0.5–2%/mo), low variance |
| Steady performers | 25% | 125 | Flat volume, predictable patterns |
| Seasonal — discretionary | 12% | 60 | Restaurants/retail; weekly weekend peaks, holiday spikes |
| Seasonal — non-discretionary | 10% | 50 | Grocery/fuel; steady with mild monthly cycles |
| Declining / churn risk | 8% | 40 | Volume declining last 60–90 days (still active — alert candidates) |
| Churned within window | 5% | 25 | Full 3-month decline → closure pattern at various points in 24mo history |
| New onboards | 10% | 50 | Onboarded mid-window, ramping volume |
| High-volatility | 3% | 15 | Erratic volumes; possible fraud signal |
| High-value whales | 2% | 10 | 10–50x typical volume; few but revenue-dominant |

Industry segment mix:
- Discretionary (~55%): restaurants (MCC 5812), retail apparel (5651), entertainment (7832)
- Non-discretionary (~45%): grocery (5411), fuel (5541), healthcare (8011), utilities (4900)

COVID-era divergence embedded around months 10–14 of the history window (discretionary down, non-discretionary up) to echo Daniel's example.

## Open questions
- none — ready to start generating
