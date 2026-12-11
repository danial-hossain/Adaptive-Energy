"""Append-only Parquet storage and analytical views for local experiments."""

from collections.abc import Mapping, Sequence
from datetime import datetime
import json
import math
from numbers import Integral, Real
from pathlib import Path
import re
import uuid

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WAREHOUSE_ROOT = ROOT / "data" / "warehouse"
_RUN_ID = re.compile(r"^[a-f0-9]{32}$")


class WarehouseError(ValueError):
    """Invalid or unpersistable warehouse data."""


def _records_frame(records: Sequence[Mapping], *, table: str) -> pd.DataFrame:
    if isinstance(records, (str, bytes)) or not isinstance(records, Sequence) or not records:
        raise WarehouseError("records must be a nonempty sequence of mappings.")
    flattened = []
    for index, record in enumerate(records):
        if not isinstance(record, Mapping):
            raise WarehouseError(f"records[{index}] must be a mapping.")
        row = dict(record)
        stamp = row.get("timestamp_utc")
        if not isinstance(stamp, (str, datetime, pd.Timestamp)):
            raise WarehouseError(f"records[{index}].timestamp_utc must be an explicit timestamp.")
        try:
            timestamp = pd.Timestamp(stamp)
            if pd.isna(timestamp) or timestamp.tzinfo is None:
                raise ValueError("timezone is required")
            timestamp = timestamp.tz_convert("UTC")
        except (TypeError, ValueError) as exc:
            raise WarehouseError(f"records[{index}].timestamp_utc is invalid: {exc}") from exc
        row["timestamp_utc"] = timestamp
        row["date"] = timestamp.strftime("%Y-%m-%d")
        for key, value in list(row.items()):
            if isinstance(value, Mapping):
                for child_key, child_value in value.items():
                    if child_key not in row:
                        row[child_key] = child_value
                row[key] = json.dumps(value, sort_keys=True, allow_nan=False)
            elif isinstance(value, (list, tuple)):
                row[key] = json.dumps(value, allow_nan=False)
            elif isinstance(value, float) and not math.isfinite(value):
                raise WarehouseError(f"records[{index}].{key} must be finite.")
        flattened.append(row)
    frame = pd.DataFrame(flattened)
    if frame.columns.duplicated().any():
        raise WarehouseError(f"{table} records contain duplicate field names.")
    return frame


def _sql_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace("'", "''")


def _sql_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _column_type(name: str, values: list) -> str:
    if name == "timestamp_utc":
        return "TIMESTAMPTZ"
    present = [value for value in values if not pd.isna(value)]
    if not present:
        return "VARCHAR"
    if all(isinstance(value, bool) for value in present):
        return "BOOLEAN"
    if all(isinstance(value, Integral) and not isinstance(value, bool) for value in present):
        return "BIGINT"
    if all(isinstance(value, Real) and not isinstance(value, bool) for value in present):
        return "DOUBLE"
    return "VARCHAR"


def _sql_value(value, column_type: str):
    if pd.isna(value):
        return None
    if column_type == "TIMESTAMPTZ":
        return value.to_pydatetime() if isinstance(value, pd.Timestamp) else value
    if column_type == "BIGINT":
        return int(value)
    if column_type == "DOUBLE":
        return float(value)
    if column_type == "BOOLEAN":
        return bool(value)
    return str(value)


def _write_partitioned(records: Sequence[Mapping], table: str, root: Path) -> list[dict]:
    if table not in {"time_series", "simulation_results"}:
        raise WarehouseError("Unsupported warehouse table.")
    frame = _records_frame(records, table=table)
    destinations = []
    written = []
    try:
        for date, part in frame.groupby("date", sort=True):
            directory = root / table / f"date={date}"
            directory.mkdir(parents=True, exist_ok=True)
            target = directory / f"part-{uuid.uuid4().hex}.parquet"
            temporary = directory / f".{target.stem}.partial"
            if target.exists() or temporary.exists():
                raise FileExistsError(f"Warehouse output already exists: {target}")
            output = part.drop(columns=["date"])
            written.append(temporary)
            connection = duckdb.connect()
            try:
                columns = list(output.columns)
                column_types = {
                    name: _column_type(name, output[name].tolist())
                    for name in columns
                }
                definitions = ", ".join(
                    f"{_sql_identifier(name)} {column_types[name]}"
                    for name in columns
                )
                connection.execute(f"CREATE TABLE batch ({definitions})")
                placeholders = ", ".join("?" for _ in columns)
                values = [
                    tuple(_sql_value(value, column_types[name]) for name, value in zip(columns, row))
                    for row in output.itertuples(index=False, name=None)
                ]
                connection.executemany(
                    f"INSERT INTO batch VALUES ({placeholders})", values
                )
                connection.execute(f"COPY batch TO '{_sql_path(temporary)}' (FORMAT PARQUET)")
            finally:
                connection.close()
            temporary.replace(target)
            written.remove(temporary)
            written.append(target)
            destinations.append({
                "path": str(target.relative_to(root)),
                "rows": len(part),
                "date": date,
            })
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return destinations


