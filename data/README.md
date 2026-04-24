# Seed data generators

Generates the mock source datasets that feed the NCR Voyix payments demo:

| Source | Format | Output | Rows (approx) |
| --- | --- | --- | --- |
| Merchant master (Connected Payments) | JSON | `seed/merchant_master/merchants.json` | 500 |
| Macro economic indicators | CSV | `seed/macro_indicators/macro_indicators.csv` | 175 |
| Gateway transactions (Epsilon) | CSV, monthly | `seed/gateway_transactions/YYYY-MM.csv` | ~16M |
| Acquirer clearing & settlement (NPP) | CSV, monthly | `seed/acquirer_settlements/YYYY-MM.csv` | ~15.6M |
| Daily merchant batches | CSV, monthly | `seed/merchant_batches/YYYY-MM.csv` | ~337k |

All generators share a fixed random seed in `generators/config.py`, so output
is fully reproducible. Referential integrity is guaranteed:

- `settlements.transaction_token` ⊂ `gateway_transactions.transaction_token`
  (one settlement per approved transaction)
- `merchant_batches.batch_id` ⊂ `gateway_transactions.batch_id`
- Every `merchant_id` in every table is defined in `merchants.json`

The merchant population is built from 9 behavioral archetypes (healthy
grower, declining/at-risk, churned, whale, new onboard, high-volatility,
…) driving the gateway generator's daily transaction rate. A COVID-era
divergence overlay (Feb–Jun 2025) drops discretionary volume and lifts
non-discretionary to echo Daniel Bathke's example.

## Setup

```bash
# Python 3.12 recommended (matches cached wheels)
uv venv .venv --python 3.12
source .venv/bin/activate
uv pip install -r data/requirements.txt
```

## Run

All generators:

```bash
python -m data.generators.generate_all
```

Single step (useful when iterating):

```bash
python -m data.generators.generate_merchants
python -m data.generators.generate_macro
python -m data.generators.generate_gateway
python -m data.generators.generate_settlements
python -m data.generators.generate_batches
```

Full regeneration takes ~3 minutes and produces ~4 GB of CSVs. Gateway
transactions are split into one file per year-month so partial regeneration
and Auto Loader ingestion stay simple.

## Internal files

`seed/_merchant_behavior.parquet` is an intermediate file that carries
per-merchant behavioral baselines (archetype, base daily txn count, base
ticket, trend, volatility) from the merchant generator to the downstream
gateway/batch generators. It is **not** ingested into bronze and can be
regenerated at any time.

## Next step

Upload the generated files into Unity Catalog managed volumes in
`payments_demo.raw_data` per the project's bronze ingestion design. Macro
indicators land as a Delta table (to simulate a Delta Sharing feed);
everything else lands as files in a volume and is picked up by Auto Loader.
