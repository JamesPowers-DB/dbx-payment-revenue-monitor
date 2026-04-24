-- Metric View: Risk Operational
-- Source: gold.merchant_batches (one row per merchant × batch_date)
-- For the risk/retention team's daily batch-review workflow —
-- held batches, funding-hold dollars, by segment / contract window.

CREATE OR REPLACE VIEW payments_demo.gold.mv_risk_operational
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Operational risk KPIs — held-batch counts, funding held, volume by hold status"
source: payments_demo.gold.merchant_batches

dimensions:
  - name: Batch Date
    expr: source.batch_date

  - name: Batch Month
    expr: DATE_TRUNC('MONTH', source.batch_date)

  - name: Hold Status
    expr: source.hold_status
    comment: "normal or held"

  - name: Industry Segment
    expr: source.industry_segment

  - name: Industry Segment Detail
    expr: source.industry_segment_detail

  - name: Pricing Tier
    expr: source.pricing_tier

  - name: Merchant State
    expr: source.merchant_state

  - name: Merchant
    expr: source.merchant_id

  - name: Merchant Legal Name
    expr: source.legal_name

measures:
  - name: Batch Count
    expr: COUNT(1)

  - name: Held Batch Count
    expr: SUM(CASE WHEN source.is_held THEN 1 ELSE 0 END)

  - name: Held Batch Rate
    expr: SUM(CASE WHEN source.is_held THEN 1 ELSE 0 END) / NULLIF(COUNT(1), 0)

  - name: Batched Gross Volume
    expr: SUM(source.gross_amount)

  - name: Held Gross Volume
    expr: SUM(CASE WHEN source.is_held THEN source.gross_amount ELSE 0 END)
    comment: "Dollars in batches that were held — the $ value of the risk-team review queue"

  - name: Held Funding Withheld
    expr: SUM(CASE WHEN source.is_held THEN source.net_funded_amount ELSE 0 END)
    comment: "Net funding withheld from merchants in held batches"

  - name: Average Batch Size
    expr: SUM(source.gross_amount) / NULLIF(COUNT(1), 0)

  - name: Transactions per Batch
    expr: SUM(source.transaction_count) / NULLIF(COUNT(1), 0)

  - name: Active Merchants Batching
    expr: COUNT(DISTINCT source.merchant_id)
$$;
