from pathlib import Path

import pandas as pd
import pytest

from src.data import nrel, noaa, owid_energy
from src.data.weather import WeatherJoinError, join_nrel_noaa_weather, solar_generation_from_weather
from src.simulation.data_loader import prepare_simulation_data


ROOT = Path(__file__).resolve().parents[1]


def test_noaa_sample_has_hourly_canonical_weather_and_provenance():
    dataset = noaa.load_noaa()
    assert dataset["canonical_records"]
    assert dataset["canonical_records"][0]["site_id"] == "NOAA_ISD_41922099999"
    assert dataset["provenance"]["station"]["id"] == "41922099999"
    assert dataset["provenance"]["sample_sha256"] == noaa._sha256(noaa.SAMPLE_PATH.read_bytes())
    assert all(row["interval_hours"] == 1 for row in dataset["canonical_records"])


def test_noaa_station_lookup_selects_nearest_active_station():
    station_index = (
        "USAF,WBAN,STATION NAME,CTRY,STATE,LAT,LON,ELEV(M),BEGIN,END\n"
        "419220,99999,HAZRAT SHAHJALAL INTL,BG,,23.843333,90.397781,9,19730101,20250824\n"
        "419230,99998,FAR STATION,BG,,25.000000,91.000000,9,19730101,20251231\n"
        "000001,99999,OLD STATION,BG,,23.810000,90.410000,9,19730101,20200101\n"
    ).encode()
    station = noaa.find_nearest_dhaka_station(history_csv=station_index)
    assert station["station_id"] == "41922099999"
    assert station["distance_from_dhaka_km"] < 5


def test_noaa_parser_converts_isd_tenths_and_retains_sky_code():
    content = (
        b"STATION,DATE,SOURCE,LATITUDE,LONGITUDE,ELEVATION,NAME,REPORT_TYPE,TMP,DEW,WND,GA1\n"
        b'41922099999,2024-01-01T00:00:00,4,23.8,90.4,9,DHAKA,SY,"0150,1","0100,1","090,1,N,0050,1","04,1,1,1"\n'
        b'41922099999,2024-01-01T00:30:00,4,23.8,90.4,9,DHAKA,SY,"0160,1","0110,1","090,1,N,0060,1","05,1,1,1"\n'
    )
    rows = noaa._raw_rows(content, "41922099999")
    assert len(rows) == 1
    assert rows[0]["air_temperature_c"] == 15
    assert rows[0]["dew_point_c"] == 10
    assert rows[0]["wind_speed_m_s"] == 5
    assert rows[0]["sky_cover_code"] == "04"


def test_owid_sample_preserves_intensity_column_and_generation_mix():
    dataset = owid_energy.read_bangladesh()
    assert dataset["rows"]
    assert dataset["provenance"]["country_scope"] == "Bangladesh (BGD)"
    assert dataset["columns"]["intensity"] == "electricity_carbon_intensity_gco2e_per_kwh"
    assert dataset["provenance"]["carbon_intensity_column"] == "electricity_carbon_intensity_gco2eq_per_kwh"
    assert len(dataset["columns"]["mix_shares"]) >= 1
    latest = owid_energy.latest_bangladesh_intensity()
    assert latest["factor_gco2e_per_kwh"] > 0
    assert latest["label"] == "yearly national average; not real-time or site-specific"


def test_owid_fallback_intensity_uses_only_present_emissions_and_generation(tmp_path):
    source = tmp_path / "owid.csv"
    source.write_text(
        "country,year,iso_code,electricity_emissions_mtco2eq,electricity_generation_twh,solar_electricity_share_pct\n"
        "Bangladesh,2023,BGD,0.5,1.0,12.5\n",
        encoding="utf-8",
    )
    dataset = owid_energy.read_bangladesh(source)
    row = dataset["rows"][0]
    assert row["electricity_carbon_intensity_gco2e_per_kwh"] == 500
    assert row["carbon_intensity_source_column"] == (
        "electricity_emissions_mtco2eq / electricity_generation_twh * 1000 gCO2e/kWh"
    )
    assert row["solar_electricity_share_pct"] == 12.5


def test_owid_grid_emissions_are_explicitly_annual_average():
    factor = owid_energy.latest_bangladesh_intensity()
    result = owid_energy.estimate_grid_import_emissions(100, factor=factor)
    assert result["estimated_emissions_kg_co2e"] == pytest.approx(factor["factor_gco2e_per_kwh"] / 10)
    assert result["year"] == factor["year"]
    assert "not real-time" in result["label"]


def test_nrel_parser_validates_weather_without_network_or_credentials(tmp_path):
    raw = tmp_path / "nsrdb.csv"
    raw.write_text(
        "Source,NSRDB Himawari PSM v3\n"
        "Year,Month,Day,Hour,Minute,GHI,DNI,DHI,Temperature,Wind Speed\n"
        "2020,1,1,12,0,500,400,100,25,2.5\n",
        encoding="utf-8",
    )
    dataset = nrel.load_nrel(raw)
    assert dataset["canonical"]["records"][0]["irradiance_w_m2"] == 500
    assert dataset["canonical"]["metadata"]["source_metadata"]["location"] == {
        "latitude": 23.81,
        "longitude": 90.41,
    }


