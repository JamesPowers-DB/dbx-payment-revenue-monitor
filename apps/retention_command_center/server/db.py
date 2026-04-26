"""Thin wrapper over the Databricks SQL Statement Execution API.

Returns rows as dicts so FastAPI can JSON-serialize them directly. Parameters
are passed via the API's `parameters` field (server-side substitution) rather
than client-side string formatting — safer and pipeline-friendly.
"""

from __future__ import annotations

import time
from typing import Any, Iterable

from databricks.sdk.service.sql import StatementParameterListItem, StatementState

from .config import get_warehouse_id, get_workspace_client


def _param(name: str, value: Any) -> StatementParameterListItem:
    if isinstance(value, bool):
        return StatementParameterListItem(name=name, value=str(value).lower(), type="BOOLEAN")
    if isinstance(value, int):
        return StatementParameterListItem(name=name, value=str(value), type="INT")
    if isinstance(value, float):
        return StatementParameterListItem(name=name, value=str(value), type="DOUBLE")
    return StatementParameterListItem(name=name, value=str(value), type="STRING")


def execute(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Run a SQL statement on the configured warehouse and return rows as dicts."""
    w = get_workspace_client()
    warehouse_id = get_warehouse_id()
    parameters: list[StatementParameterListItem] = []
    if params:
        parameters = [_param(k, v) for k, v in params.items()]

    response = w.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=sql,
        wait_timeout="30s",
        parameters=parameters or None,
    )

    # Poll until terminal if the statement kept running past wait_timeout.
    statement_id = response.statement_id
    while response.status and response.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(0.5)
        response = w.statement_execution.get_statement(statement_id)

    state = response.status.state if response.status else None
    if state != StatementState.SUCCEEDED:
        err = response.status.error.message if response.status and response.status.error else "unknown"
        raise RuntimeError(f"SQL failed ({state}): {err}")

    schema = response.manifest.schema if response.manifest else None
    schema_cols = schema.columns if schema else []
    columns: list[str] = [c.name for c in schema_cols]
    type_names: list[str] = [str(c.type_name) if c.type_name else "" for c in schema_cols]
    data_array: Iterable[list[str]] = []
    if response.result and response.result.data_array:
        data_array = response.result.data_array

    rows: list[dict[str, Any]] = []
    for row in data_array:
        rows.append(
            {col: _coerce(val, t) for col, val, t in zip(columns, row, type_names)}
        )
    return rows


_INT_TYPES = {"BYTE", "SHORT", "INT", "LONG"}
_FLOAT_TYPES = {"FLOAT", "DOUBLE", "DECIMAL"}


def _coerce(value: Any, type_name: str) -> Any:
    """Cast string values from the Statement Execution API to native Python types.

    The API returns every cell as a JSON string regardless of column type; the
    frontend then crashes when number formatters meet a string. Cast here.
    """
    if value is None:
        return None
    t = type_name.split(".")[-1].upper()
    if t in _INT_TYPES:
        try:
            return int(value)
        except (TypeError, ValueError):
            return value
    if t in _FLOAT_TYPES:
        try:
            return float(value)
        except (TypeError, ValueError):
            return value
    if t == "BOOLEAN":
        return value in (True, "true", "TRUE", "True", 1, "1")
    return value
