import json
from datetime import date

import pytest

from src.storage.warehouse import (
    WarehouseError,
    cost_summary,
    register_views,
    renewable_utilisation_summary,
    write_simulation_results,
    write_time_series,
)


def test_writes_utc_date_partitions_and_registers_duckdb_views(tmp_path):
    rows = [
        {"timestamp_utc": "2026-01-01T23:00:00Z", "forecast_demand_kw": 12.5},
        {"timestamp_utc": "2026-01-02T00:00:00+00:00", "forecast_demand_kw": 13.0},
    ]

    written = write_time_series(rows, root=tmp_path)

    assert {item["date"] for item in written} == {"2026-01-01", "2026-01-02"}
    assert all((tmp_path / item["path"]).is_file() for item in written)
    connection = register_views(root=tmp_path)
    try:
        assert connection.execute(
            "SELECT count(*) FROM time_series"
        ).fetchone()[0] == 2
        assert connection.execute(
            "SELECT date, count(*) FROM time_series GROUP BY date ORDER BY date"
        ).fetchall() == [(date(2026, 1, 1), 1), (date(2026, 1, 2), 1)]
    finally:
        connection.close()


def test_simulation_summaries_use_step_metrics_and_keep_run_id(tmp_path):
    run_id = "a" * 32
    records = [
        {
            "timestamp_utc": "2026-02-01T00:00:00Z",
            "currency_code": "USD",
            "metrics": {
                "net_operating_cost": 2.5,
                "renewable_utilized_energy_kwh": 7.0,
                "renewable_available_energy_kwh": 10.0,
            },
        },
        {
            "timestamp_utc": "2026-02-01T01:00:00Z",
            "currency_code": "USD",
            "metrics": {
                "net_operating_cost": 1.5,
                "renewable_utilized_energy_kwh": 3.0,
                "renewable_available_energy_kwh": 5.0,
            },
        },
    ]

    paths = write_simulation_results(run_id, records, root=tmp_path)

    assert len(paths) == 1
    connection = register_views(root=tmp_path)
    try:
        rows = connection.execute(
            "SELECT run_id, net_operating_cost FROM simulation_results "
            "ORDER BY timestamp_utc"
        ).fetchall()
    finally:
        connection.close()
    assert rows == [(run_id, 2.5), (run_id, 1.5)]
    assert cost_summary(root=tmp_path) == {
        "runs": [{"run_id": run_id, "net_operating_cost": 4.0, "currency_code": "USD"}],
        "total_net_operating_cost": 4.0,
        "currency": "USD",
    }
    assert renewable_utilisation_summary(root=tmp_path) == {
        "runs": [
            {
                "run_id": run_id,
                "utilized_energy_kwh": 10.0,
                "available_energy_kwh": 15.0,
                "utilisation": pytest.approx(2 / 3),
            }
        ],
        "overall_utilisation": pytest.approx(2 / 3),
    }


def test_rejects_bad_run_ids_and_timezone_free_timestamps(tmp_path):
    with pytest.raises(WarehouseError, match="run_id"):
        write_simulation_results("not-a-run-id", [], root=tmp_path)
    with pytest.raises(WarehouseError, match="timezone is required"):
        write_time_series(
            [{"timestamp_utc": "2026-02-01T00:00:00", "demand_kw": 1.0}],
            root=tmp_path,
        )


def test_nested_record_values_are_preserved_as_json(tmp_path):
    write_time_series(
        [{"timestamp_utc": "2026-03-01T00:00:00Z", "details": {"source": "synthetic"}}],
        root=tmp_path,
    )
    connection = register_views(root=tmp_path)
    try:
        value = connection.execute("SELECT details FROM time_series").fetchone()[0]
    finally:
        connection.close()
    assert json.loads(value) == {"source": "synthetic"}


def test_cost_summary_does_not_add_runs_with_unknown_or_mixed_currencies(tmp_path):
    write_simulation_results(
        "a" * 32,
        [{
            "timestamp_utc": "2026-04-01T00:00:00Z",
            "net_operating_cost": 2.0,
            "currency_code": "USD",
        }],
        root=tmp_path,
    )
    write_simulation_results(
        "b" * 32,
        [{
            "timestamp_utc": "2026-04-01T00:00:00Z",
            "net_operating_cost": 3.0,
        }],
        root=tmp_path,
    )

    summary = cost_summary(root=tmp_path)

    assert summary["total_net_operating_cost"] is None
    assert summary["currency"] is None
