"""Build / update the NCR Voyix Payments Genie space.

Source of truth for:
  - Title / description / parent path / warehouse
  - Curated table list exposed to Genie
  - General instructions (model context, glossary, defaults)
  - Sample questions (chat starters, grouped by demo persona)
  - Trusted example_question_sqls (certified canonical SQL answers)

Deploy:
    python sql/genie/_build/build_genie_space.py

The script is idempotent: it lists existing spaces and PATCHes the one
whose title matches GENIE_SPACE_TITLE, otherwise POSTs a new space.

Underlying API:
    POST  /api/2.0/genie/spaces                      (create-space)
    PATCH /api/2.0/genie/spaces/{space_id}           (update-space)
The serialized_space JSON shape was reverse-engineered from
    databricks genie get-space <id> --include-serialized-space
on a known-good space.
"""

from __future__ import annotations

import json
import subprocess
import uuid
from typing import Any

# --------------------------------------------------------------------------------------
# Workspace + identity constants (mirror dashboards/_build/build_dashboards.py)
# --------------------------------------------------------------------------------------
PROFILE = "DEFAULT"
WAREHOUSE_ID = "e9b34f7a2e4b0561"             # Serverless Starter Warehouse
PARENT_PATH = "/Users/james.powers@databricks.com"

GENIE_SPACE_TITLE = "NCR Voyix — Payments Analytics"
GENIE_SPACE_DESCRIPTION = (
    "Natural-language analytics over NCR Voyix Payments — gross volume, "
    "NCR net revenue, customer attrition risk, held batches, and auth approval "
    "rates. Backed by the payments_demo gold layer (5 metric views + ML scores "
    "+ AI_FORECAST output). Daniel's monthly Excel readout, on tap."
)

# --------------------------------------------------------------------------------------
# Tables exposed to Genie.
# Lead with the 5 metric views — they encode the canonical metric definitions
# and let Genie answer 80% of questions without hand-rolled SQL.
# Supplementary gold tables are included only where the metric views can't reach
# (per-merchant ML probability, forecast confidence bands, merchant detail joins).
# --------------------------------------------------------------------------------------
TABLES: list[str] = [
    # Metric views — preferred surface
    "payments_demo.gold.mv_payments_core",
    "payments_demo.gold.mv_payments_auth",
    "payments_demo.gold.mv_customer_lifecycle",
    "payments_demo.gold.mv_risk_operational",
    "payments_demo.gold.mv_daily_volume",
    # Supplementary gold tables
    "payments_demo.gold.attrition_risk_scores",   # per-merchant ML probability + risk reasons
    "payments_demo.gold.revenue_forecast",        # AI_FORECAST() output with 90% bands
    "payments_demo.gold.merchant_profile",        # one row per merchant — needed for joins
]

# --------------------------------------------------------------------------------------
# General instructions: business context + glossary + defaults.
# Genie merges these into every prompt — keep tight, declarative, and actionable.
# --------------------------------------------------------------------------------------
GENERAL_INSTRUCTIONS = """\
You are an analytics assistant for NCR Voyix Payments. NCR Voyix runs a payment gateway and acquiring business serving ~10k merchants and ~70k stores. This space is consumed by three audiences: Daniel Bathke (Finance lead), Gerald Lannon (Risk/Retention), and the operations team. Answer in their vernacular.

PREFERRED TABLES — always reach for the metric views first:
- mv_payments_core: gross volume, NCR net revenue, transaction count, card-present share, fees. Use for revenue and volume questions.
- mv_payments_auth: auth approval rate, decline mix by response code. Use for authorization analysis.
- mv_customer_lifecycle: per-merchant lifecycle — active/closed counts, churn rate, at-risk counts, contract status, liquidated damages exposure.
- mv_risk_operational: held-batch counts, held funding withheld. Use for the daily batch-review workflow.
- mv_daily_volume: time-series workhorse for MoM/YoY/WoW growth questions.

SUPPLEMENTARY TABLES — only when metric views can't answer:
- attrition_risk_scores: per-merchant ML probability (0–1) + risk_tier (Low/Medium/High/Critical) + 3 human-readable risk_reasons. Use for "rank by attrition risk" or "why is this merchant at risk".
- revenue_forecast: AI_FORECAST() output with gross_volume_lower / gross_volume_upper at 90% confidence. Use for forward-looking projections.
- merchant_profile: one row per merchant — join here to get legal_name, contract_end_date, days_since_last_txn, latest_alert_tier when the metric views don't surface them.

GLOSSARY (use these terms verbatim in answers):
- "Gross volume" = total dollar amount of approved + settled transactions.
- "NCR net revenue" = NCR Voyix's share of processing fees (interchange + network markup). The headline finance KPI.
- "Card-present" / "CP" = transaction at a physical terminal. "Card-not-present" / "CNP" = ecommerce or keyed-in.
- "Industry segment" has two values: discretionary (restaurants, retail_apparel) vs non-discretionary (grocery, fuel, healthcare, utilities, services). The COVID-style stress dimension Daniel cares about.
- "Alert tier" comes from customer_health_metrics WoW% comparison: ok (<10% decline), monitor (≥10%), hold_batches (≥20%). hold_batches is the operational trigger to stop funding a merchant.
- "Attrition risk tier" comes from the ML model: Low (<10%), Medium (10–25%), High (25–50%), Critical (≥50%) probability of closing within 90 days.
- "Held batch" = a daily settlement batch that risk withheld funding on. Severe signal.

DEFAULTS (apply unless the user specifies otherwise):
- Time window: trailing 30 days.
- "This month" / "last month" = calendar month.
- Currency: USD, no scaling. Format large numbers with commas.
- For at-risk / churn questions, restrict to status = 'active' merchants.
- For ranking questions, default to top 10.

JOIN HINTS:
- merchant_id is the universal key across all gold tables.
- attrition_risk_scores → merchant_profile on merchant_id for legal_name + contract context.
- revenue_forecast.merchant_id maps to merchant_profile.merchant_id; aggregate-level forecasts have merchant_id = NULL.

DO NOT volunteer technical column names in answers — translate to glossary terms. Always include the time window in the answer phrasing.
"""

