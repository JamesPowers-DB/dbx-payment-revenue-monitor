# NCR Voyix Payments — Genie Demo Cheat Sheet

Reference for live demos. Every question here is wired up as a one-click chat
starter in the Genie space (`NCR Voyix — Payments Analytics`). Source of truth
is `sql/genie/_build/build_genie_space.py` — edit there, re-run, ask again.

## Daniel — Finance / monthly revenue readout
Replaces the manual Excel workflow. Lead with these.

1. **What was NCR net revenue last month, broken out by industry segment?**
   — The CFO pivot. `mv_payments_core` filtered on last calendar month, grouped by Industry Segment.
2. **Show monthly gross volume for the last 12 months with month-over-month change.**
   — Trend chart. Demonstrates `mv_daily_volume` time-series re-aggregation.
3. **Which 10 merchants contributed the most gross volume this quarter?**
   — Top-N with merchant detail.
4. **Compare card-present vs card-not-present volume share by month for the last 6 months.**
   — Daniel's CP-vs-CNP slice.
5. **What's the average ticket size for restaurants vs retail apparel in the last 30 days?**
   — Single-row comparison. Average Ticket re-aggregates safely thanks to the metric view definition.

## Gerald — Risk & retention early warning
Show after the attrition story is set up. These map to the Retention Command Center workflow.

6. **How many active merchants are currently in the hold_batches alert tier?**
   — The 20%-decline trigger Daniel called out. `mv_customer_lifecycle.Hold-Batches Tier Merchants`.
7. **List the top 20 merchants by attrition risk probability with their risk reasons.**
   — Goes to `attrition_risk_scores` with the rule-based `risk_reason_*` columns. The "why" Genie can verbalize.
8. **Show active merchants whose contract ends in the next 90 days AND who are flagged hold_batches.**
   — Compound risk. Highest-priority retention actions.
9. **What is our total liquidated damages exposure across all at-risk active merchants?**
   — Dollarizes the retention opportunity. `mv_customer_lifecycle.Total Liquidated Damages Exposure`.
10. **Which merchants had the largest week-over-week volume decline in the last 30 days?**
    — Surfaces names that aren't yet on the hold_batches list — the early-warning win.

## Operations — daily batch + auth review queue
For the ops team. Punchy, current-state questions.

11. **How many batches were held last week and how much funding was withheld?**
    — `mv_risk_operational` daily breakout.
12. **What's the held batch rate by industry segment for the last 30 days?**
    — Where is risk leaning hardest?
13. **Show authorization approval rate by industry segment for the last 30 days.**
    — `mv_payments_auth.Approval Rate`.
14. **What are the top decline reasons in the last 7 days, ranked by attempt count?**
    — `mv_payments_auth` grouped by Auth Response Label.

## Forward-looking
15. **Show projected NCR net revenue for the next 3 months with the 90% confidence band.**
    — `revenue_forecast` (AI_FORECAST output). Closes the loop with Daniel's +/-5% accuracy benchmark.

---

## Demo flow tips
- **Open with #1.** It's the question Daniel literally writes Excel formulas for today.
- **Then jump to #6 + #7.** Crosses the boundary from "describe" to "act" — no other tool in his stack does this without a SQL-fluent analyst writing the join.
- **Save #15 for last.** It's the natural lead-in to the Revenue Forecast Explorer app demo.
- **If Genie picks the wrong table**, the fix is in `build_genie_space.py` → `GENERAL_INSTRUCTIONS` (preferred-tables block) or `EXAMPLE_QUESTION_SQLS` (add a certified canonical answer). Re-run the script — it PATCHes the live space in place.
