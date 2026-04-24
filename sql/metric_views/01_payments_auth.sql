-- Metric View: Payments Auth
-- Source: gold.transaction_attempts (every authorization, approved or declined)
-- Drives approval-rate tracking, decline-reason analysis, and auth-anomaly
-- detection. Separate from payments_core because the fact grain is different:
-- one row per attempt (not one row per settlement).

CREATE OR REPLACE VIEW payments_demo.gold.mv_payments_auth
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Authorization-attempt KPIs — approval rate, decline mix, auth health"
source: payments_demo.gold.transaction_attempts

joins:
  - name: merchant
    source: payments_demo.gold.merchant_profile
    on: source.merchant_id = merchant.merchant_id

dimensions:
  - name: Attempt Date
    expr: source.attempt_date

  - name: Attempt Month
    expr: DATE_TRUNC('MONTH', source.attempt_date)

  - name: Auth Response Code
    expr: source.auth_response_code
    comment: "ISO-8583 style response code: 00 = approved; 05/14/41/51/54/57 = declines"

  - name: Auth Response Label
    expr: source.auth_response_label
    comment: "Human-readable response: approved, do_not_honor, invalid_card, …"

  - name: Card Present
    expr: source.card_present_flag

  - name: Industry Segment
    expr: source.industry_segment

  - name: Industry Segment Detail
    expr: source.industry_segment_detail

  - name: Pricing Tier
    expr: source.pricing_tier

  - name: Merchant State
    expr: source.merchant_state

  - name: Contract Status
    expr: merchant.contract_status

  - name: Merchant
    expr: source.merchant_id

measures:
  - name: Attempt Count
    expr: COUNT(1)
    comment: "Total authorization attempts (approved + declined)"

  - name: Approved Count
    expr: SUM(CASE WHEN source.is_approved THEN 1 ELSE 0 END)
    comment: "Approved authorizations"

  - name: Declined Count
    expr: SUM(CASE WHEN NOT source.is_approved THEN 1 ELSE 0 END)
    comment: "Declined authorizations"

  - name: Approval Rate
    expr: SUM(CASE WHEN source.is_approved THEN 1 ELSE 0 END) / NULLIF(COUNT(1), 0)
    comment: "Approved / total attempts"

  - name: Decline Rate
    expr: SUM(CASE WHEN NOT source.is_approved THEN 1 ELSE 0 END) / NULLIF(COUNT(1), 0)
    comment: "Declined / total attempts"

  - name: Attempt Volume
    expr: SUM(source.amount)
    comment: "Total dollar amount attempted (includes declined)"

  - name: Approved Volume
    expr: SUM(CASE WHEN source.is_approved THEN source.amount ELSE 0 END)
    comment: "Total dollar amount successfully authorized"
$$;
