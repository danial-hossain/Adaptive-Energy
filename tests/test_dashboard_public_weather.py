import pytest

from src.dashboard import api


def test_noaa_dataset_api_returns_validated_local_weather_and_timezone():
    dataset = api._noaa_dashboard_data()
    assert dataset["meta"]["id"] == "noaa-Dhaka"
    assert dataset["meta"]["source_kind"] == "weather"
    assert dataset["meta"]["local_timezone"] == "Asia/Dhaka"
    assert dataset["meta"]["synthetic"] is False
    assert dataset["analysis"]["records"]
    assert "air_temperature_c" in dataset["analysis"]["summary"]["measurements"]


def test_nsrdb_dataset_api_returns_verified_nlr_sample():
    dataset = api._nrel_dashboard_data()
    assert dataset["meta"]["id"] == "nsrdb-Dhaka"
    assert dataset["meta"]["name"].startswith("NSRDB from NLR (formerly NREL)")
    assert dataset["meta"]["origin"] == "measured"
    assert dataset["analysis"]["records"]
    assert dataset["meta"]["provenance"]["product"] == "Himawari 2016-2020 PSM v3"


def test_grid_emissions_estimator_uses_real_import_energy_and_rejects_bad_values():
    assert api._grid_import_kwh([
        {"grid_import_energy_kwh": 2.5},
        {"grid_import_kw": 1.25, "interval_hours": 2},
    ]) == 5
    with pytest.raises(ValueError, match="finite and nonnegative"):
        api._grid_import_kwh([{"grid_import_energy_kwh": -1}])
    emissions = api._estimate_grid_emissions(5, "test simulation")
    assert emissions["grid_import_kwh"] == 5
    assert emissions["scope"] == "test simulation"
    assert "not real-time" in emissions["label"]
