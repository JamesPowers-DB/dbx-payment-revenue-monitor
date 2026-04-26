#!/usr/bin/env bash
# Upload generated seed data to the payments_demo.raw_data volume and
# materialize the macro_indicators Delta table (simulates a Delta Share feed).
#
# Prereqs:
#   1. Databricks CLI authenticated against the DEFAULT profile
#         (host: https://e2-demo-field-eng.cloud.databricks.com)
#   2. DAB deployed once already so the catalog, raw_data schema, and
#      managed volume exist:
#         databricks bundle deploy --target prod
#   3. Seed data generated locally:
#         python -m data.generators.generate_all
#
# Usage:
#   ./data/upload_seed.sh            # upload everything
#   ./data/upload_seed.sh macro      # upload just macro + rebuild Delta
#   ./data/upload_seed.sh gateway    # upload just gateway

set -euo pipefail

CATALOG="${CATALOG:-payments_demo}"
SCHEMA="${SCHEMA:-raw_data}"
VOLUME="${VOLUME:-files}"
# Canonical UC Volumes path — used for display and in the SQL below.
VOLUME_ROOT="/Volumes/${CATALOG}/${SCHEMA}/${VOLUME}"
# The CLI's fs subcommand still needs a URI scheme to distinguish remote from
# local paths. The `dbfs:` prefix is just that scheme — it addresses the UC
# volume, not deprecated DBFS storage.
CLI_VOLUME_ROOT="dbfs:${VOLUME_ROOT}"
SEED_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/seed"
PROFILE="${DATABRICKS_PROFILE:-DEFAULT}"

# Arg filters which subset to upload; default "all".
TARGET="${1:-all}"

case "${TARGET}" in
    all|merchants|gateway|settlements|batches|macro) ;;
    *)
        echo "Usage: $0 [all|merchants|gateway|settlements|batches|macro]"
        exit 1
        ;;
esac

# Bash-3.2-friendly dispatch: each step checks if it should run, no case fallthrough.
should_run() {
    [ "${TARGET}" = "all" ] || [ "${TARGET}" = "$1" ]
}

upload() {
    local src="$1"
    local dst="$2"
    echo "→ ${src}  →  ${dst}"
    databricks --profile "${PROFILE}" fs cp -r --overwrite "${src}" "${dst}"
}

if should_run merchants; then
    upload "${SEED_DIR}/merchant_master"      "${CLI_VOLUME_ROOT}/merchant_master"
fi

if should_run gateway; then
    upload "${SEED_DIR}/gateway_transactions" "${CLI_VOLUME_ROOT}/gateway_transactions"
fi

if should_run settlements; then
    upload "${SEED_DIR}/acquirer_settlements" "${CLI_VOLUME_ROOT}/acquirer_settlements"
fi

if should_run batches; then
    upload "${SEED_DIR}/merchant_batches"     "${CLI_VOLUME_ROOT}/merchant_batches"
fi

if should_run macro; then
    # Macro lands as a file in the volume first, then is registered as a
    # Delta table in raw_data to simulate ingestion via Delta Sharing.
    upload "${SEED_DIR}/macro_indicators"     "${CLI_VOLUME_ROOT}/macro_indicators"
    echo "→ materializing ${CATALOG}.${SCHEMA}.macro_indicators as Delta"
    databricks --profile "${PROFILE}" sql query --query "
        CREATE OR REPLACE TABLE ${CATALOG}.${SCHEMA}.macro_indicators
        USING DELTA AS
        SELECT
            CAST(indicator_date AS DATE)        AS indicator_date,
            industry_segment,
            industry_segment_detail,
            mcc_category,
            cpi_category,
            CAST(retail_sales_index AS DECIMAL(10,3))     AS retail_sales_index,
            CAST(consumer_spending_index AS DECIMAL(10,3)) AS consumer_spending_index,
            CAST(cpi_index AS DECIMAL(10,3))              AS cpi_index,
            CAST(yoy_change_pct AS DECIMAL(6,3))          AS yoy_change_pct
        FROM read_files(
            '${VOLUME_ROOT}/macro_indicators',
            format => 'csv',
            header => true
        );
    " 2>/dev/null || echo "  (skipped — run the SQL above in SQL editor if needed)"
fi

echo
echo "Done. Volume contents:"
databricks --profile "${PROFILE}" fs ls "${CLI_VOLUME_ROOT}/"
