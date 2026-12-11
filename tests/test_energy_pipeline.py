from datetime import datetime, timedelta, timezone

import flows.energy_pipeline as pipeline


def test_seasonal_forecast_uses_only_validated_history():
    issue = datetime(2026, 1, 1, tzinfo=timezone.utc)
    history = [float(index) for index in range(24)]
    targets = [
        (issue + timedelta(hours=index)).isoformat().replace("+00:00", "Z")
        for index in range(24, 48)
    ]

    records = pipeline.forecast_baselines.fn(
        {
            "history_demand_kw": history,
            "target_timestamps_utc": targets,
            "issue_time_utc": issue.isoformat().replace("+00:00", "Z"),
            "source": "synthetic test input",
            "synthetic": True,
            "seed": 42,
        }
    )

    assert [row["forecast_demand_kw"] for row in records] == history
    assert {row["forecast_issue_time_utc"] for row in records} == {
        issue.isoformat().replace("+00:00", "Z")
    }
    assert all(row["synthetic"] for row in records)


def test_flow_connects_validation_forecast_simulation_and_storage(monkeypatch, tmp_path):
    events = []
    validated = {"issue_time_utc": "2026-01-01T23:00:00Z", "source": "synthetic"}
    forecasts = [{"timestamp_utc": "2026-01-02T00:00:00Z", "synthetic": True}]
    simulation = {"run_id": "a" * 32, "hours_completed": 2}
    persisted = {"run_id": simulation["run_id"], "paths": []}

    monkeypatch.setattr(
        pipeline, "validate_synthetic_inputs",
        lambda: events.append("validate") or validated,
    )
    monkeypatch.setattr(
        pipeline, "forecast_baselines",
        lambda value: events.append(("forecast", value)) or forecasts,
    )
    monkeypatch.setattr(
        pipeline, "persist_forecast_baseline",
        lambda records, root: events.append(("persist_forecast", records, root)) or [],
    )
    monkeypatch.setattr(
        pipeline, "run_synthetic_simulation",
        lambda hours: events.append(("simulate", hours)) or simulation,
    )
    monkeypatch.setattr(
        pipeline, "persist_simulation_results",
        lambda result, root: events.append(("persist_simulation", result, root)) or persisted,
    )

    result = pipeline.energy_pipeline.fn(hours=2, warehouse_root=tmp_path)

    assert [event if isinstance(event, str) else event[0] for event in events] == [
        "validate", "forecast", "persist_forecast", "simulate", "persist_simulation"
    ]
    assert result["status"] == "complete"
    assert result["synthetic"] is True
    assert result["simulation"] == simulation
