#!/usr/bin/env bash
# Deploy all metric views in sequence against the DEFAULT profile.
# Run after the Lakeflow pipeline has populated gold tables.
#
# Usage:
#     ./sql/metric_views/deploy.sh                  # deploy all
#     ./sql/metric_views/deploy.sh 00_payments_core # deploy one
#
# Requires:
#     - Databricks CLI authenticated against the target workspace
#     - DATABRICKS_WAREHOUSE_ID env var, OR --warehouse-id passed (one-off)

set -euo pipefail

PROFILE="${DATABRICKS_PROFILE:-DEFAULT}"
WAREHOUSE_ID="${DATABRICKS_WAREHOUSE_ID:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -z "${WAREHOUSE_ID}" ]]; then
    echo "DATABRICKS_WAREHOUSE_ID not set. List warehouses:"
    echo "    databricks --profile ${PROFILE} warehouses list"
    echo
    echo "Then re-run as:"
    echo "    DATABRICKS_WAREHOUSE_ID=<id> $0"
    exit 1
fi

deploy_one() {
    local sql_file="$1"
    local name
    name=$(basename "${sql_file}" .sql)
    echo "→ deploying ${name}"
    databricks --profile "${PROFILE}" sql query \
        --warehouse-id "${WAREHOUSE_ID}" \
        --query "$(cat "${sql_file}")"
}

if [[ $# -eq 0 ]]; then
    for f in "${SCRIPT_DIR}"/[0-9]*.sql; do
        deploy_one "${f}"
    done
else
    deploy_one "${SCRIPT_DIR}/$1.sql"
fi

echo
echo "Verify:"
echo "    databricks --profile ${PROFILE} sql query --warehouse-id ${WAREHOUSE_ID} \\"
echo "      --query \"SHOW VIEWS IN payments_demo.gold LIKE 'mv_*'\""
