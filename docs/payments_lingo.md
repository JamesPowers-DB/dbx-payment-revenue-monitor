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
  (auth-side) to acquiring data (settlement-side) on a shared key (batch
  ID / transaction token). Today these live in separate systems; he wants
  them unified for monthly readouts. Our `gold.settled_transactions` is
  exactly that join.
- **The 1st-of-month spike** — network/interchange volume doubles on the
  first of every month due to recurring billing (subscriptions). Daniel
  will mention this as a "you have to handle this in any forecasting".

## 10. The people on the call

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

## 11. The two stories Daniel told that you should anchor every section to

1. **"I build the monthly readout by hand in Excel from CSV exports."**
   This is the before-picture for everything finance-facing (UC, pipelines,
   dashboards, Genie, Forecast Explorer).
2. **"We need to detect a customer churning 3 months before they actually
   close."** This is the before-picture for everything risk-facing (the ML
   model, the alert tiers, the Retention Command Center).

If you can tie any demo screen back to one of those two stories in one
sentence, you're on the rails.

## 12. Anti-patterns — things not to say

- ❌ "Your gateway data" → ✅ "Your Connected Payments data" (use his name for it).
- ❌ "Card decline" → ✅ "Auth decline" or "decline at authorization".
- ❌ "Settlement failed" → ✅ "Auth declined" (settlement and auth are different).
- ❌ "Customer" alone → ✅ "Merchant" (NCR's customer is the merchant; the
  cardholder is the merchant's customer).
- ❌ "Revenue" without qualifier → ✅ "Net revenue" or "gross volume" — be specific.
- ❌ "We can predict churn" → ✅ "We surface 3-month early-warning signals"
  (Daniel's framing — never overclaim a predictive model in a finance room).
