# Demo script — NCR Voyix Payments

Target audience: Daniel Bathke (Finance lead) primary; Gerald Lannon
(Risk/Retention) and Koon Zu (Databricks champion inside NCR) supporting.
Read `payments_lingo.md` first if you haven't.

**Total runtime:** ~40 minutes presentation + 10–15 minutes Q&A.
**Workspace:** `e2-demo-field-eng.cloud.databricks.com`, profile `DEFAULT`.
**Catalog:** `payments_demo`.

The story arc, in one sentence:

> Daniel's monthly readout, his risk team's manual fraud workflow, and his
> ask for 3-month attrition early warning — all replaced by one governed
> data platform with self-service dashboards, NL queries, and operational
> apps.

Each section below has: **what to open · what to say · what to click · the
"so what" line · failure-mode escape hatches**.

---

## 0. Open scene (2 min)

**Open**: A blank Databricks tab, signed in.

**Say**:

> "Daniel — when we last spoke you walked me through the monthly readout
> you build by hand in Excel, the manual fraud check Gerald's team runs in
> Access, and the 3-month attrition early-warning signal you want but
> don't have today. I built that for you against synthetic NCR-shaped
> data. We're going to walk it end-to-end. It's about 40 minutes; please
> stop me with questions."

Walkthrought for the platform **highlighting that walls between the features are coming down because of AI. No one has to be ML engineer to build ML models anymore**

**Pace**: 30 sec on each manual workflow. Don't oversell — Daniel hates that.

---

## 1. Unity Catalog — the single source of truth (3 min)

**Open**: Catalog Explorer → `payments_demo`.

**What to click**:

1. Expand the four schemas: `raw_data`, `bronze`, `silver`, `gold`, `ml`.
2. Open `gold.settled_transactions`. Show columns + comments.
3. Click **Lineage** tab. Show the upstream graph back to bronze.
4. Open `gold.merchant_profile`. Same flow.

**Say**:

> "This is the catalog hierarchy. We landed your raw CSV/JSON drops in
> `raw_data`, ingest into `bronze`, clean and conform in `silver`, and
> publish business-ready tables in `gold`. The piece that doesn't exist in
> Excel-land is this lineage view — you can see exactly which raw file
> column produced any number on any dashboard."

**The "so what"**:

> "When your auditor asks where a number on the monthly readout came from,
> you click. You don't dig through Excel formulas."

**Q&A landmines**:

- "Can we tag PII?" — Yes, column-level tags + masking. Show
`liquidated_damages_amount` as a candidate for `finance-restricted`.
- "What about row-level security?" — Available; Gerald's team can be
restricted to active merchants only.

---

## 2. Lakeflow Pipelines — bronze → silver → gold in SQL (5 min)

**Open**: Workflows → Lakeflow Pipelines → `payments-demo-pipeline`.

**What to click**:

1. The pipeline DAG. Hover over a few nodes to show the per-table run state.
2. Open one bronze SQL file (`pipelines/bronze/00_gateway_transactions.sql`)
  — show the `read_files()` Auto Loader pattern, audit columns
   (`_ingested_at`, `_source_file`).
3. Open one silver SQL file (`pipelines/silver/12_silver_settlements.sql`)
  — show the `EXPECT` constraints (data quality gates).
4. Open `pipelines/gold/24_customer_health_metrics.sql` — show the rolling
  window CTEs and the `alert_tier` CASE that produces Daniel's 10%/20%
   thresholds.

**Say**:

> "Everything in this pipeline is plain Spark SQL — same dialect Daniel
> writes in his query tool today. No Python, no orchestration boilerplate.
> The `EXPECT` lines are quality gates that fail or quarantine bad rows
> automatically — your settlement file gets corrupted, the pipeline tells
> you, the bad rows don't poison gold."

**The "so what"**:

> "Today, when Connected Payments retransmits a duplicate batch, you find
> out by squinting at the monthly readout. Here, dedup is a one-line SQL
> rule with audit trail."

**Q&A landmines**:

- "Why SQL not Python?" — Daniel reads SQL fluently; his team can
maintain it.
- "How is this different from dbt?" — Lakeflow runs Spark-native, scales
to the 1000 txn/sec workload, built-in expectations + lineage. dbt would
layer on top of warehousing without the streaming primitives.

