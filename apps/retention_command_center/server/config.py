"""Dual-mode auth + workspace config.

Running under Databricks Apps → auto-injected service principal credentials.
Running locally → falls back to the Databricks CLI profile (default: DEFAULT).
"""

from __future__ import annotations

import os

from databricks.sdk import WorkspaceClient


IS_DATABRICKS_APP = bool(os.environ.get("DATABRICKS_APP_NAME"))

# Unity Catalog targets — pipeline tables + ML outputs.
CATALOG = os.environ.get("PAYMENTS_CATALOG", "payments_demo")
GOLD = f"{CATALOG}.gold"
ML = f"{CATALOG}.ml"


def get_workspace_client() -> WorkspaceClient:
    """Authenticated WorkspaceClient for the current environment."""
    if IS_DATABRICKS_APP:
        return WorkspaceClient()
    profile = os.environ.get("DATABRICKS_PROFILE", "DEFAULT")
    return WorkspaceClient(profile=profile)


def get_warehouse_id() -> str:
    """SQL warehouse id used for all statement execution.

    In a deployed Databricks App this is auto-injected by the runtime from the
    `warehouse` resource declared in app.yaml (`valueFrom: warehouse`).
    Locally, export DATABRICKS_WAREHOUSE_ID before running uvicorn.
    """
    wh = os.environ.get("DATABRICKS_WAREHOUSE_ID")
    if not wh:
        raise RuntimeError(
            "DATABRICKS_WAREHOUSE_ID is not set. "
            "Locally: `export DATABRICKS_WAREHOUSE_ID=<id>`. "
            "In Databricks Apps: confirm app.yaml declares a `warehouse` resource "
            "with `valueFrom: warehouse` on this env var."
        )
    return wh
