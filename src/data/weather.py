"""Join validated Dhaka weather records and derive an explicit PV proxy input."""

from __future__ import annotations

import math

from src.data.schema import validate_dataset


class WeatherJoinError(ValueError):
    """Weather join or derived solar-generation input is invalid."""


def join_nrel_noaa_weather(nrel_dataset: dict, noaa_dataset: dict) -> dict:
    """Join canonical records by exact UTC hour; preserve gaps and source lineage."""
    nrel_rows = nrel_dataset.get("canonical", {}).get("records", [])
    noaa_rows = noaa_dataset.get("canonical_records", [])
    if not nrel_rows or not noaa_rows:
        raise WeatherJoinError("Both validated NSRDB from NLR and NOAA weather records are required.")
    nrel_by_time = {row["timestamp_utc"]: row for row in nrel_rows}
    noaa_by_time = {row["timestamp_utc"]: row for row in noaa_rows}
    common = sorted(nrel_by_time.keys() & noaa_by_time.keys())
    if not common:
        raise WeatherJoinError("NSRDB from NLR and NOAA weather records have no matching UTC hours.")
    joined = []
    for timestamp in common:
        solar = nrel_by_time[timestamp]
        weather = noaa_by_time[timestamp]
        row = {
            "timestamp_utc": timestamp,
            "interval_hours": 1,
            "site_id": "DHAKA_NSRDB_ISD",
        }
        irradiance = solar.get("irradiance_w_m2")
        if irradiance is not None:
            row["irradiance_w_m2"] = irradiance
        # Prefer NSRDB temperature and wind where present; NOAA fills only gaps.
        for field in ("air_temperature_c", "wind_speed_m_s"):
            value = solar.get(field)
            if value is None:
                value = weather.get(field)
            if value is not None:
                row[field] = value
        for field in ("dew_point_c", "sky_cover_code"):
            if weather.get(field) is not None:
                row[field] = weather[field]
        if not any(row.get(name) is not None for name in (
            "irradiance_w_m2", "air_temperature_c", "dew_point_c",
            "wind_speed_m_s", "sky_cover_code", "relative_humidity_fraction",
        )):
            continue
        joined.append(row)
    if not joined:
        raise WeatherJoinError("Matched timestamps have no usable weather observations.")
    units = {"interval_hours": "h"}
    unit_fields = {
        "irradiance_w_m2": "W/m^2",
        "air_temperature_c": "degC",
        "dew_point_c": "degC",
        "wind_speed_m_s": "m/s",
    }
    for field, unit in unit_fields.items():
        if any(row.get(field) is not None for row in joined):
            units[field] = unit
    metadata = {
        "source_id": "joined_nlr_nsrdb_noaa_dhaka_weather",
        "origin": "derived",
        "derived_kind": "calculated",
        "source_metadata": {
            "source": "Exact-hour join of NSRDB from NLR (formerly NREL) Himawari irradiance and NOAA NCEI ISD weather",
            "nsrdb_source": nrel_dataset.get("canonical", {}).get("metadata", {}).get("source_metadata", {}),
            "noaa_source": noaa_dataset.get("provenance", {}),
            "join_key": "timestamp_utc",
            "timezone": "UTC",
            "display_timezone": "Asia/Dhaka",
            "matched_hour_count": len(joined),
            "nrel_unmatched_hours": len(set(nrel_by_time) - set(common)),
            "noaa_unmatched_hours": len(set(noaa_by_time) - set(common)),
            "field_precedence": "NSRDB air temperature and wind where present; NOAA fills only missing values; NOAA dew point and sky-cover code.",
        },
    }
    validated = validate_dataset(joined, "weather", units=units, metadata=metadata)
    return {"records": joined, "canonical": validated, "provenance": metadata["source_metadata"]}


def solar_generation_from_weather(
    weather_dataset: dict,
    capacity_kw: float,
    *,
    asset_id: str = "DHAKA_PV_PROXY",
) -> dict:
    """Create a schema-valid PV proxy generation source consumable by the simulator.

    The clear-sky proxy is limited to the caller-supplied capacity and uses
    capacity * GHI/1000; it is not a site-specific PV performance model.
    """
    if isinstance(capacity_kw, bool) or not isinstance(capacity_kw, (int, float)) or not math.isfinite(capacity_kw) or capacity_kw <= 0:
        raise WeatherJoinError("capacity_kw must be a finite positive value explicitly supplied by the caller.")
    if not isinstance(asset_id, str) or not asset_id.strip():
        raise WeatherJoinError("asset_id must be nonempty text.")
    weather_rows = weather_dataset.get("canonical", {}).get("records", [])
    records = []
    for weather in weather_rows:
        ghi = weather.get("irradiance_w_m2")
        if ghi is None:
            continue
        power = min(float(capacity_kw), float(capacity_kw) * ghi / 1000.0)
        records.append({
            "timestamp_utc": weather["timestamp_utc"],
            "interval_hours": 1,
            "asset_id": asset_id,
            "generation_type": "solar",
            "available_generation_kw": power,
            "generation_capacity_kw": float(capacity_kw),
        })
    if not records:
        raise WeatherJoinError("Joined weather has no irradiance observations for solar generation.")
    units = {
        "interval_hours": "h",
        "available_generation_kw": "kW",
        "generation_capacity_kw": "kW",
    }
    metadata = {
        "source_id": "nlr_noaa_dhaka_solar_proxy",
        "origin": "derived",
        "derived_kind": "calculated",
        "source_metadata": {
            "source": "Derived from joined NSRDB from NLR (formerly NREL) GHI and NOAA ISD weather",
            "weather_source": weather_dataset.get("provenance", {}),
            "scenario": {"solar": {"asset_id": asset_id}},
            "asset_id": asset_id,
            "capacity_kw": float(capacity_kw),
            "capacity_origin": "explicit caller-supplied assumption; not measured",
            "conversion": "available_generation_kw = min(capacity_kw, capacity_kw * GHI_W_m2 / 1000)",
            "limitations": "Simple irradiance-ratio proxy; no panel tilt, azimuth, temperature coefficient, inverter loss, shading, or site calibration.",
            "timezone": "UTC",
        },
    }
    validated = validate_dataset(records, "generation", units=units, metadata=metadata)
    return {
        "source_id": metadata["source_id"],
        "record_type": "generation",
        "measurement_kind": "interval_mean",
        "data": records,
        "units": units,
        "metadata": metadata,
        "canonical": validated,
    }