# --------------------------------------------------------------------------------------
# Sample questions — these appear as one-click chat starters in the Genie UI.
# Grouped here by demo persona for readability; the API treats them as a flat list.
# Keep at ~12–15 — too many overwhelms the start screen.
# --------------------------------------------------------------------------------------
SAMPLE_QUESTIONS: list[str] = [
    # Daniel — monthly close / revenue readout (replaces his Excel workflow)
    "What was NCR net revenue last month, broken out by industry segment?",
    "Show monthly gross volume for the last 12 months with month-over-month change",
    "Which 10 merchants contributed the most gross volume this quarter?",
    "Compare card-present vs card-not-present volume share by month for the last 6 months",
    "What's the average ticket size for restaurants vs retail apparel in the last 30 days?",

    # Gerald — risk / retention early warning
    "How many active merchants are currently in the hold_batches alert tier?",
    "List the top 20 merchants by attrition risk probability with their risk reasons",
    "Show active merchants whose contract ends in the next 90 days AND who are flagged hold_batches",
    "What is our total liquidated damages exposure across all at-risk active merchants?",
    "Which merchants had the largest week-over-week volume decline in the last 30 days?",

    # Ops — daily batch review + auth health
    "How many batches were held last week and how much funding was withheld?",
    "What's the held batch rate by industry segment for the last 30 days?",
    "Show authorization approval rate by industry segment for the last 30 days",
    "What are the top decline reasons in the last 7 days, ranked by attempt count?",

    # Forward-looking
    "Show projected NCR net revenue for the next 3 months with the 90% confidence band",
]

# --------------------------------------------------------------------------------------
# Trusted example_question_sqls — Genie treats these as certified canonical
# answers. When a user question matches one of these, Genie returns the SQL
# directly instead of hallucinating. Keep small (4–6) and high-value.
# --------------------------------------------------------------------------------------
EXAMPLE_QUESTION_SQLS: list[dict[str, str]] = [
    {
        "question": "What was NCR net revenue last month broken out by industry segment?",
        "sql": (
            "SELECT industry_segment, "
            "SUM(ncr_net_revenue) AS ncr_net_revenue, "
            "SUM(gross_amount)    AS gross_volume, "
            "COUNT(*)             AS transaction_count "
            "FROM payments_demo.gold.settled_transactions "
            "WHERE transaction_date >= DATE_TRUNC('MONTH', current_date()) - INTERVAL 1 MONTH "
            "  AND transaction_date <  DATE_TRUNC('MONTH', current_date()) "
            "GROUP BY industry_segment "
            "ORDER BY ncr_net_revenue DESC"
        ),
    },
    {
        "question": "Top 20 merchants by attrition risk with risk reasons",
        "sql": (
            "SELECT s.merchant_id, p.legal_name, p.industry_segment, p.industry_segment_detail, "
            "ROUND(s.risk_probability, 3) AS risk_probability, s.risk_tier, "
            "s.risk_reason_1, s.risk_reason_2, s.risk_reason_3, "
            "p.days_to_contract_end, p.liquidated_damages_amount "
            "FROM payments_demo.gold.attrition_risk_scores s "
            "JOIN payments_demo.gold.merchant_profile p USING (merchant_id) "
            "WHERE p.status = 'active' "
            "ORDER BY s.risk_probability DESC "
            "LIMIT 20"
        ),
    },
    {
        "question": "How many merchants are in the hold_batches alert tier right now?",
        "sql": (
            "SELECT industry_segment, "
            "COUNT(*) AS merchants_in_hold_batches, "
            "SUM(liquidated_damages_amount) AS liquidated_damages_exposure "
            "FROM payments_demo.gold.merchant_profile "
            "WHERE status = 'active' AND latest_alert_tier = 'hold_batches' "
            "GROUP BY industry_segment "
            "ORDER BY merchants_in_hold_batches DESC"
        ),
    },
    {
        "question": "Held batches and funding withheld in the last 7 days",
        "sql": (
            "SELECT batch_date, "
            "SUM(CASE WHEN is_held THEN 1 ELSE 0 END)             AS held_batch_count, "
            "SUM(CASE WHEN is_held THEN net_funded_amount ELSE 0 END) AS funding_withheld "
            "FROM payments_demo.gold.merchant_batches "
            "WHERE batch_date >= current_date() - INTERVAL 7 DAYS "
            "GROUP BY batch_date "
            "ORDER BY batch_date DESC"
        ),
    },
    {
        "question": "Authorization approval rate by industry segment last 30 days",
        "sql": (
            "SELECT industry_segment, "
            "SUM(CASE WHEN is_approved THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) AS approval_rate, "
            "COUNT(*) AS attempt_count "
            "FROM payments_demo.gold.transaction_attempts "
            "WHERE attempt_date >= current_date() - INTERVAL 30 DAYS "
            "GROUP BY industry_segment "
            "ORDER BY approval_rate DESC"
        ),
    },
    {
        "question": "Projected NCR net revenue for the next 3 months with confidence band",
        "sql": (
            "SELECT revenue_month, ncr_net_revenue, "
            "ncr_net_revenue_lower, ncr_net_revenue_upper, is_forecast "
            "FROM payments_demo.gold.revenue_forecast "
            "WHERE merchant_id IS NULL "
            "  AND revenue_month >= DATE_TRUNC('MONTH', current_date()) "
            "ORDER BY revenue_month"
        ),
    },
]


