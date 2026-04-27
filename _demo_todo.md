# NCR Voyix Payments Demo — Build State

Working task list. For the overall plan + customer context see `_demo_build_tasks.md`.

**Target workspace:** `e2-demo-field-eng.cloud.databricks.com` (profile `DEFAULT`)
**Catalog:** `payments_demo`
**Principle:** Spark SQL first; PySpark only when SQL can't express it (ML features).

---

## 1. What's been built ✅

### Phase 1 — Synthetic data generation (done)
500 merchants × 9 archetypes, 16.4M gateway txns, 15.7M settlements, 337k
batches (127 held), 24 months of macro indicators with a Feb–Jun 2025
divergence window. Generators in `data/generators/`. Smoke-tested:
0 orphan merchants, 100% settlement-token match, declining-at-risk cohort
shows usable ~−52% recent-vs-prior signal.

### Phase 2 — Pipelines (done)
- `databricks.yml` + `resources/{catalog,pipeline}.yml` for DAB.
- `data/upload_seed.sh` lands seed files in `payments_demo.raw_data.files`.
- 5 bronze + 5 silver + 9 gold SQL files. EXPECT constraints in silver.
- Gold publishes the CP↔Acquiring join (`settled_transactions`),
  rolling health metrics with Daniel's 10/20% alert tiers, the
  `merchant_profile` master, and an `AI_FORECAST()` materialization.

### Phase 3 — Metric Views (done)
5 metric views in `sql/metric_views/`: `mv_payments_core`,
`mv_payments_auth`, `mv_customer_lifecycle`, `mv_risk_operational`,
`mv_daily_volume`. All measures use `SUM/NULLIF` patterns so they
re-aggregate safely.

### Phase 4 — Attrition model (done; iterated 4x)
- `ml/notebooks/{01_feature_engineering,02_train_model,03_batch_inference}.py`.
- **Final model**: class-weighted gradient-boosted classifier, **uncalibrated**
  (n_estimators=120, max_depth=3, learning_rate=0.05, subsample=0.9). Mild
  positive-class upweighting via `compute_sample_weight({0: 1.0, 1: 5.0})`
  passed through the Pipeline as `clf__sample_weight`. Probabilities span
  ~0–0.95; smooth middle distribution with a visible high-risk tail.
- **Iteration history (kept in train notebook MD for context):**
  1. Vanilla GBM (200 trees, depth 4) → bimodal pinned 0/1 distribution.
  2. GBM + isotonic calibration → step-function plateaus (18 merchants
     stacked at 0.76).
  3. GBM + sigmoid calibration → smooth + good middle, but capped at
     ~0.53 because empirical closure rate at the top is ~50%.
  4. **Class-weighted GBM, no calibration** → middle variability preserved,
     high-risk tail extends to ~0.95.
- Distribution-shape metrics logged to MLflow: Brier score, p10/p50/p90
  probability quantiles, `share_extreme` (% of scores <0.05 or >0.95).
- Model registered in UC with `Champion` alias.
- 17 features: 14 numeric + 3 categorical. Label: closed-within-90-days.
  3 rule-based risk reasons attached per scored merchant.
- **Tradeoff note:** uncalibrated probabilities are not strictly
  interpretable as empirical closure rates — score 0.8 ≠ "80% will close".
  In demo framing, position the score as ranking + tier signal, not as a
  literal probability. If a buyer pushes on calibration, the iteration
  history is the talking point: we have all three options on tap.

### Phase 5 — Retention Command Center app (done)
- `apps/retention_command_center/` — FastAPI + React + TS.
- 4 endpoints, hand-written CSS design system (~710 lines), strip plot,
  small multiples, sparklines, ranked merchant list with detail panel,
  action buttons.

### Phase 6 — Revenue Forecast Explorer app (done; bug fixed)
- `apps/revenue_forecast_explorer/` — FastAPI + React + TS.
- 2 endpoints, 24-month history + 3-month forecast chart with confidence
  band + divergence shading, macro overlay toggle, scenario slider, top
  movers tables.
