# Revenue Forecast Explorer

A Databricks App for the NCR Voyix payments demo. Monthly-close forecasting,
segment drill-down, and scenario exploration for Daniel Bathke's finance team.

Replaces Daniel's current CSV-into-Excel workflow with a governed,
forecasted, scenario-capable view that mirrors the +/- 5% accuracy bar he
used at Global Payments.

## Screens

- **Summary cards** — MTD actual, projected month-end (with 90% confidence
  band), prior month actual, same-month-prior-year, with projected MoM and
  YoY deltas.
- **Control bar** — segment filter pills, macro-overlay toggle, scenario
  slider (-5% → +5% applied uniformly to the forecast).
- **Main forecast chart** — 24 months of monthly volume + 3-month forecast
  with confidence band. Divergence window (Feb–Jun 2025) shaded in red.
  Optional macro-index overlay on a secondary axis. Dashed reference line at
  last-actual month.
- **Segment small multiples** — one mini forecast chart per industry
  segment, shared y-axis so segment-level magnitude comparisons are honest.
- **Top movers** — three ranked tables: top merchants by trailing 30-day
  volume, top gainers, top decliners.

## Design principles

- Light theme, dark navy text, one monospace face for anything numeric.
- Line charts with confidence bands and dashed forecast segments; no bars,
  no gradients, no shadows (except the faintest tooltip).
- Every chart is hand-drawn SVG inside React components. `d3-scale` and
  `d3-shape` produce paths and scales; nothing from d3 touches the DOM.
- Design system = CSS custom properties + ~750 lines of hand-written CSS
  (imported from the retention app with small additions for forecast
  chart classes). No Tailwind, no component library.

## Architecture

```
apps/revenue_forecast_explorer/
├── app.yaml
├── app.py
├── requirements.txt
├── server/
│   ├── config.py            Dual-mode auth (profile locally, SP in-app)
│   ├── db.py                Statement-execution wrapper
│   └── routes/
│       ├── overview.py      GET /api/forecast/overview
│       └── movers.py        GET /api/forecast/top-movers
└── frontend/
    └── src/
        ├── index.css        Shared design system + forecast-chart CSS
        ├── types.ts
        ├── api.ts
        ├── lib/format.ts
        ├── components/
        │   ├── ForecastChart.tsx      hero chart
        │   ├── SegmentMultiples.tsx
        │   ├── MoversTable.tsx
        │   ├── SummaryCards.tsx
        │   ├── ControlBar.tsx
        │   └── Header.tsx
        └── pages/
            └── ForecastExplorer.tsx
```

## Data dependencies

All reads are from the `payments_demo` catalog:

- `gold.customer_health_metrics` — monthly aggregation for the history line
- `gold.revenue_forecast` — materialized `AI_FORECAST()` output (aggregate +
  per-segment, with 90% prediction bands)
- `gold.macro_indicators` — industry retail-sales/CPI indices for the overlay
- `gold.daily_merchant_volume` + `gold.merchant_profile` — top movers

The Lakeflow Pipeline needs to have populated `gold.revenue_forecast` before
this app has anything useful to show.

## Local development

### Backend

```bash
cd apps/revenue_forecast_explorer
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.txt

export DATABRICKS_PROFILE=DEFAULT
export DATABRICKS_WAREHOUSE_ID=<warehouse>
export PAYMENTS_CATALOG=payments_demo

uv run uvicorn app:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev              # vite on :5174, proxies /api to :8000
```

Note: port 5174 so it doesn't collide with the retention app's 5173 if both
are running locally.

## Deployment to Databricks Apps

```bash
cd frontend && npm run build && cd ..

databricks apps create revenue-forecast-explorer -p DEFAULT

databricks sync . /Users/$(whoami)/apps/revenue-forecast-explorer \
  --exclude node_modules \
  --exclude .venv \
  --exclude __pycache__ \
  --exclude "frontend/src" \
  --exclude "frontend/public" \
  -p DEFAULT

databricks apps deploy revenue-forecast-explorer \
  --source-code-path /Workspace/Users/$(whoami)/apps/revenue-forecast-explorer \
  -p DEFAULT
```

Then in the Databricks App UI, attach a **SQL warehouse** resource (sets
`DATABRICKS_WAREHOUSE_ID`). The service principal needs `USE CATALOG
payments_demo` and `SELECT` on `gold.*`. Redeploy after attaching so the
env var is picked up.