---

## 3. Lakeflow Jobs — orchestration (3 min)

**Open**: Workflows → Jobs → `payments-demo-attrition-scoring`.

**What to click**:

1. The job DAG: `feature_engineering → train → batch_inference`.
2. The schedule (06:30 ET daily).
3. The latest run — show task durations.

**Say**:

> "One job, three notebooks. Engineering builds weekly snapshots,
> training refreshes the Champion model, inference scores all active
> merchants and writes results to gold. You'll typically separate training
> to weekly in production — kept inline here so a single run produces a
> fresh demo state."

**The "so what"**:

> "When Gerald asks 'why does this merchant have a higher risk score
> today than yesterday?' — you have a tracked job run with timestamps,
> input row counts, and the model version that produced the score."

---

## 4. SQL Editor + ai_forecast() — the monthly close (5 min)

**Open**: SQL Editor → new query.

**What to click**:

1. Paste this query (and run):
  ```sql
   SELECT
     date_trunc('MONTH', activity_date) AS revenue_month,
     industry_segment,
     SUM(gross_volume)    AS gross_volume,
     SUM(ncr_net_revenue) AS ncr_net_revenue
   FROM payments_demo.gold.daily_merchant_volume v
     JOIN payments_demo.gold.merchant_profile m USING (merchant_id)
   WHERE activity_date >= add_months(current_date(), -12)
   GROUP BY 1, 2
   ORDER BY 1, 2;
  ```
2. Then run a forecast:
  ```sql
   SELECT *
   FROM AI_FORECAST(
     TABLE(payments_demo.gold.daily_merchant_volume),
     horizon  => current_date() + INTERVAL 3 MONTHS,
     time_col => 'activity_date',
     value_col => 'gross_volume',
     prediction_interval_width => 0.90
   );
  ```

**Say**:

> "This first query is what your monthly Excel readout boils down to.
> You write it once, save it, schedule it. The second query — `AI_FORECAST`
> — is the part that didn't exist before. It's a built-in time-series
> forecast at SQL grain. 90% confidence band, 3-month horizon. We
> materialize this as a gold table so dashboards and the Forecast app can
> consume it without re-running the forecast on every page load."

**The "so what"**:

> "Your Excel readout becomes a saved query. Your +/-5% accuracy benchmark
> becomes a confidence band you can ship to the board."

**Q&A landmines**:

- "What model is under the hood?" — Auto-selects from a small ensemble
(Prophet, ARIMA, exponential smoothing). Tunable, but the demo point is
*you don't have to be a data scientist to use it*.
- "Can I add macro overlays?" — Yes; multivariate forecasting supports
exogenous covariates. We have `gold.macro_indicators` ready for that.

---

## 5. MLflow attrition model (5 min)

**Open**: Catalog Explorer → `payments_demo.ml.attrition_risk` (model
in registry) → click into it.

**What to click**:

1. The Champion alias and the latest version.
2. Click into the version → tabs for **Lineage**, **Metrics**, **Artifacts**.
3. Show the `feature_importance.json` artifact — top features should be
  `wow_change_pct`, `mom_change_pct`, `days_since_last_txn`,
   `days_to_contract_end`, `held_batches_14d`. These are *Daniel's words*
   from the call.
4. Open the Experiment (under your home folder
  `/Users/<email>/demos/payments_demo/models/attrition_risk`). Show the
   train run. Highlight `test_brier`, `test_share_extreme`,
   `test_proba_p10/p50/p90` — the calibration metrics.

**Say**:

> "This is a gradient-boosted classifier predicting the probability a
> merchant closes in the next 90 days. Two things to call out. First, the
> features are exactly the signals you and Gerald talked about — week-
> over-week volume change, days since last transaction, days to contract
> end, batches held. Not a black box. Second — and this matters for the
> Retention queue — we tune the model so probabilities span the full
> range. Most of your portfolio sits at low risk, a healthy middle band
> of 'watch list' merchants gives Gerald's team coverage of the leading
> indicators, and a high-risk tail above ~0.7 surfaces the names that
> need action this week. The score is monotonic with closure likelihood —
> use it for ranking and tier-based actions."

