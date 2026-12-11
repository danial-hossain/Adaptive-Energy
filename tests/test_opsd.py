from pathlib import Path

import pandas as pd
import pytest

from src.data.acquisition import load_sources
from src.data.opsd import (
    OPSDError,
    SAMPLE_PATH,
    canonical_opsd_sources,
    load_opsd,
    opsd_records_for_dashboard,
    prepare_opsd_simulation_data,
)


def _fixture(**kwargs):
    return load_opsd(allow_synthetic_fixture=True, **kwargs)


def test_offline_fixture_is_explicitly_synthetic_and_has_thirty_days():
    dataset = _fixture()

    assert len(dataset["data"]) == 30 * 24
    assert dataset["provenance"]["synthetic"] is True
    assert dataset["provenance"]["source_url"] is None
    assert dataset["provenance"]["timezone"] == "UTC"
    assert dataset["provenance"]["sha256"]
    assert SAMPLE_PATH.stat().st_size < 500_000


def test_date_range_is_utc_end_exclusive_and_dashboard_values_are_kw():
    dataset = _fixture(start="2026-01-03", end="2026-01-04")
    records = opsd_records_for_dashboard(dataset)

    assert len(records) == 24
    assert records[0]["timestamp"] == "2026-01-03T00:00:00Z"
    assert records[0]["source_unit"] == "MW"
    assert records[0]["demand_kw"] == pytest.approx(
        dataset["data"].iloc[0]["demand_mw"] * 1000
    )


def test_fixture_uses_shared_cleaning_and_canonical_validation():
    sources = canonical_opsd_sources(_fixture())

    assert [source["record_type"] for source in sources] == [
        "demand",
        "generation",
        "generation",
    ]
    assert all(source["metadata"]["origin"] == "simulated" for source in sources)
    assert all(source["metadata"]["synthetic"] is True for source in sources)
    assert all(
        source["report"]["canonical_validation"]["status"] == "passed"
        for source in sources
    )
    assert sources[0]["units"]["building_load_kw"] == "kW"
    assert sources[0]["data"]["building_load_kw"].iloc[0] == pytest.approx(
        _fixture()["data"]["demand_mw"].iloc[0] * 1000
    )


def test_simulator_adapter_refuses_synthetic_fixture():
    with pytest.raises(OPSDError, match="actual OPSD"):
        prepare_opsd_simulation_data(_fixture(), target_peak_kw=500)


def test_invalid_ranges_and_fixture_country_are_rejected():
    with pytest.raises(OPSDError, match="later than start"):
        _fixture(start="2026-01-05", end="2026-01-04")
    with pytest.raises(OPSDError, match="only DE-shaped"):
        _fixture(country="XX")


def test_source_is_pending_redistribution_review_and_keeps_country_scope_explicit():
    sources = load_sources(Path("configs/data_sources.yaml"))
    source = next(item for item in sources if item["id"] == "opsd_time_series_2020_10_06_DE")

    assert source["status"] == "pending"
    assert source["time_zone"] == "UTC"
    assert "country-level data" in source["description"].lower()
    assert "redistribution rights" in source["description"].lower()