def write_time_series(
    records: Sequence[Mapping], *, root: str | Path = DEFAULT_WAREHOUSE_ROOT
) -> list[dict]:
    """Append time-series records to UTC-date Parquet partitions."""
    return _write_partitioned(records, "time_series", Path(root))


def write_simulation_results(
    run_id: str,
    records: Sequence[Mapping],
    *,
    root: str | Path = DEFAULT_WAREHOUSE_ROOT,
) -> list[dict]:
    """Append rows from one simulation run, retaining its generated run id."""
    if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
        raise WarehouseError("run_id must be a 32-character lowercase hexadecimal id.")
    rows = []
    for record in records:
        if not isinstance(record, Mapping):
            raise WarehouseError("Every simulation result must be a mapping.")
        rows.append({**record, "run_id": run_id})
    return _write_partitioned(rows, "simulation_results", Path(root))


def register_views(*, root: str | Path = DEFAULT_WAREHOUSE_ROOT):
    """Return a DuckDB connection with views for the available Parquet tables."""
    base = Path(root).resolve()
    connection = duckdb.connect()
    for table in ("time_series", "simulation_results"):
        directory = base / table
        if directory.exists() and any(directory.rglob("*.parquet")):
            pattern = _sql_path(directory / "**" / "*.parquet")
            connection.execute(
                f"CREATE VIEW {table} AS "
                f"SELECT * FROM read_parquet('{pattern}', "
                "hive_partitioning = true, union_by_name = true)"
            )
    return connection


def cost_summary(*, root: str | Path = DEFAULT_WAREHOUSE_ROOT) -> dict:
    """Summarize recorded per-step net operating costs by simulation run."""
    connection = register_views(root=root)
    try:
        if "simulation_results" not in {
            row[0] for row in connection.execute("SHOW TABLES").fetchall()
        }:
            return {"runs": [], "total_net_operating_cost": None, "currency": None}
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info('simulation_results')").fetchall()
        }
        if "net_operating_cost" not in columns:
            return {"runs": [], "total_net_operating_cost": None, "currency": None}
        currency = "MIN(currency_code)" if "currency_code" in columns else "NULL::VARCHAR"
        rows = connection.execute(
            "SELECT run_id, SUM(net_operating_cost) AS net_operating_cost, "
            f"{currency} AS currency_code FROM simulation_results "
            "GROUP BY run_id ORDER BY run_id"
        ).fetchall()
        currencies = {row[2] for row in rows}
        one_known_currency = len(currencies) == 1 and None not in currencies
        return {
            "runs": [
                {"run_id": run_id, "net_operating_cost": cost, "currency_code": currency}
                for run_id, cost, currency in rows
            ],
            "total_net_operating_cost": (
                sum(row[1] for row in rows) if one_known_currency else None
            ),
            "currency": next(iter(currencies)) if one_known_currency else None,
        }
    finally:
        connection.close()


def renewable_utilisation_summary(
    *, root: str | Path = DEFAULT_WAREHOUSE_ROOT
) -> dict:
    """Summarize renewable utilization as utilized energy / available energy."""
    connection = register_views(root=root)
    try:
        tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
        if "simulation_results" not in tables:
            return {"runs": [], "overall_utilisation": None}
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info('simulation_results')").fetchall()
        }
        required = {"renewable_utilized_energy_kwh", "renewable_available_energy_kwh"}
        if not required <= columns:
            return {"runs": [], "overall_utilisation": None}
        rows = connection.execute(
            "SELECT run_id, SUM(renewable_utilized_energy_kwh), "
            "SUM(renewable_available_energy_kwh) "
            "FROM simulation_results GROUP BY run_id ORDER BY run_id"
        ).fetchall()
        summaries = [
            {
                "run_id": run_id,
                "utilized_energy_kwh": utilized,
                "available_energy_kwh": available,
                "utilisation": utilized / available if available else None,
            }
            for run_id, utilized, available in rows
        ]
        total_utilized = sum(row[1] for row in rows)
        total_available = sum(row[2] for row in rows)
        return {
            "runs": summaries,
            "overall_utilisation": (
                total_utilized / total_available if total_available else None
            ),
        }
    finally:
        connection.close()