**The "so what"**:

> "Today the closest thing you have to this is Gerald eyeballing the
> Access database. This gives him a daily ranked list with explanations,
> and the explanations are in the same vocabulary you both use."

**Q&A landmines**:

- "What's the test AUC?" — From the latest run; cite the actual logged
metric. Don't oversell — say "in the 0.85–0.90 range with this synthetic
data; real-world will need recalibration on Gerald's labels."
- "How would we retrain?" — Daily job retrains. We can demote/promote
versions through aliases without redeploying anything downstream.

---

## 6. Apps — operationalize action, not just reporting (8 min)

**Two apps; budget 4 min each.**

### 8a. Retention Command Center (4 min)

**Open**: Apps → `payments-demo-retention-command-center`.

**What to click**:

1. The strip plot at the top — point at the spread of attrition
  probabilities. Mention the calibration story.
2. The small multiples below — discretionary segments shifted right,
  non-discretionary clustered low. Daniel's macro-stress lens.
3. Click a high-risk merchant in the list → detail panel slides in.
4. The 90-day sparkline with held-batch dots (red).
5. The action buttons: **Hold Batches**, **Flag for Review**,
  **Assign to Retention Rep**.

**Say**:

> "Gerald, this is your morning view. Top of the plot is the most-at-risk
> active merchant, calibrated probability on the X axis. You drill in,
> see why — three rule-based reasons in your team's vocabulary — see the
> 90-day trend with held batches in red, and you act. The action buttons
> can wire to your existing case management or stay native."

**The "so what"**:

> "Today this is an Access database that one analyst maintains by hand.
> Tomorrow it's a ranked queue with audit trail and standardized actions."

### 8b. Revenue Forecast Explorer (4 min)

**Open**: Apps → `payments-demo-revenue-forecast-explorer`.

**What to click**:

1. The four KPI cards: MTD volume, projected month-end (with band),
  prior month, YoY.
2. The portfolio volume chart — 24 months of history + 3-month forecast
  with the 90% confidence band.
3. Toggle the **macro overlay** switch. Watch the divergence window
  (Feb–Jun 2025) shade in.
4. Slide the **scenario** slider to +5% / -5%. Watch the forecast band
  shift uniformly. (Demonstrate the "what if pricing changes" case.)
5. The segment small multiples — discretionary forecast diverges from
  non-discretionary.
6. The top-movers tables — gainers, decliners, top volume.

**Say**:

> "Daniel, this is your monthly close + scenario tool. The forecast comes
> from `AI_FORECAST` we ran in SQL Editor — same numbers. The macro overlay
> is `gold.macro_indicators`. The scenario slider applies a uniform shock
> for what-if planning. The top-movers feed your exec narrative — 'we're
> projecting +3% MoM, driven by these gainers, offset by these decliners.'"

**The "so what"**:

> "Your monthly readout becomes a live document, not a Tuesday morning
> Excel rebuild."

**Q&A landmines**:

- "Can we add per-customer forecasts?" — Yes; `AI_FORECAST` supports
`group_col`. Per-merchant forecasts are an ad-hoc query in SQL Editor
today; we'd materialize it for the top 100 customers if useful.
- "Where's the +/-5% benchmark?" — Show the band-width as a percentage of
central forecast. On synthetic data it's typically wider than 5% because
we injected macro divergence; on real data it'd tighten.

---

## 7. Genie — natural-language analytics (5 min)

**Open**: Genie → `NCR Voyix — Payments Analytics`.

**What to click** — go in this order; each is a one-click chat starter:

1. **"What was NCR net revenue last month, broken out by industry segment?"**
  — Daniel's headline question.
2. **"Which merchants had the largest week-over-week volume decline in the
  last 30 days?"** — surfaces names not yet on the hold-batches list.
3. **"List the top 20 merchants by attrition risk probability with their
  risk reasons."** — joins the ML score table with merchant_profile and
   verbalizes the rule-based reasons.
4. **(Free-form)** ask something off-script — e.g. "How many active
  merchants in restaurants are flagged hold_batches?" Show that the model
   handles it without a saved question.

**Say**:

> "Same data, no SQL required. The space is grounded on the same metric
> views the dashboard uses, so the numbers reconcile by construction.
> Daniel — when you have a one-off question for the CFO that isn't on the
> readout, this is where you go."

**The "so what"**:

> "Today Daniel writes ad-hoc SQL or asks an analyst. Both have lag.
> Genie is sub-minute and traceable — every answer ships with the SQL it
> ran."

**Q&A landmines**:

- "What if it gives a wrong answer?" — Show the SQL it generated. Edit
the prompt or add a certified `example_question_sqls` entry to the space.
Demoable repair loop.
- "Will it leak data?" — Genie respects UC perms. If Gerald's team can't
see closed-merchant rows, Genie won't either.

---

## 8. Lakeview Dashboard — Revenue & Action Center (5 min)

**Open**: Dashboards → `NCR Voyix — Revenue & Action Center`.

**What to click**:

1. Top KPIs (gross volume, NCR net revenue, at-risk count) — point at the
  urgency framing in the description text.
2. Trend section — segment variance: discretionary vs non-discretionary.
3. Action queue table — sort by `action_priority`. Read out the top row's
  `recommended_action`.

**Say**:

> "One dashboard, narrative shape: top metric, the dimensions that explain
> it, the records that need attention, and the action recommended for
> each. Notice the action priorities — those are SQL-driven, single source
> of truth. The Retention Command Center app and Genie answers all draw
> from the same logic."

**The "so what"**:

> "If your CFO and Gerald look at this at 9am, they walk away with the same
> three names and the same three actions. No interpretation gap."

**Q&A landmines**:

- "Why one dashboard not three?" — Direct quote: "Dashboards are worthless
if the reader is not left with some sense of urgency to do something."
This one creates that.
- "Can we filter to a region?" — Add filters in five minutes; the metric
views support every dimension Daniel mentioned.

---

## 9. Wrap (2 min)

**Say**:

> "Three things to call out. First — every layer of this is governed,
> versioned, and self-service. Daniel, you don't file a ticket to add a
> column. Second — the same gold tables and metric views power the
> dashboard, Genie, and both apps. One change to a metric definition
> propagates everywhere. Third — your team's existing SQL skill set is
> what runs this. There is no new language barrier.
>
> Daniel, what's the next slice of real data you can get me access to,
> and who at NCR should we add to the next session?"

**The ask** — pick one based on the room:

- Get Gerald on the next call (risk team buy-in).
- Get a data slice (start small: 1 month of a 100-merchant sample).
- Map the procurement path with Koon.

---

## Failure-mode escape hatches


| Thing breaks                               | What to do                                                                                           |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------- |
| Warehouse is cold; first query is 30s      | "Serverless cold start — production warehouses stay warm." Move on.                                  |
| Pipeline shows a recent failure            | Click into it, show that the failure is gated by EXPECT — *that's the feature*.                      |
| Genie hallucinates a column                | Show the generated SQL, then show how you'd add a certified question. Pivot to dashboard.            |
| App shows "Loading…" too long              | Refresh once. If still hung — hit the same query in SQL Editor live. Don't pretend it didn't happen. |
| Daniel asks something niche you don't know | "Genuinely not sure — let me get back to you. Koon, do you have visibility there?" Never bluff.      |


## Pre-demo checklist (10 min before the call)

- Pipeline last run succeeded; click into it once to warm UI.
- Run **one** query in SQL Editor on the demo warehouse to warm it.
- Open dashboard, scroll once — confirm action queue has rows.
- Open Retention app — confirm strip plot renders, click one merchant.
- Open Forecast app — confirm KPIs show numbers (not "—"), forecast
chart renders.
- Open Genie space — fire one question to warm the cache.
- Have `_demo_todo.md` and `payments_lingo.md` open in a side window.

---

## What you're not going to demo (and why)

- **Bronze auto-loader live ingestion** — too slow, too granular for this audience.
- **Streaming tables** — covered conceptually in section 2; live streaming
doesn't add narrative weight in 40 minutes.
- **MLflow registry promotion UI** — covered in section 5; Daniel doesn't
care about the click flow, he cares that there's an audit trail.
- **The detailed metric view YAMLs** — too much code to read live. If asked,
open one in passing.

