# Payments lingo primer

A get-up-to-speed reference before talking to Daniel Bathke (or any
payments-industry buyer). Read top-to-bottom once; come back to specific
sections during prep.

Daniel was a Finance lead at Evo Payments and Global Payments before NCR
Voyix. He'll use these terms casually and assume you know them. If you
miss one, you sound like an outsider; if you use them well, you sound
like someone who's done this before.

---

## 1. The four-corner model

Every card transaction involves four parties. Get this in your head first;
everything else clicks once you do.

```
   Cardholder ────────► Merchant ────────► Acquirer ────────► Card network ────────► Issuer
   (consumer)          (the store)        (NCR Voyix)        (Visa/MC/etc.)         (cardholder's bank)
```

- **Cardholder** — the consumer swiping/tapping/typing.
- **Merchant** — the business accepting the card. NCR Voyix's customer.
- **Acquirer** (a.k.a. acquiring bank, processor) — bank or processor that
  has a contract with the merchant. Submits transactions on the merchant's
  behalf and funds them. **NCR Voyix is the acquirer.**
- **Card network** — Visa, Mastercard, American Express, Discover. Routes
  authorization and settlement messages between acquirer and issuer.
- **Issuer** — bank that issued the cardholder's card (Chase, Citi, etc.).
  Decides whether to approve the transaction and is who actually pays the
  acquirer.