- **Bug fixed**: KPIs + portfolio chart + segment small multiples were
  hanging on "Loading…" because the `/api/forecast/overview` `history`
  query referenced `customer_health_metrics.ncr_net_revenue` (column
  doesn't exist there). Switched to `daily_merchant_volume` JOIN
  `merchant_profile`. Same fix applied to summary CTEs. Also: added a
  `time.sleep(0.5)` to the SQL polling loop in both apps' `db.py` to
  prevent CPU spin, and fixed the silent-failure path in
  `ForecastExplorer.tsx` so an API error renders a message instead of
  perpetual "Loading…".

### Phase 7 — Lakeview dashboard (done)
One unified narrative dashboard: `NCR Voyix — Revenue & Action Center`
(`01f140fb60d517b591c8889102d458d1`). Top metric → dissection → records
→ recommended action. SQL-driven action priority + label CASE in the
`ACTION_QUEUE_CTE`. Built programmatically via
`dashboards/_build/build_dashboards.py` (idempotent: lists, updates or
creates).

### Phase 8 — Genie space (done)
`NCR Voyix — Payments Analytics`
(`01f14132c5491c03969fec42430835f8`). 8 tables exposed (5 metric views +
3 supplementary gold tables), 15 sample questions, 1 general-instructions
block (glossary, preferred-tables guidance, defaults, join hints), 6
trusted `example_question_sqls`. Built programmatically via
`sql/genie/_build/build_genie_space.py` (idempotent PATCH-or-POST).

### Phase 9 — Demo collateral (done — this round)
- `docs/payments_lingo.md` — primer covering interchange/MDR, the four-
  corner model, transaction lifecycle, ISO-8583 codes, MCC/BIN/PAN/EMV,
  risk vocabulary (hold batches, liquidated damages, attrition,
  underwriting), pricing tiers, NCR Voyix-specific terms (Connected
  Payments, Acquiring), the call participants, anti-patterns to avoid.
- `docs/demo_script.md` — 9-section minute-by-minute walkthrough with
  what-to-say, what-to-click, "so what" lines, Q&A landmines, failure-
  mode escape hatches, pre-demo checklist.
- `docs/architecture.md` — one-page Mermaid diagram + layer-by-layer
  breakdown + cross-cutting concerns + tech stack table.

---

## 2. What's still to build 🚧

### Phase 10 — Orchestration (not started)
- `jobs/daily_refresh.yml` — runs Lakeflow Pipeline → redeploys metric
  views → triggers `attrition_scoring` as a downstream task. Closes the
  end-to-end loop.
- Optional intraday monitor (every 4 hours) — refresh
  `customer_health_metrics` + `volume_anomalies` and emit alerts on the
  20% threshold.

### Phase 11 — Demo rehearsal (not started)
- End-to-end dry run on the live workspace. Confirm:
  - Pipeline last run is green.
  - Metric views deploy succeeds.
  - Both apps render real data (no spinners).
  - Dashboard action queue has rows.
  - Genie answers the headline 3 questions correctly.
- Time the full flow against the 40-minute target in `docs/demo_script.md`.

### Phase 12 — Operational follow-throughs (deferred to post-rehearsal)
- Refresh the Retention app from the new calibrated model. Re-run
  `payments-demo-attrition-scoring` so the strip plot picks up the less-
  polarized distribution. Visually confirm population is no longer pinned
  at the extremes.
- (Optional) DAB-register both apps as `apps:` resources in
  `resources/app.yml` so the deploy is one `databricks bundle deploy`
  call instead of `databricks apps deploy` per app.

---

## 3. Known caveats / open verification items

- `AI_FORECAST()` syntax in `pipelines/gold/28_revenue_forecast.sql` was
  fixed once already (column-name mismatch on `gross_volume_lower/upper`,
  and a horizon-expression form change). Re-confirm on each pipeline
  redeploy if DBR rolls forward.
- Apps' `db.py` polling loop now sleeps 0.5s between status checks.
  Anything more than 1–2 second total query time is likely a SQL plan
  problem, not a polling problem.
- Genie space title: `NCR Voyix — Payments Analytics`. Re-running
  `build_genie_space.py` PATCHes in place. Don't change the title without
  manually trashing the old space first.
- Dashboard ID used by current scripts:
  `01f140fb60d517b591c8889102d458d1`. Same idempotency note applies.

---

## 4. Next phase — pick one

1. **Orchestration** (closes the loop; maps to "your nightly refresh
   runs without intervention" demo line).
2. **Rehearsal** (highest leverage if the demo is soon — surfaces real
   issues before they land in front of Daniel).
3. **App DAB registration** (smaller; nice-to-have but not blocking).

Recommendation: **rehearse first**. Run through `docs/demo_script.md`
top-to-bottom on the live workspace. Anything that doesn't render is a
blocker that orchestration won't fix.
