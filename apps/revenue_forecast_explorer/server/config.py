"""Dual-mode auth + workspace config (same pattern as the retention app)."""

from __future__ import annotations

import os

from databricks.sdk import WorkspaceClient


IS_DATABRICKS_APP = bool(os.environ.get("DATABRICKS_APP_NAME"))

CATALOG = os.environ.get("PAYMENTS_CATALOG", "payments_demo")
GOLD = f"{CATALOG}.gold"


def get_workspace_client() -> WorkspaceClient:
    if IS_DATABRICKS_APP:
        return WorkspaceClient()
    profile = os.environ.get("DATABRICKS_PROFILE", "DEFAULT")
    return WorkspaceClient(profile=profile)


def get_warehouse_id() -> str:
    wh = os.environ.get("DATABRICKS_WAREHOUSE_ID")
    if not wh:
        raise RuntimeError(
            "DATABRICKS_WAREHOUSE_ID is required. Set it locally via env var, "
            "or attach a SQL warehouse resource in the Databricks App."
        )
    return wh