Money flow on a $100 sale: cardholder owes issuer $100; issuer pays
network ~$98 (keeps interchange); network pays acquirer ~$98 (keeps assessment);
acquirer pays merchant ~$97.50 (keeps NCR's net revenue).

## 2. The economics — interchange, assessments, MDR

These are the three fees you must internalize.

| Term | Who collects | Typical size | Notes |
|---|---|---|---|
| **Interchange** | Issuer | 1.5–2.5% + ~$0.10 | Set by card networks, not by NCR. Pass-through cost. |
| **Network / assessment fee** | Card network | ~0.13% | Pass-through cost. |
| **Acquirer markup / discount** | Acquirer (NCR) | varies | NCR's actual take. The thing Daniel cares about. |

Sum of all three = **MDR** (Merchant Discount Rate) = total % the merchant
pays per transaction. A "2.9% + 30¢" pricing tier merchant pays MDR ≈ 2.9%.

**NCR Net Revenue** in this demo = MDR minus interchange minus network
fee. It's the column Daniel actually optimizes — the part that hits NCR's
P&L. In our gold tables: `ncr_net_revenue = merchant_fees_total -
interchange_fee - network_fee` (with a 40% markup model in the synthetic
data).

**Important**: when Daniel says "revenue", confirm whether he means
gross volume (what the merchant processed), net revenue (what NCR keeps), or
fees (gross MDR collected). In the demo, lead with net revenue — that's the
P&L line.

## 3. The transaction lifecycle

Two distinct events happen for every sale. The demo's `gold.settled_transactions`
joins these two streams; `gold.transaction_attempts` is the auth-side only.

1. **Authorization** ("auth") — real-time. Merchant POS asks "is this card
   good for $100?" The acquirer routes through the network to the issuer,
   which approves or declines in milliseconds. Result: an auth response code.
2. **Clearing & settlement** — typically end-of-day. Merchant batches the
   day's approved auths and submits to the acquirer. The acquirer sends to
   the network, which forwards to the issuer for actual money movement.
3. **Funding** — acquirer pays the merchant, usually **T+1** (next business
   day after settlement).

When Daniel says "settlement", he means the funding event. When he says
"auth approval rate", he means step 1's success rate. Conflating them is a
tell.

## 4. ISO-8583 auth response codes

Every auth gets a response code on the wire. Daniel may rattle these off:

| Code | Label | Plain English |
|---|---|---|
| **00** | approved | The good one. |
| 01 | refer_to_issuer | Call the bank — usually rare/manual. |
| 05 | do_not_honor | Soft decline; issuer won't say why. Most common decline. |
| 14 | invalid_card | Card number doesn't validate. |
| 41 | pickup_card | Card flagged lost/stolen. Capture card if able. |
| 51 | insufficient_funds | Self-explanatory. |
| 54 | expired_card | Self-explanatory. |
| 57 | not_permitted | Card type or transaction type blocked. |
| 91 | issuer_unavailable | Network/issuer connectivity issue. |

On dashboards we show approval rate (% of code 00) and decline mix
(everything else). Sudden spikes in 05/91 → infrastructure or fraud signal.

## 5. Card-present vs not-present

- **Card-present (CP)** — physical terminal, chip dip / tap / swipe.
  Lower interchange, lower fraud, lower decline rate.
- **Card-not-present (CNP)** — ecommerce, MOTO (mail-order/telephone),
  manually keyed. Higher interchange, higher fraud, higher decline rate.

NCR Voyix is heavily CP because their POS install base is restaurants and
retail. Daniel cares about CP share dropping — it usually means a merchant
is shifting volume to a competitor (like Square or Stripe for the CNP side).

## 6. MCC, BIN, PAN, EMV — vocabulary you'll hear in passing

- **MCC** (Merchant Category Code) — 4-digit code classifying the merchant's
  business. 5411 = Grocery, 5812 = Restaurants, 5541 = Fuel, etc. Drives
  interchange tier and risk modeling.
- **BIN** (Bank Identification Number) — first 6 (now 8) digits of a card
  number; identifies the issuer. Used for routing decisions and fraud rules.
- **PAN** (Primary Account Number) — full card number. PCI-protected.
- **EMV** — the chip-card standard (Europay/Mastercard/Visa). Liability
  shifted to the acquirer/merchant for non-EMV transactions in Oct 2015 in
  the US.
- **Tokenization** — replacing the PAN with a non-sensitive token at rest.
  Apple Pay / Google Pay use device-bound tokens.
- **PCI DSS** — Payment Card Industry Data Security Standard. Mandatory
  compliance regime. Saying "we're Level 1 PCI" = the highest tier.

## 7. Risk concepts — the retention story

This is the heart of the Retention Command Center demo.

- **Hold batches** — the acquirer withholds funding on a merchant's
  settlement. Severe action. Used when the merchant looks fraudulent,
  failing, or about to close. In our data, `hold_status = 'held'` and
  `is_held = true` flag this.
- **Chargeback** — cardholder disputes a transaction; issuer claws back the
  funds from the acquirer. The acquirer in turn debits the merchant.
- **Liquidated damages** — contract termination fee. If a merchant signs a
  3-year contract and leaves at year 1, they owe a pre-agreed fee. Daniel's
  team uses this to dollarize "what's at stake" when a merchant looks like
  they're about to churn.
- **Attrition / churn** — merchant leaves the platform. Daniel asked
  specifically for **3-month early warning** — detect declining volume
  before formal closure.
- **Underwriting** — the credit/risk approval process during merchant
  onboarding. Sets pricing, hold thresholds, etc.
- **Reserve** — money the acquirer holds back from a merchant's funding to
  cover potential chargebacks. Higher for risky merchants.

## 8. Pricing tier shorthand

- **Interchange-plus** (a.k.a. cost-plus) — merchant pays actual interchange
  + a fixed markup. Most transparent. Sophisticated merchants prefer this.
- **Tiered pricing** — qualified / mid-qualified / non-qualified buckets.
  Less transparent. Old-school.
- **Flat-rate** — Square's "2.6% + 10¢" model. Simple but often more
  expensive on average.
- **Subscription / membership** — flat monthly + tiny per-transaction fee.
  Newer model.

In the synthetic data, `pricing_tier` is `interchange_plus`, `tiered`, or
`flat_rate`. Most enterprise merchants are on interchange_plus.

## 9. NCR Voyix-specific vocabulary

- **Connected Payments** — NCR's gateway/switch product. The front-end that
  captures authorization requests from the merchant POS.
- **Payment Acquiring** — NCR's acquiring product. The back-end that
  clears and settles.
- **The CP↔Acquiring join** — Daniel's holy grail. Connecting gateway data
  (auth-side) to acquiring data (settlement-side) on a shared key. Our
  `gold.settled_transactions` does this. **The technical reality is harder
  than the slide implies — see section 10.**
- **The 1st-of-month spike** — network/interchange volume doubles on the
  first of every month due to recurring billing (subscriptions). Daniel
  will mention this as a "you have to handle this in any forecasting".

## 10. The CP↔Acquiring join — what's actually hard

This is where Daniel will probe and where overselling Databricks loses the
room. The join is the engine of the demo; you need to talk about it
honestly.

### The textbook answer (and why it doesn't work)

In a clean world, the join key is the **RRN** (Retrieval Reference Number,
ISO-8583 field 37 — a 12-char identifier the acquirer puts on the auth
response). Both sides log it. Authorization → settlement → match. Done.

Production breaks it five ways.

### 10a. The wire-level identifiers were designed for chargeback dispute, not analytics

- **`auth_code`** — 6 alphanumeric chars. Unique *per merchant per day per
  issuer* — not globally. At 1000 txn/sec across 70k stores, collisions
  wrap inside a single day. You must join on at least
  `(MID, auth_code, transaction_date, amount, ±N-hour window)` — and the
  window is fuzzy because of 10d below.
- **`RRN`** — supposed to bridge the systems, but **set by whichever
  acquirer processed the auth**. If NCR's gateway routes to a non-NCR
  acquirer (gateway and acquiring are unbundled products at NCR), the RRN
  comes from someone else's system and may not even land in NCR's
  settlement file.
- **`STAN`** (System Trace Audit Number) — recycles every 6 digits.
  Useless for offline matching.

### 10b. The cardinality between auth and settlement is not 1:1

- **Partial capture** — $100 auth, $80 settlement (tip never adjusted,
  item refunded at POS).
- **Multi-capture / incremental capture** — hotel/rental folios have one
  auth and many settlements.
- **No-capture auths** — pre-auths that expire (gas pump $1 holds, hotel
  deposits). Appear in auth, never in settlement. Naïve inner join
  silently drops them.
- **Force-post / voice auth** — settlement with no matching auth (POS
  terminal degraded, fell back to phone authorization). Inner join
  silently drops these too.
- **Tip adjustments** in restaurants — auth $50, settlement $60.
  Amount-based matching breaks.
- **Reversals + re-auths** — terminal timed out, retried. Two auth
  records map to one settlement.

### 10c. The merchant identifier is not stable across systems

- Acquirer **MIDs** (Merchant Identifiers) are issued per pricing tier
  and per location. One physical store can have 4–6 MIDs.
- Gateway uses `terminal_id` or its own internal merchant key.
- The mapping `terminal_id → MID(s)` lives in a third system (CRM /
  boarding) and is manually maintained. Stale mapping rows = unjoinable
  transactions.

### 10d. Time skew across the T+1 boundary

Auth at 23:55 EST in a Pacific store → settlement batched at acquirer
next calendar day → may post on T+2 to NCR's general ledger because the
acquiring side runs on a different cutover. A `transaction_date =
auth_date` equijoin misses these.

### 10e. The currency / FX layer

International transactions: auth in card-presentment currency, settlement
in merchant settlement currency. Amount won't match without applying the
FX rate the network used (which may not be in either source feed).

### What it actually is, in one line

A heuristic many-to-many join across two systems that were instrumented
for chargeback adjudication, not analytics — with no shared correlation
ID and an unstable merchant key.

### What Databricks does and doesn't fix

**Does NOT fix**: the absence of a correlation token. That has to be added
upstream — either the gateway emits a UUID into ISO-8583 field 62
(private-use), or NCR maintains a session token that flows through both
Connected Payments and Acquiring systems. Until that's done, every match
is a heuristic. **Brian Caudle is who would own that change.**

**Does fix** (and worth landing in the demo):

1. **Scalable heuristic match with audit trail.** The match rule lives in
   versioned SQL, not an analyst's head. When match rates drop, you diff
   the SQL.
2. **Match rate as a first-class KPI.** Materialize unmatched auth and
   unmatched settlement rows into separate gold tables; chart the match
   rate daily. When it dips, you know a system upstream changed
   something. *Today this is invisible.*
3. **Tunable match window.** Streaming joins with watermarks keep the
   match window open T+2 days, then drop unmatched into the exception
   queue. No more "rebuild the join with a 5-day window" Excel exercise
   on month-end.
4. **Exception queue** — unmatched-on-either-side becomes an addressable
   workflow. Gerald's team gets a daily list of force-posts and stranded
   auths to reconcile. Today this is a person opening tickets in
   Salesforce.
5. **Lineage** — when Daniel's CFO asks "why is net revenue $X?", trace
   any settled-transaction row back to the (auth, settlement, MID-mapping)
   triple that produced it. Today the answer is "Daniel rebuilt the
   Excel."

### How to talk about it on the call

> "This is the engine that maps your authorization data to your settlement
> data. It is **not** that Databricks magically joins them — there's no
> shared correlation ID on the wire today, the keys recycle, and the
> cardinality isn't 1:1 because of partial captures, hotel-style
> incremental captures, no-capture pre-auths, and force-posts. What it
> does do: it puts the heuristic match rule into versioned SQL, exposes
> the match rate as a daily metric so you see when it drops, materializes
> the unmatched records into an exception queue Gerald can work, and
> gives you lineage when finance asks where a number came from. The path
> to 100% match accuracy still requires emitting a correlation token from
> the gateway through Acquiring — that's an instrumentation change on
> Brian's side. Databricks makes that change visible the day you ship it."

That framing does three useful things: shows you understand the wire-level
mess, sets correct expectations, and gives Brian a concrete platform-side
win he can co-author.

### What the synthetic data simulates

In `gold.settled_transactions` we don't actually face most of this — the
generators emit a clean shared `transaction_token` between gateway and
settlements, and our pipeline joins on it. So the demo numbers are
clean. **If asked**: the join in production is a heuristic; the synthetic
data preserves the *shape* of the gold output (one row per settled
transaction with auth + settlement context) without simulating the
exception queue. Mention this if Daniel pushes — don't pretend the demo
proves the join works at NCR scale.

## 11. The people on the call

- **Daniel Bathke** — Finance lead, Payments. SQL-fluent. Builds monthly
  exec readouts in Excel from CSV exports today. Believes deeply in single
  source of truth + standardized metric definitions. The buyer.
- **Gerald Lannon** — Credit/risk lead. Former Evo colleague of Daniel's.
  Owns the manual Access-database fraud workflow we'd replace with the
  Retention Command Center. Has not been on a Databricks call yet — Daniel
  said he'd invite him. Likely to push on data freshness and audit trails.
- **Michael** — also on the discovery call; the one who confirmed Genie
  was already approved at NCR Voyix.
- **Koon Zu** — Databricks champion inside NCR. Already using the platform.
  Don't pitch him on platform basics; pitch him on "this lets your finance
  + risk teams self-serve".
- **Brian Caudle** — on Koon's team. Doing the actual data migration from
  SQL Server / Oracle into Databricks.

## 12. The two stories Daniel told that you should anchor every section to

1. **"I build the monthly readout by hand in Excel from CSV exports."**
   This is the before-picture for everything finance-facing (UC, pipelines,
   dashboards, Genie, Forecast Explorer).
2. **"We need to detect a customer churning 3 months before they actually
   close."** This is the before-picture for everything risk-facing (the ML
   model, the alert tiers, the Retention Command Center).

If you can tie any demo screen back to one of those two stories in one
sentence, you're on the rails.

## 13. Anti-patterns — things not to say

- ❌ "Your gateway data" → ✅ "Your Connected Payments data" (use his name for it).
- ❌ "Card decline" → ✅ "Auth decline" or "decline at authorization".
- ❌ "Settlement failed" → ✅ "Auth declined" (settlement and auth are different).
- ❌ "Customer" alone → ✅ "Merchant" (NCR's customer is the merchant; the
  cardholder is the merchant's customer).
- ❌ "Revenue" without qualifier → ✅ "Net revenue" or "gross volume" — be specific.
- ❌ "We can predict churn" → ✅ "We surface 3-month early-warning signals"
  (Daniel's framing — never overclaim a predictive model in a finance room).