# --------------------------------------------------------------------------------------
# Serialization
# --------------------------------------------------------------------------------------
def _hex_id() -> str:
    """Genie expects 32-char hex IDs (UUIDs without dashes)."""
    return uuid.uuid4().hex


def build_serialized_space() -> str:
    """Assemble the serialized_space JSON string the API expects.

    The server validates a few sort orderings on this payload — every list
    of {id, ...} items must be sorted by id, and data_sources.tables must be
    sorted by identifier. We sort just before serializing so the source-of-truth
    lists above can stay in human-meaningful order.
    """
    sample_qs = sorted(
        ({"id": _hex_id(), "question": [q]} for q in SAMPLE_QUESTIONS),
        key=lambda x: x["id"],
    )
    text_instructions = sorted(
        [{"id": _hex_id(), "content": [GENERAL_INSTRUCTIONS]}],
        key=lambda x: x["id"],
    )
    example_sqls = sorted(
        ({"id": _hex_id(), "question": [e["question"]], "sql": [e["sql"]]}
         for e in EXAMPLE_QUESTION_SQLS),
        key=lambda x: x["id"],
    )
    payload: dict[str, Any] = {
        "version": 2,
        "config": {"sample_questions": sample_qs},
        "data_sources": {
            "tables": [{"identifier": t} for t in sorted(TABLES)],
        },
        "instructions": {
            "text_instructions": text_instructions,
            "example_question_sqls": example_sqls,
        },
    }
    return json.dumps(payload)


# --------------------------------------------------------------------------------------
# CLI wrapper (mirror dashboards/_build/build_dashboards.py pattern)
# --------------------------------------------------------------------------------------
def _run(cmd: list[str]) -> str:
    out = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if out.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\nstderr: {out.stderr}")
    return out.stdout


def find_existing(title: str) -> str | None:
    """Paginated list — workspace can have hundreds of spaces."""
    page_token = ""
    while True:
        path = "/api/2.0/genie/spaces"
        if page_token:
            path += f"?page_token={page_token}"
        page = json.loads(_run(["databricks", "api", "get", path, "-p", PROFILE]))
        for space in page.get("spaces", []):
            if space.get("title") == title:
                return space["space_id"]
        page_token = page.get("next_page_token") or ""
        if not page_token:
            return None


def create(serialized: str) -> str:
    payload = json.dumps({
        "warehouse_id": WAREHOUSE_ID,
        "serialized_space": serialized,
        "title": GENIE_SPACE_TITLE,
        "description": GENIE_SPACE_DESCRIPTION,
        "parent_path": PARENT_PATH,
    })
    out = _run(["databricks", "api", "post", "/api/2.0/genie/spaces",
                "-p", PROFILE, "--json", payload])
    space_id = json.loads(out)["space_id"]
    print(f"Created Genie space {space_id} ({GENIE_SPACE_TITLE})")
    return space_id


def update(space_id: str, serialized: str) -> None:
    payload = json.dumps({
        "serialized_space": serialized,
        "title": GENIE_SPACE_TITLE,
        "description": GENIE_SPACE_DESCRIPTION,
        "warehouse_id": WAREHOUSE_ID,
    })
    _run(["databricks", "api", "patch", f"/api/2.0/genie/spaces/{space_id}",
          "-p", PROFILE, "--json", payload])
    print(f"Updated Genie space {space_id} ({GENIE_SPACE_TITLE})")


def main() -> None:
    serialized = build_serialized_space()
    existing = find_existing(GENIE_SPACE_TITLE)
    if existing:
        update(existing, serialized)
        space_id = existing
    else:
        space_id = create(serialized)

    print(f"\nOpen: https://e2-demo-field-eng.cloud.databricks.com/genie/rooms/{space_id}")


if __name__ == "__main__":
    main()
