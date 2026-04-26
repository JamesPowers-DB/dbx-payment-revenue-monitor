"""Build + deploy the NCR Voyix narrative dashboard.

One dashboard, one story:
  1) Hero KPIs frame "are we hitting the number?"
  2) Trend + segment variance show *where* the gap is
  3) Action queue says *what to do about it*, by priority

Action logic is SQL-driven — change the CASE expression in `_action_queue_cte`
and redeploy.

Run:
    python dashboards/_build/build_dashboards.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import uuid
from dataclasses import dataclass, field
from typing import Any

PROFILE = "DEFAULT"
WAREHOUSE_ID = "e9b34f7a2e4b0561"           # Serverless Starter Warehouse
PARENT_PATH = "/Users/james.powers@databricks.com"

# Dashboards superseded by the unified narrative dashboard.
LEGACY_DASHBOARD_NAMES = [
    "NCR Voyix — Executive Revenue Readout",
    "NCR Voyix — Customer Health & Attrition Monitor",
    "NCR Voyix — Payments Operations Overview",
]
UNIFIED_DASHBOARD_NAME = "NCR Voyix — Revenue & Action Center"

DEFAULT_COLORS = [
    "#FFAB00", "#00A972", "#FF3621", "#8BCAE7",
    "#AB4057", "#99DDB4", "#FCA4A1", "#919191", "#BF7080",
]


# ---------------------------------------------------------------------------
# Databricks API helpers
# ---------------------------------------------------------------------------

def _run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{res.stderr}")
    return res.stdout


def execute_sql(sql: str) -> dict:
    payload = json.dumps({
        "statement": sql,
        "warehouse_id": WAREHOUSE_ID,
        "wait_timeout": "30s",
    })
    return json.loads(_run(
        ["databricks", "api", "post", "/api/2.0/sql/statements",
         "-p", PROFILE, "--json", payload]
    ))


def lakeview_create(display_name: str, serialized: str) -> dict:
    payload = json.dumps({
        "display_name": display_name,
        "warehouse_id": WAREHOUSE_ID,
        "parent_path": PARENT_PATH,
        "serialized_dashboard": serialized,
    })
    return json.loads(_run(
        ["databricks", "api", "post", "/api/2.0/lakeview/dashboards",
         "-p", PROFILE, "--json", payload]
    ))


def lakeview_update(dashboard_id: str, display_name: str, serialized: str) -> dict:
    payload = json.dumps({
        "display_name": display_name,
        "serialized_dashboard": serialized,
    })
    return json.loads(_run(
        ["databricks", "api", "patch", f"/api/2.0/lakeview/dashboards/{dashboard_id}",
         "-p", PROFILE, "--json", payload]
    ))


def lakeview_trash(dashboard_id: str) -> None:
    _run(["databricks", "api", "delete",
          f"/api/2.0/lakeview/dashboards/{dashboard_id}",
          "-p", PROFILE])


def lakeview_list() -> list[dict]:
    """Paginated list of every dashboard the caller can see."""
    out: list[dict] = []
    token: str | None = None
    while True:
        path = "/api/2.0/lakeview/dashboards?page_size=200"
        if token:
            path += f"&page_token={token}"
        page = json.loads(_run(["databricks", "api", "get", path, "-p", PROFILE]))
        out.extend(page.get("dashboards", []))
        token = page.get("next_page_token")
        if not token:
            return out


_LIST_CACHE: list[dict] | None = None


def all_dashboards() -> list[dict]:
    """Cached, paginated workspace dashboard list."""
    global _LIST_CACHE
    if _LIST_CACHE is None:
        _LIST_CACHE = lakeview_list()
    return _LIST_CACHE


def find_existing(name: str) -> str | None:
    for d in all_dashboards():
        if d.get("display_name") == name:
            return d.get("dashboard_id")
    return None


# ---------------------------------------------------------------------------
# Builder primitives
# ---------------------------------------------------------------------------

def gen_id() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class Dashboard:
    name: str
    datasets: list[dict] = field(default_factory=list)
    pages: list[dict] = field(default_factory=list)

    def add_dataset(self, dsname: str, display: str, sql: str) -> str:
        self.datasets.append({
            "name": dsname,
            "displayName": display,
            "queryLines": [sql],
        })
        return dsname

    def new_page(self, display: str) -> dict:
        page = {
            "name": gen_id(),
            "displayName": display,
            "pageType": "PAGE_TYPE_CANVAS",
            "layout": [],
        }
        self.pages.append(page)
        return page

    def serialize(self) -> str:
        return json.dumps({
            "datasets": self.datasets,
            "pages": self.pages,
            "uiSettings": {
                "theme": {"widgetHeaderAlignment": "ALIGNMENT_UNSPECIFIED"},
                "applyModeEnabled": False,
            },
        })


def text_widget(name: str, lines: list[str], pos: dict) -> dict:
    return {
        "widget": {"name": name, "multilineTextboxSpec": {"lines": lines}},
        "position": pos,
    }


def counter_pre_aggregated(name: str, dataset: str, field_name: str, title: str,
                           pos: dict) -> dict:
    return {
        "widget": {
            "name": name,
            "queries": [{
                "name": "main_query",
                "query": {
                    "datasetName": dataset,
                    "fields": [{"name": field_name, "expression": f"`{field_name}`"}],
                    "disaggregated": True,
                },
            }],
            "spec": {
                "version": 2,
                "widgetType": "counter",
                "encodings": {
                    "value": {"fieldName": field_name, "displayName": title},
                },
                "frame": {"showTitle": True, "title": title},
            },
        },
        "position": pos,
    }


def line_chart(name: str, dataset: str, x: str, x_expr: str, y: str, y_expr: str,
               color: str | None, color_expr: str | None, title: str, pos: dict,
               x_display: str = "", y_display: str = "", color_display: str = "") -> dict:
    fields = [
        {"name": x, "expression": x_expr},
        {"name": y, "expression": y_expr},
    ]
    encodings = {
        "x": {"fieldName": x, "scale": {"type": "temporal"}, "displayName": x_display or x},
        "y": {"fieldName": y, "scale": {"type": "quantitative"}, "displayName": y_display or y},
    }
    if color:
        fields.append({"name": color, "expression": color_expr})
        encodings["color"] = {"fieldName": color, "scale": {"type": "categorical"},
                              "displayName": color_display or color}
    return {
        "widget": {
            "name": name,
            "queries": [{
                "name": "main_query",
                "query": {"datasetName": dataset, "fields": fields, "disaggregated": False},
            }],
            "spec": {
                "version": 3,
                "widgetType": "line",
                "encodings": encodings,
                "frame": {"showTitle": True, "title": title},
                "mark": {"colors": DEFAULT_COLORS},
            },
        },
        "position": pos,
    }


def bar_chart(name: str, dataset: str, x: str, x_expr: str, y: str, y_expr: str,
              color: str | None, color_expr: str | None, title: str, pos: dict,
              x_display: str = "", y_display: str = "", color_display: str = "",
              sort_descending: bool = False, sort_ascending: bool = False) -> dict:
    fields = [
        {"name": x, "expression": x_expr},
        {"name": y, "expression": y_expr},
    ]
    x_scale: dict[str, Any] = {"type": "categorical"}
    if sort_descending:
        x_scale["sort"] = {"by": "y-reversed"}
    elif sort_ascending:
        x_scale["sort"] = {"by": "y"}
    encodings = {
        "x": {"fieldName": x, "scale": x_scale, "displayName": x_display or x},
        "y": {"fieldName": y, "scale": {"type": "quantitative"}, "displayName": y_display or y},
        "label": {"show": False},
    }
    if color:
        fields.append({"name": color, "expression": color_expr})
        encodings["color"] = {"fieldName": color, "scale": {"type": "categorical"},
                              "displayName": color_display or color}
    return {
        "widget": {
            "name": name,
            "queries": [{
                "name": "main_query",
                "query": {"datasetName": dataset, "fields": fields, "disaggregated": False},
            }],
            "spec": {
                "version": 3,
                "widgetType": "bar",
                "encodings": encodings,
                "frame": {"showTitle": True, "title": title},
                "mark": {"colors": DEFAULT_COLORS},
            },
        },
        "position": pos,
    }


def table_widget(name: str, dataset: str, columns: list[tuple[str, str]],
                 title: str, pos: dict) -> dict:
    fields = [{"name": col, "expression": f"`{col}`"} for col, _ in columns]
    enc_columns = [{"fieldName": col, "displayName": disp} for col, disp in columns]
    return {
        "widget": {
            "name": name,
            "queries": [{
                "name": "main_query",
                "query": {"datasetName": dataset, "fields": fields, "disaggregated": True},
            }],
            "spec": {
                "version": 2,
                "widgetType": "table",
                "encodings": {"columns": enc_columns},
                "frame": {"showTitle": True, "title": title},
            },
        },
        "position": pos,
    }


# ---------------------------------------------------------------------------
# Action-queue logic — single source of truth for "what to do".
# ---------------------------------------------------------------------------

# Inlined into multiple datasets. Keep as one block so the rules stay in lock-step.
ACTION_QUEUE_CTE = """
action_queue AS (
  SELECT
    p.merchant_id,
    p.legal_name,
    p.industry_segment,
    p.industry_segment_detail,
    p.state,
    p.contract_status,
    p.days_to_contract_end,
    p.liquidated_damages_amount,
    p.latest_gross_volume_30d,
    p.latest_alert_tier,
    p.latest_wow_change_pct,
    p.latest_mom_change_pct,
    p.days_since_last_txn,
    s.risk_tier,
    s.attrition_probability,
    s.risk_reason_1,
    CASE
      WHEN s.risk_tier = 'Critical' AND p.latest_alert_tier = 'hold_batches' THEN 1
      WHEN p.latest_alert_tier = 'hold_batches'                              THEN 2
      WHEN s.risk_tier = 'Critical'                                          THEN 3
      WHEN s.risk_tier = 'High' AND p.days_to_contract_end <= 90             THEN 4
      WHEN p.latest_alert_tier = 'monitor'                                   THEN 5
      WHEN s.risk_tier = 'High'                                              THEN 6
      WHEN p.days_since_last_txn > 14                                        THEN 7
    END AS action_priority,
    CASE
      WHEN s.risk_tier = 'Critical' AND p.latest_alert_tier = 'hold_batches'
        THEN 'Hold batches NOW — combined ML+rule trigger'
      WHEN p.latest_alert_tier = 'hold_batches'
        THEN 'Hold batches today — >=20% WoW decline'
      WHEN s.risk_tier = 'Critical'
        THEN 'Escalate to retention — Critical ML risk'
      WHEN s.risk_tier = 'High' AND p.days_to_contract_end <= 90
        THEN 'Schedule retention call — contract expires soon'
      WHEN p.latest_alert_tier = 'monitor'
        THEN 'Monitor — >=10% WoW decline'
      WHEN s.risk_tier = 'High'
        THEN 'Watchlist — High ML risk'
      WHEN p.days_since_last_txn > 14
        THEN 'Confirm operational status — no transactions in 14d'
    END AS recommended_action
  FROM payments_demo.gold.merchant_profile p
    LEFT JOIN payments_demo.gold.attrition_risk_scores s USING (merchant_id)
  WHERE p.status = 'active'
)
""".strip()


# ---------------------------------------------------------------------------
# Unified dashboard
# ---------------------------------------------------------------------------

def build_unified() -> Dashboard:
    d = Dashboard(UNIFIED_DASHBOARD_NAME)

    d.add_dataset("hero", "Hero KPIs", f"""
        WITH cur_month AS (
          SELECT
            SUM(ncr_net_revenue) AS ncr_net_revenue_mtd,
            SUM(gross_volume)    AS gross_volume_mtd
          FROM payments_demo.gold.daily_merchant_volume
          WHERE activity_date >= date_trunc('MONTH', current_date())
        ),
        prior_month AS (
          SELECT
            SUM(ncr_net_revenue) AS ncr_net_revenue_prior
          FROM payments_demo.gold.daily_merchant_volume
          WHERE activity_date >= add_months(date_trunc('MONTH', current_date()), -1)
            AND activity_date <  date_trunc('MONTH', current_date())
        ),
        next_forecast AS (
          SELECT forecast_gross_volume AS next_month_forecast
          FROM payments_demo.gold.revenue_forecast
          WHERE industry_segment = 'all' AND NOT is_history
          ORDER BY revenue_month
          LIMIT 1
        ),
        {ACTION_QUEUE_CTE}
        SELECT
          c.ncr_net_revenue_mtd,
          c.ncr_net_revenue_mtd / NULLIF(p.ncr_net_revenue_prior, 0) - 1            AS mom_revenue_growth,
          f.next_month_forecast,
          (SELECT COUNT(*) FROM action_queue WHERE recommended_action IS NOT NULL)  AS merchants_needing_action,
          (SELECT SUM(liquidated_damages_amount) FROM action_queue
            WHERE recommended_action IS NOT NULL)                                   AS at_risk_liquidated_damages,
          (SELECT COUNT(*) FROM action_queue WHERE action_priority IN (1,2))        AS hold_batches_today
        FROM cur_month c
        CROSS JOIN prior_month p
        CROSS JOIN next_forecast f
    """.strip())

    d.add_dataset("trend", "Gross volume — actual + 3mo forecast by segment", """
        SELECT
          revenue_month,
          industry_segment,
          forecast_gross_volume AS gross_volume,
          CASE WHEN is_history THEN 'Actual' ELSE 'Forecast' END AS series
        FROM payments_demo.gold.revenue_forecast
        WHERE industry_segment != 'all'
          AND revenue_month >= add_months(current_date(), -12)
    """.strip())

    d.add_dataset("segment_variance", "Last 30d vs prior 30d by segment_detail", """
        WITH cur AS (
          SELECT m.industry_segment_detail, SUM(v.gross_volume) AS cur_volume
          FROM payments_demo.gold.daily_merchant_volume v
            JOIN payments_demo.gold.merchant_profile m USING (merchant_id)
          WHERE v.activity_date >= date_sub(current_date(), 30)
          GROUP BY m.industry_segment_detail
        ),
        prior AS (
          SELECT m.industry_segment_detail, SUM(v.gross_volume) AS prior_volume
          FROM payments_demo.gold.daily_merchant_volume v
            JOIN payments_demo.gold.merchant_profile m USING (merchant_id)
          WHERE v.activity_date >= date_sub(current_date(), 60)
            AND v.activity_date <  date_sub(current_date(), 30)
          GROUP BY m.industry_segment_detail
        )
        SELECT
          c.industry_segment_detail,
          c.cur_volume,
          p.prior_volume,
          c.cur_volume - p.prior_volume                          AS variance_amount,
          c.cur_volume / NULLIF(p.prior_volume, 0) - 1           AS variance_pct
        FROM cur c JOIN prior p USING (industry_segment_detail)
    """.strip())

    d.add_dataset("action_summary", "Merchants & LD $ by recommended action", f"""
        WITH {ACTION_QUEUE_CTE}
        SELECT
          recommended_action,
          action_priority,
          COUNT(*)                                AS merchants,
          SUM(liquidated_damages_amount)          AS liquidated_damages
        FROM action_queue
        WHERE recommended_action IS NOT NULL
        GROUP BY recommended_action, action_priority
        ORDER BY action_priority
    """.strip())

    d.add_dataset("action_queue", "Action queue — sorted by priority", f"""
        WITH {ACTION_QUEUE_CTE}
        SELECT
          recommended_action,
          legal_name                                       AS merchant,
          industry_segment_detail                          AS segment,
          state,
          ROUND(latest_gross_volume_30d, 0)                AS volume_30d,
          ROUND(latest_wow_change_pct, 1)                  AS wow_change_pct,
          ROUND(latest_mom_change_pct, 1)                  AS mom_change_pct,
          COALESCE(risk_tier, '—')                         AS ml_risk_tier,
          ROUND(COALESCE(attrition_probability, 0), 3)     AS ml_probability,
          days_since_last_txn,
          days_to_contract_end,
          liquidated_damages_amount,
          COALESCE(risk_reason_1, '—')                     AS top_risk_reason
        FROM action_queue
        WHERE recommended_action IS NOT NULL
        ORDER BY action_priority, liquidated_damages_amount DESC
    """.strip())

    page = d.new_page("Overview")
    page["layout"] += [
        # =================================================================
        # Top — what this dashboard is, how to use it
        # =================================================================
        text_widget("title", ["## NCR Voyix — Revenue & Action Center"],
                    {"x": 0, "y": 0, "width": 6, "height": 1}),
        text_widget("hook",
                    ["**Are we hitting the number?** Where's the gap, and which merchants need action *today*."],
                    {"x": 0, "y": 1, "width": 6, "height": 1}),
        text_widget("about-1",
                    ["This dashboard tells one story in three sections. **§1 Revenue posture** shows top-line revenue and how many merchants need attention. **§2 Where the gap is** dissects revenue across segments to localize it. **§3 Action queue** ranks every at-risk merchant by what to do next."],
                    {"x": 0, "y": 2, "width": 6, "height": 2}),
        text_widget("about-2",
                    ["**Refresh:** daily from `payments_demo.gold.*` (pipeline runs at 06:00 ET). **Source of truth for action rules:** `dashboards/_build/build_dashboards.py → ACTION_QUEUE_CTE`. Edit the CASE rules and redeploy to change which merchants surface here."],
                    {"x": 0, "y": 4, "width": 6, "height": 1}),

        # =================================================================
        # §1 Revenue posture — hero KPIs
        # =================================================================
        text_widget("hero-header",
                    ["### §1 Revenue posture — are we on plan?"],
                    {"x": 0, "y": 5, "width": 6, "height": 1}),
        text_widget("hero-desc",
                    ["**Top row:** month-to-date net revenue, MoM growth %, and the AI_FORECAST() projection for next month — three numbers that answer *\"are we tracking?\"*. **Bottom row:** how many merchants need a touch from the retention team, the dollar value of liquidated damages tied to those merchants (the retention pipeline), and how many require batches held *today* under Daniel's ≥20% WoW rule."],
                    {"x": 0, "y": 6, "width": 6, "height": 2}),
        # Hero row 1 — revenue posture
        counter_pre_aggregated("kpi-net-rev-mtd", "hero", "ncr_net_revenue_mtd",
                               "NCR Net Revenue (MTD)",
                               {"x": 0, "y": 8, "width": 2, "height": 3}),
        counter_pre_aggregated("kpi-mom-growth", "hero", "mom_revenue_growth",
                               "MoM Net Revenue Growth",
                               {"x": 2, "y": 8, "width": 2, "height": 3}),
        counter_pre_aggregated("kpi-next-forecast", "hero", "next_month_forecast",
                               "Next-Month Forecast (Gross Volume)",
                               {"x": 4, "y": 8, "width": 2, "height": 3}),
        # Hero row 2 — action posture
        counter_pre_aggregated("kpi-needs-action", "hero", "merchants_needing_action",
                               "Merchants Needing Action",
                               {"x": 0, "y": 11, "width": 2, "height": 3}),
        counter_pre_aggregated("kpi-ld-exposure", "hero", "at_risk_liquidated_damages",
                               "At-Risk Liquidated Damages $",
                               {"x": 2, "y": 11, "width": 2, "height": 3}),
        counter_pre_aggregated("kpi-hold-today", "hero", "hold_batches_today",
                               "Hold-Batches Today",
                               {"x": 4, "y": 11, "width": 2, "height": 3}),

        # =================================================================
        # §2 Where revenue is going
        # =================================================================
        text_widget("trend-header",
                    ["### §2 Where revenue is going"],
                    {"x": 0, "y": 14, "width": 6, "height": 1}),
        text_widget("trend-desc",
                    ["**12 months of actual gross volume by segment plus the next 3 months from `gold.revenue_forecast` (AI_FORECAST output).** Discretionary vs non-discretionary often diverge in stress windows — Daniel's COVID example (discretionary down, non-discretionary up). Watch where the lines fan apart and whether forecasts continue the trend."],
                    {"x": 0, "y": 15, "width": 6, "height": 2}),
        line_chart("trend-line", "trend",
                   x="revenue_month", x_expr="`revenue_month`",
                   y="sum(gross_volume)", y_expr="SUM(`gross_volume`)",
                   color="industry_segment", color_expr="`industry_segment`",
                   title="Gross Volume — Actual + Forecast by Segment",
                   pos={"x": 0, "y": 17, "width": 6, "height": 6},
                   x_display="Month", y_display="Gross Volume", color_display="Segment"),
        text_widget("variance-desc",
                    ["**Last 30 days vs prior 30 days, by segment detail.** Sorted ascending so the worst-performing segments sit at the left. A deeply negative bar is the segment to investigate first — pair it with the action queue below."],
                    {"x": 0, "y": 23, "width": 6, "height": 2}),
        bar_chart("variance-bar", "segment_variance",
                  x="industry_segment_detail", x_expr="`industry_segment_detail`",
                  y="sum(variance_amount)", y_expr="SUM(`variance_amount`)",
                  color=None, color_expr=None,
                  title="$ Variance by Segment Detail (negative = below trailing month)",
                  pos={"x": 0, "y": 25, "width": 6, "height": 5},
                  x_display="Segment", y_display="Volume Variance ($)",
                  sort_ascending=True),

        # =================================================================
        # §3 Action queue — what to do today
        # =================================================================
        text_widget("action-header",
                    ["### §3 Action queue — what to do today"],
                    {"x": 0, "y": 30, "width": 6, "height": 1}),
        text_widget("action-desc",
                    ["Every active merchant with a triggering condition gets exactly **one** recommended action, chosen by priority. Severity decreases left-to-right in the priority key below. The two charts split the queue by **count** (workload) and **liquidated damages exposure** ($ value of the retention pipeline)."],
                    {"x": 0, "y": 31, "width": 6, "height": 2}),
        text_widget("priority-key-1",
                    ["**Priority key (lower number = more urgent):**"],
                    {"x": 0, "y": 33, "width": 6, "height": 1}),
        text_widget("priority-key-2",
                    ["**1.** Hold batches NOW — ML Critical *and* ≥20% WoW decline · **2.** Hold batches today — ≥20% WoW decline · **3.** Escalate to retention — ML Critical · **4.** Schedule retention call — ML High *and* ≤90 days to contract end"],
                    {"x": 0, "y": 34, "width": 6, "height": 2}),
        text_widget("priority-key-3",
                    ["**5.** Monitor — ≥10% WoW decline · **6.** Watchlist — ML High · **7.** Confirm operational status — no transactions in 14 days"],
                    {"x": 0, "y": 36, "width": 6, "height": 1}),
        bar_chart("action-counts", "action_summary",
                  x="recommended_action", x_expr="`recommended_action`",
                  y="sum(merchants)", y_expr="SUM(`merchants`)",
                  color=None, color_expr=None,
                  title="Merchants by Recommended Action",
                  pos={"x": 0, "y": 37, "width": 3, "height": 5},
                  x_display="Action", y_display="Merchants", sort_descending=True),
        bar_chart("action-ld", "action_summary",
                  x="recommended_action", x_expr="`recommended_action`",
                  y="sum(liquidated_damages)", y_expr="SUM(`liquidated_damages`)",
                  color=None, color_expr=None,
                  title="Liquidated Damages $ by Recommended Action",
                  pos={"x": 3, "y": 37, "width": 3, "height": 5},
                  x_display="Action", y_display="Liquidated Damages $",
                  sort_descending=True),
        text_widget("table-desc",
                    ["**Full action queue, priority order then liquidated damages descending.** Columns: action, merchant, segment, recent volume + WoW/MoM trend, ML risk tier and probability, days since last transaction, days to contract end (negotiation leverage), and the top ML risk reason. Once the Retention Command Center app is deployed, this table will deep-link into a per-merchant action page."],
                    {"x": 0, "y": 42, "width": 6, "height": 2}),
        table_widget("action-table", "action_queue",
                     columns=[
                         ("recommended_action",        "Recommended Action"),
                         ("merchant",                  "Merchant"),
                         ("segment",                   "Segment"),
                         ("state",                     "State"),
                         ("volume_30d",                "Volume 30d"),
                         ("wow_change_pct",            "WoW %"),
                         ("mom_change_pct",            "MoM %"),
                         ("ml_risk_tier",              "ML Risk"),
                         ("ml_probability",            "ML Prob"),
                         ("days_since_last_txn",       "Days Since Txn"),
                         ("days_to_contract_end",      "Days to Contract End"),
                         ("liquidated_damages_amount", "Liquidated Damages $"),
                         ("top_risk_reason",           "Top Risk Reason"),
                     ],
                     title="Action Queue (priority order)",
                     pos={"x": 0, "y": 44, "width": 6, "height": 10}),
    ]
    return d


# ---------------------------------------------------------------------------
# Validation + deploy
# ---------------------------------------------------------------------------

def validate(dashboard: Dashboard) -> bool:
    print(f"\n=== Validating: {dashboard.name} ===")
    ok = True
    for ds in dashboard.datasets:
        sql = ds["queryLines"][0]
        print(f"  · {ds['name']:<22}", end=" ", flush=True)
        try:
            r = execute_sql(sql)
        except Exception as e:                                  # noqa: BLE001
            print(f"FAIL {e}")
            ok = False
            continue
        state = r.get("status", {}).get("state", "?")
        if state != "SUCCEEDED":
            err = r.get("status", {}).get("error", {}).get("message", "unknown")[:400]
            print(f"FAIL [{state}] {err}")
            ok = False
        else:
            n = r.get("manifest", {}).get("total_row_count", "?")
            print(f"ok ({n} rows)")
    return ok


def deploy(dashboard: Dashboard) -> str:
    serialized = dashboard.serialize()
    existing = find_existing(dashboard.name)
    if existing:
        lakeview_update(existing, dashboard.name, serialized)
        print(f"Updated dashboard: {dashboard.name} ({existing})")
        return existing
    r = lakeview_create(dashboard.name, serialized)
    did = r.get("dashboard_id", "?")
    print(f"Created dashboard: {dashboard.name} ({did})")
    return did


def trash_legacy() -> None:
    targets = {name: None for name in LEGACY_DASHBOARD_NAMES}
    for d in all_dashboards():
        n = d.get("display_name")
        if n in targets and d.get("lifecycle_state") != "TRASHED":
            targets[n] = d.get("dashboard_id")
    for name, did in targets.items():
        if did:
            try:
                lakeview_trash(did)
                print(f"Trashed legacy dashboard: {name} ({did})")
            except RuntimeError as e:
                print(f"  ! could not trash {name}: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str]) -> int:
    skip_legacy = "--keep-legacy" in argv
    d = build_unified()
    if not validate(d):
        print("validation failed — not deploying")
        return 1
    deploy(d)
    if not skip_legacy:
        trash_legacy()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
