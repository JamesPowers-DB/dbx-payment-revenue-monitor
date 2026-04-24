# Retention Command Center

A Databricks App for the NCR Voyix payments demo. Attrition risk review,
retention actions, and daily triage for Gerald Lannon's risk team.

Operationalizes the manual Access-database workflow Daniel described on
the discovery call: surface at-risk merchants ranked by model probability,
expose batch holds + liquidated-damages exposure, and let the team trigger
hold / flag / assign actions inline.

## Screens

- **Summary cards** — total scored, at-risk count, critical count, total
  liquidated-damages exposure (the $ size of the retention opportunity).
- **Strip plot** — one dot per active merchant across the probability axis,
  jittered for readability, reference line at P = 0.50. Hover for tooltip,
  click to drill down.
- **Small multiples** — at-risk count over the last 30 days, one mini panel
  per industry segment. Shared y-axis so comparisons are honest.
- **Merchant list** — sortable, tier-filterable, with an inline 90-day
  volume sparkline per row (red dots on days a batch was held).
- **Merchant detail** — facts grid, 90-day volume, ranked risk signals,
  and three action buttons (hold batches / flag / assign rep).

## Design principles

- Light theme, dark navy text, one monospace face for anything numeric.
- Strip plots instead of bar charts; small multiples over single big charts.
- Every chart is hand-drawn SVG inside React components. `d3-scale` and
  `d3-shape` do the math (scales, line/area generators); **nothing** from d3
  touches the DOM.
- Design system = ~14 CSS custom properties + hand-written CSS in
  `frontend/src/index.css`. No CSS-in-JS, no Tailwind, no component library.
- Reference ticks (dashed verticals) show what "good" looks like at a glance.
- Aggressive whitespace, tiny muted labels, no gradients, no shadows except
  the faintest tooltip.

## Architecture

```
apps/retention_command_center/
├── app.yaml                     Databricks App config
├── app.py                       FastAPI entry — serves /api + frontend/dist
├── requirements.txt
├── server/
│   ├── config.py                Dual-mode auth (profile locally, SP in-app)
│   ├── db.py                    Statement-execution wrapper (SDK)
│   └── routes/
│       ├── overview.py          GET  /api/overview
│       ├── merchants.py         GET  /api/merchants           list + filter
│       │                        GET  /api/merchants/{id}      detail + 90d volume
│       └── actions.py           POST /api/merchants/{id}/action
└── frontend/                    Vite + React + TypeScript, no UI library
    └── src/
        ├── index.css            design system (~450 lines)
        ├── types.ts
        ├── api.ts
        ├── lib/                 format + tier helpers
        ├── components/
        │   ├── StripPlot.tsx    hand-drawn SVG
        │   ├── Sparkline.tsx    hand-drawn SVG
        │   ├── SmallMultiples.tsx
        │   ├── MerchantList.tsx
        │   ├── MerchantDetail.tsx
        │   ├── SummaryCards.tsx
        │   └── Header.tsx
        └── pages/
            └── CommandCenter.tsx
```

## Data dependencies

All reads are from the `payments_demo` catalog:

- `gold.attrition_risk_scores` — model output (Champion `payments_demo.ml.attrition_risk`)
- `gold.customer_health_metrics` — segment time series for small multiples
- `gold.merchant_profile` — contract + lifetime aggregates
- `gold.daily_merchant_volume` — per-row sparklines and the detail chart

The Lakeflow Pipeline + attrition-scoring job must run before the app has
anything to show.

## Local development

### Backend

```bash
cd apps/retention_command_center
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.txt

export DATABRICKS_PROFILE=DEFAULT           # or your workspace profile
export DATABRICKS_WAREHOUSE_ID=<warehouse>  # from `databricks warehouses list`
export PAYMENTS_CATALOG=payments_demo

uv run uvicorn app:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev                                 # vite on :5173, proxies /api to :8000
```

## Deployment to Databricks Apps

```bash
# Build the frontend
cd frontend && npm run build && cd ..

# Create the app (once)
databricks apps create retention-command-center -p DEFAULT

# Sync source, excluding node_modules and .venv
databricks sync . /Users/$(whoami)/apps/retention-command-center \
  --exclude node_modules \
  --exclude .venv \
  --exclude __pycache__ \
  --exclude "frontend/src" \
  --exclude "frontend/public" \
  -p DEFAULT

# Deploy
databricks apps deploy retention-command-center \
  --source-code-path /Workspace/Users/$(whoami)/apps/retention-command-center \
  -p DEFAULT
```

Then in the Databricks App UI, attach:

- A **SQL warehouse** resource (sets `DATABRICKS_WAREHOUSE_ID`).
- The service principal needs `USE CATALOG payments_demo` and `SELECT` on
  `gold.*`.

Redeploy after attaching the warehouse so the env var is picked up.
