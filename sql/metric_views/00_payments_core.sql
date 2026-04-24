-- Metric View: Payments Core
-- Source: gold.settled_transactions (approved + settled transactions)
-- Primary KPIs for revenue, volume, and fee analysis across all dashboards
-- and Genie. Joins merchant_profile so consumers can slice by contract status
-- and tenure without re-joining at query time.

CREATE OR REPLACE VIEW payments_demo.gold.mv_payments_core
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Core payments KPIs — volume, fees, NCR net revenue — sliceable by every common dimension"
source: payments_demo.gold.settled_transactions

joins:
  - name: merchant
    source: payments_demo.gold.merchant_profile
    on: source.merchant_id = merchant.merchant_id

dimensions:
  - name: Transaction Date
    expr: source.transaction_date
    comment: "Date the transaction was authorized on the gateway"

  - name: Transaction Month
    expr: DATE_TRUNC('MONTH', source.transaction_date)
    comment: "Calendar month of the transaction"

  - name: Settlement Date
    expr: source.settlement_date
    comment: "Date the acquirer funded the transaction (T+1 business day)"

  - name: Card Network
    expr: source.card_network

  - name: Card Present
    expr: source.card_present_flag
    comment: "TRUE when transaction was card-present (physical terminal)"

  - name: Industry Segment
    expr: source.industry_segment
    comment: "Discretionary vs non-discretionary"

  - name: Industry Segment Detail
    expr: source.industry_segment_detail
    comment: "restaurants, retail_apparel, grocery, fuel, …"

  - name: MCC Code
    expr: source.mcc_code

  - name: Pricing Tier
    expr: source.pricing_tier

  - name: Merchant State
    expr: source.merchant_state

  - name: Contract Status
    expr: merchant.contract_status
    comment: "active / near_expiry / closed — from merchant_profile"

  - name: Merchant
    expr: source.merchant_id

  - name: Merchant Legal Name
    expr: merchant.legal_name

measures:
  - name: Gross Volume
    expr: SUM(source.gross_amount)
    comment: "Total dollar volume of settled transactions"

  - name: Transaction Count
    expr: COUNT(1)
    comment: "Approved + settled transaction count"

  - name: Interchange Total
    expr: SUM(source.interchange_fee)
    comment: "Total interchange paid to card networks"

  - name: Network Fees Total
    expr: SUM(source.network_fee)
    comment: "Total assessment/network fees paid"

  - name: Merchant Fees Total
    expr: SUM(source.merchant_fees_total)
    comment: "Interchange + network — total processing fees the merchant paid"

  - name: NCR Net Revenue
    expr: SUM(source.ncr_net_revenue)
    comment: "NCR Voyix's share of processing fees (demo assumption: 40% markup over networks)"

  - name: Average Ticket
    expr: SUM(source.gross_amount) / COUNT(1)
    comment: "Average transaction amount — safe to re-aggregate at any dimension grain"

  - name: Card Present Volume
    expr: SUM(CASE WHEN source.card_present_flag THEN source.gross_amount ELSE 0 END)
    comment: "Gross volume from card-present transactions only"

  - name: Card Not Present Volume
    expr: SUM(CASE WHEN NOT source.card_present_flag THEN source.gross_amount ELSE 0 END)
    comment: "Gross volume from card-not-present transactions only"

  - name: Card Present Share
    expr: SUM(CASE WHEN source.card_present_flag THEN source.gross_amount ELSE 0 END) / NULLIF(SUM(source.gross_amount), 0)
    comment: "Ratio of card-present volume to total — useful for fraud/risk context"

  - name: Active Merchants
    expr: COUNT(DISTINCT source.merchant_id)
    comment: "Distinct merchants that transacted in the filter scope"
$$;