def test_committed_nsrdb_sample_joins_hourly_weather_and_derives_pv_proxy():
    dataset = nrel.load_nrel()
    noaa_rows = [
        {
            "timestamp_utc": row["timestamp_utc"],
            "air_temperature_c": 24.0,
            "dew_point_c": 18.0,
            "wind_speed_m_s": 1.0,
            "sky_cover_code": "04",
        }
        for row in dataset["canonical"]["records"]
    ]
    joined = join_nrel_noaa_weather(
        dataset,
        {"canonical_records": noaa_rows, "provenance": {"source": "synthetic test fixture"}},
    )
    generation = solar_generation_from_weather(joined, 10.0, asset_id="DHAKA_PV_PROXY")
    assert len(joined["records"]) == 168
    assert generation["canonical"]["records"][0]["available_generation_kw"] == pytest.approx(
        min(10.0, 10.0 * dataset["records"][0]["irradiance_w_m2"] / 1000)
    )
    assert joined["provenance"]["nsrdb_source"]["source"].startswith("NSRDB from")


def test_joined_weather_derives_valid_solar_and_drives_existing_simulation_loader(tmp_path):
    nrel_raw = tmp_path / "nsrdb.csv"
    nrel_raw.write_text(
        "Source,NSRDB Himawari PSM v3\n"
        "Year,Month,Day,Hour,Minute,GHI,DNI,DHI,Temperature,Wind Speed\n"
        "2024,1,1,0,0,500,400,100,25,2.5\n",
        encoding="utf-8",
    )
    joined = join_nrel_noaa_weather(nrel.load_nrel(nrel_raw), noaa.load_noaa())
    generation = solar_generation_from_weather(joined, 10.0, asset_id="DHAKA_PV_PROXY")
    assert generation["canonical"]["records"][0]["available_generation_kw"] == 5

    timestamp = generation["data"][0]["timestamp_utc"]
    scenario = {
        "buildings": [{"id": "B01"}],
        "solar": {"asset_id": "DHAKA_PV_PROXY"},
        "wind": {"asset_id": "W01"},
    }

    def source(source_id, record_type, records, units, currency=None, metadata=None):
        source_metadata = {"scenario": scenario, **(metadata or {})}
        result = {
            "source_id": source_id,
            "record_type": record_type,
            "measurement_kind": "interval_mean",
            "data": pd.DataFrame(records),
            "units": units,
            "metadata": {
                "source_id": source_id,
                "origin": "simulated",
                "currency_code": currency,
                "source_metadata": source_metadata,
            },
        }
        return result

    sources = [
        source(
            "fixture_demand", "demand",
            [{"timestamp_utc": timestamp, "interval_hours": 1, "building_id": "B01", "building_load_kw": 8}],
            {"interval_hours": "h", "building_load_kw": "kW"},
        ),
        {
            "source_id": generation["source_id"],
            "record_type": "generation",
            "measurement_kind": generation["measurement_kind"],
            "data": pd.DataFrame(generation["data"]),
            "units": generation["units"],
            "metadata": generation["metadata"],
        },
        source(
            "fixture_wind", "generation",
            [{"timestamp_utc": timestamp, "interval_hours": 1, "asset_id": "W01", "generation_type": "wind", "available_generation_kw": 1}],
            {"interval_hours": "h", "available_generation_kw": "kW"},
        ),
        source(
            "fixture_prices", "price",
            [{"timestamp_utc": timestamp, "interval_hours": 1, "grid_id": "GRID01", "import_price": 0.1, "export_price": 0.03}],
            {"interval_hours": "h", "import_price": "USD/kWh", "export_price": "USD/kWh"},
            currency="USD",
        ),
    ]
    simulation_data = prepare_simulation_data(sources, solar_asset_ids=["DHAKA_PV_PROXY"])
    assert simulation_data[0].pv_available_kw == 5
    assert simulation_data.metadata["source_origin_summary"][generation["source_id"]] == "derived_calculated"


def test_weather_join_does_not_fill_missing_timestamps_or_assume_pv_capacity():
    with pytest.raises(WeatherJoinError, match="matching UTC hours"):
        join_nrel_noaa_weather(
            {"canonical": {"records": [{"timestamp_utc": "2024-01-02T00:00:00Z"}]}},
            {"canonical_records": [{"timestamp_utc": "2024-01-01T00:00:00Z"}]},
        )
    with pytest.raises(WeatherJoinError, match="explicitly supplied"):
        solar_generation_from_weather({"canonical": {"records": []}}, 0)


def test_nrel_request_provenance_never_contains_credentials(tmp_path, monkeypatch):
    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return (
                b"Source,NSRDB Himawari PSM v3\n"
                b"Year,Month,Day,Hour,Minute,GHI,DNI,DHI,Temperature,Wind Speed\n"
                b"2020,1,1,12,0,500,400,100,25,2.5\n"
            )

    secret_key = "test-key-not-a-real-credential"
    secret_email = "private-test@example.invalid"
    monkeypatch.setenv("NREL_API_KEY", secret_key)
    monkeypatch.setenv("NREL_EMAIL", secret_email)
    monkeypatch.setattr(nrel, "urlopen", lambda *_args, **_kwargs: Response())
    result = nrel.acquire_nrel(2020, raw_dir=tmp_path)
    sidecar = Path(result["provenance_path"]).read_text(encoding="utf-8")
    assert nrel.API_URL == "https://developer.nlr.gov/api/nsrdb/v2/solar/himawari-download.csv"
    assert "developer.nlr.gov" in sidecar
    assert "omitted" in sidecar
    assert "redacted" in sidecar
    assert secret_key not in sidecar
    assert secret_email not in sidecar


def test_noaa_raw_sample_and_owid_samples_stay_under_500_kb():
    paths = (noaa.SAMPLE_PATH, owid_energy.SAMPLE_PATH)
    assert all(path.is_file() and path.stat().st_size < 500 * 1024 for path in paths)
