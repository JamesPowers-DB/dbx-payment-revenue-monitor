-- Metric View: Daily Volume
-- Source: gold.daily_merchant_volume (per-merchant per-day rollup)
-- The time-series workhorse. Growth / period-over-period comparisons slice
-- cleanly here because measures are additive at the day grain.

CREATE OR REPLACE VIEW payments_demo.gold.mv_daily_volume
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Daily merchant volume metrics — powers time-series dashboards, MoM / YoY growth, forecasting baselines"
source: payments_demo.gold.daily_merchant_volume

joins:
  - name: merchant
    source: payments_demo.gold.merchant_profile
    on: source.merchant_id = merchant.merchant_id

dimensions:
  - name: Activity Date
    expr: source.activity_date

  - name: Activity Week
    expr: DATE_TRUNC('WEEK', source.activity_date)

  - name: Activity Month
    expr: DATE_TRUNC('MONTH', source.activity_date)

  - name: Activity Quarter
    expr: DATE_TRUNC('QUARTER', source.activity_date)

  - name: Day of Week
    expr: DATE_FORMAT(source.activity_date, 'EEEE')
    comment: "Monday, Tuesday, …"

  - name: Is Weekend
    expr: CASE WHEN DAYOFWEEK(source.activity_date) IN (1, 7) THEN TRUE ELSE FALSE END

  - name: Industry Segment
    expr: merchant.industry_segment

  - name: Industry Segment Detail
    expr: merchant.industry_segment_detail

  - name: Pricing Tier
    expr: merchant.pricing_tier

  - name: Merchant State
    expr: merchant.state

  - name: Contract Status
    expr: merchant.contract_status

  - name: Merchant
    expr: source.merchant_id

measures:
  - name: Gross Volume
    expr: SUM(source.gross_volume)

  - name: NCR Net Revenue
    expr: SUM(source.ncr_net_revenue)

  - name: Transaction Count
    expr: SUM(source.txn_count)

  - name: Approved Count
    expr: SUM(source.approved_count)

  - name: Held Batch Days
    expr: SUM(CASE WHEN source.any_batch_held THEN 1 ELSE 0 END)
    comment: "Count of (merchant, day) pairs where at least one batch was held"

  - name: Average Ticket
    expr: SUM(source.gross_volume) / NULLIF(SUM(source.txn_count), 0)

  - name: Active Merchants
    expr: COUNT(DISTINCT source.merchant_id)

  - name: Active Days
    expr: COUNT(DISTINCT source.activity_date)
$$;
