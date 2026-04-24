-- Metric View: Customer Lifecycle
-- Source: gold.merchant_profile (one row per merchant)
-- Drives customer counts, churn rate, cohort analysis, at-risk counts.
-- Measures are defined so they safely re-aggregate across any dimension grain.

CREATE OR REPLACE VIEW payments_demo.gold.mv_customer_lifecycle
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Merchant-level KPIs — active/closed counts, churn rate, tenure, at-risk counts, cohorts"
source: payments_demo.gold.merchant_profile

dimensions:
  - name: Industry Segment
    expr: source.industry_segment

  - name: Industry Segment Detail
    expr: source.industry_segment_detail

  - name: Pricing Tier
    expr: source.pricing_tier

  - name: Merchant State
    expr: source.state

  - name: Status
    expr: source.status
    comment: "active or closed"

  - name: Contract Status
    expr: source.contract_status
    comment: "active / near_expiry / closed — factors in 90-day expiry window"

  - name: Latest Alert Tier
    expr: source.latest_alert_tier
    comment: "ok / monitor / hold_batches — from most recent customer_health_metrics row"

  - name: Cohort Month
    expr: DATE_TRUNC('MONTH', source.onboarding_date)
    comment: "Month the merchant onboarded — for cohort analysis"

  - name: Closure Month
    expr: DATE_TRUNC('MONTH', source.closure_date)
    comment: "Month the merchant closed (null for active)"

measures:
  - name: Total Merchants
    expr: COUNT(1)

  - name: Active Merchants
    expr: SUM(CASE WHEN source.status = 'active' THEN 1 ELSE 0 END)

  - name: Closed Merchants
    expr: SUM(CASE WHEN source.status = 'closed' THEN 1 ELSE 0 END)

  - name: Churn Rate
    expr: SUM(CASE WHEN source.status = 'closed' THEN 1 ELSE 0 END) / NULLIF(COUNT(1), 0)
    comment: "Closed / total — safe to re-aggregate at any dimension grain"

  - name: Near-Expiry Merchants
    expr: SUM(CASE WHEN source.contract_status = 'near_expiry' THEN 1 ELSE 0 END)
    comment: "Active merchants with ≤ 90 days to contract end"

  - name: At-Risk Merchants
    expr: SUM(CASE WHEN source.latest_alert_tier IN ('monitor','hold_batches') THEN 1 ELSE 0 END)
    comment: "Merchants whose latest health snapshot triggered Daniel's 10%/20% volume-decline alert"

  - name: Hold-Batches Tier Merchants
    expr: SUM(CASE WHEN source.latest_alert_tier = 'hold_batches' THEN 1 ELSE 0 END)
    comment: "Merchants in the severe (≥20% decline) tier — risk-team action list"

  - name: Lifetime Gross Volume
    expr: SUM(source.lifetime_gross_volume)
    comment: "Total historical gross volume across all merchants in scope"

  - name: Lifetime NCR Net Revenue
    expr: SUM(source.lifetime_ncr_net_revenue)

  - name: Average Tenure Months
    expr: AVG(source.tenure_months)

  - name: Average Liquidated Damages
    expr: AVG(source.liquidated_damages_amount)
    comment: "Average termination-fee exposure — useful when scoping retention holds"

  - name: Total Liquidated Damages Exposure
    expr: SUM(CASE WHEN source.status = 'active' AND source.latest_alert_tier IN ('monitor','hold_batches')
                   THEN source.liquidated_damages_amount ELSE 0 END)
    comment: "Sum of liquidated damages from at-risk active merchants — $ value of the retention opportunity"
$$;
