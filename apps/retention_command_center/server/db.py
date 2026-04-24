"""Thin wrapper over the Databricks SQL Statement Execution API.

Returns rows as dicts so FastAPI can JSON-serialize them directly. Parameters
are passed via the API's `parameters` field (server-side substitution) rather
than client-side string formatting — safer and pipeline-friendly.
"""

from __future__ import annotations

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
        response = w.statement_execution.get_statement(statement_id)

    state = response.status.state if response.status else None
    if state != StatementState.SUCCEEDED:
        err = response.status.error.message if response.status and response.status.error else "unknown"
        raise RuntimeError(f"SQL failed ({state}): {err}")

    schema = response.manifest.schema if response.manifest else None
    columns: list[str] = [c.name for c in (schema.columns if schema else [])]
    data_array: Iterable[list[str]] = []
    if response.result and response.result.data_array:
        data_array = response.result.data_array

    rows: list[dict[str, Any]] = []
    for row in data_array:
        rows.append({col: val for col, val in zip(columns, row)})
    return rows
