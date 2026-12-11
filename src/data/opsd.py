"""Open Power System Data hourly country-level series.

The upstream package does not declare one blanket data license. Its legal
notice warns that source-specific rights may apply; consult the package
metadata and upstream terms before redistributing any downloaded rows.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

import pandas as pd

from src.data.acquisition import AcquisitionError, acquire_dataset


VERSION = "2020-10-06"
SOURCE_URL = (
    "https://data.open-power-system-data.org/time_series/"
    f"{VERSION}/time_series_60min_singleindex.csv"
)
DATAPACKAGE_URL = (
    "https://data.open-power-system-data.org/time_series/"
    f"{VERSION}/datapackage.json"
)
LICENSE_URL = "https://open-power-system-data.org/terms"
PUBLISHER_SHA256 = "6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8"
ATTRIBUTION = (
    "Open Power System Data. 2020. Data Package Time series. "
    "Version 2020-10-06. https://doi.org/10.25832/time_series/2020-10-06. "
    "(Primary data from various sources, for a complete list see URL)."
)
LICENSE_NOTICE = (
    "No single blanket data license is declared for this package; upstream "
    "source-specific rights may apply. Review the package metadata and terms "
    "before redistribution."
)
RAW_FILENAME = "time_series_60min_singleindex.csv"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "opsd"
SAMPLE_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "samples"
    / "opsd"
    / "opsd_format_synthetic_fixture.csv"
)
COUNTRY_PATTERN = re.compile(r"^[A-Z]{2}$")
MAX_BYTES = 150 * 1024 * 1024


class OPSDError(ValueError):
    """OPSD source, cache, range, or data validation failed."""


def _country_columns(country: str) -> dict[str, str]:
    if not isinstance(country, str) or not COUNTRY_PATTERN.fullmatch(country):
        raise OPSDError("country must be a two-letter uppercase ISO country code.")
    return {
        "timestamp_utc": "utc_timestamp",
        "demand_mw": f"{country}_load_actual_entsoe_transparency",
        "solar_mw": f"{country}_solar_generation_actual",
        "wind_mw": f"{country}_wind_generation_actual",
    }


def _source(country: str) -> dict:
    columns = _country_columns(country)
    return {
        "id": f"opsd_time_series_{VERSION}_{country}",
        "category": "demand",
        "description": (
            f"OPSD {VERSION} hourly country-level load, solar and wind actuals "
            f"for {country}. {ATTRIBUTION}"
        ),
        "type": "http",
        "local_path": None,
        "download_url": SOURCE_URL,
        "filename": RAW_FILENAME,
        "expected_columns": list(columns.values()),
        "units": {
            columns["timestamp_utc"]: "ISO 8601 UTC datetime",
            columns["demand_mw"]: "MW",
            columns["solar_mw"]: "MW",
            columns["wind_mw"]: "MW",
        },
        "time_resolution": "60 minutes",
        "time_zone": "UTC",
        "license": LICENSE_NOTICE,
        "status": "verified",
        "sha256": PUBLISHER_SHA256,
    }


def acquire_opsd(country: str = "DE", *, raw_dir: str | Path = RAW_DIR) -> dict:
    """Acquire the publisher's byte-preserved file; existing files are never replaced."""
    try:
        result = acquire_dataset(
            _source(country),
            raw_dir,
            allow_large=True,
            max_bytes=MAX_BYTES,
            timeout=90,
        )
    except AcquisitionError as exc:
        raise OPSDError(str(exc)) from exc
    _enrich_acquisition_sidecar(Path(raw_dir) / RAW_FILENAME, country)
    return result


def _enrich_acquisition_sidecar(path: Path, country: str) -> None:
    """Keep package-level attribution beside the byte-preserved raw download."""
    metadata_path = path.with_name(path.name + ".metadata.json")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise OPSDError(f"Cannot update OPSD provenance sidecar: {exc}") from exc
    metadata.update(
        {
            "source_url": SOURCE_URL,
            "datapackage_url": DATAPACKAGE_URL,
            "version": VERSION,
            "license_url": LICENSE_URL,
            "license_notice": LICENSE_NOTICE,
            "attribution": ATTRIBUTION,
            "retrieved_at_utc": metadata.get("acquired_at_utc"),
            "country_scope": country,
        }
    )
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=metadata_path.parent,
            prefix=".opsd-metadata-",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(metadata, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, metadata_path)
    except OSError as exc:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise OPSDError(f"Cannot publish OPSD provenance sidecar: {exc}") from exc


def _utc_bound(value, name: str) -> pd.Timestamp:
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError) as exc:
        raise OPSDError(f"{name} must be a valid UTC date or timestamp.") from exc
    if pd.isna(stamp):
        raise OPSDError(f"{name} must be a valid UTC date or timestamp.")
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    else:
        stamp = stamp.tz_convert("UTC")
    if stamp != stamp.floor("h"):
        raise OPSDError(f"{name} must fall on an hourly UTC boundary.")
    return stamp


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as exc:
        raise OPSDError(f"Cannot read OPSD file {path}: {exc}") from exc
    return digest.hexdigest()


def _read_sidecar(path: Path) -> dict:
    sidecar = path.with_name(path.name + ".metadata.json")
    if not sidecar.is_file():
        return {}
    try:
        value = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise OPSDError(f"Invalid OPSD acquisition metadata: {exc}") from exc
    if not isinstance(value, dict):
        raise OPSDError("OPSD acquisition metadata must be a JSON object.")
    return value


def load_opsd(
    country: str = "DE",
    *,
    start=None,
    end=None,
    raw_dir: str | Path = RAW_DIR,
    source_path: str | Path | None = None,
    allow_synthetic_fixture: bool = False,
) -> dict:
    """Load selected hourly MW observations; end is exclusive and all bounds are UTC.

    With no bounds, the last 30 days available in the cached source are returned.
    The synthetic fixture is used only when explicitly requested and is never
    represented as OPSD observations.
    """
    columns = _country_columns(country)
    path = (
        Path(source_path)
        if source_path is not None
        else SAMPLE_PATH
        if allow_synthetic_fixture
        else Path(raw_dir) / RAW_FILENAME
    )
    fixture = path.resolve() == SAMPLE_PATH.resolve()
    if not path.is_file():
        raise OPSDError(
            f"OPSD cache is missing at {path}. Run "
            "python -m src.data.opsd --download to acquire the official source."
        )
    if fixture and country != "DE":
        raise OPSDError("The offline synthetic fixture contains only DE-shaped columns.")

    digest = _sha256(path)
    sidecar = _read_sidecar(path)
    if fixture:
        if not digest:
            raise OPSDError("Synthetic fixture checksum could not be calculated.")
        expected = columns
        actual = pd.read_csv(path, nrows=0).columns.tolist()
        if not set(expected.values()).issubset(actual):
            raise OPSDError("Synthetic fixture does not match the declared OPSD column layout.")
    else:
        if digest != PUBLISHER_SHA256:
            raise OPSDError("OPSD file does not match the publisher's verified SHA-256.")
        if sidecar.get("sha256") and digest != sidecar["sha256"]:
            raise OPSDError("Cached OPSD file no longer matches its acquisition SHA-256.")
        if sidecar.get("expected_sha256") and digest != sidecar["expected_sha256"]:
            raise OPSDError("Cached OPSD file does not match the publisher's SHA-256.")
        expected = columns
        try:
            actual = pd.read_csv(path, nrows=0).columns.tolist()
        except (OSError, ValueError, UnicodeError) as exc:
            raise OPSDError(f"Cannot read OPSD CSV headers: {exc}") from exc
        missing_columns = set(expected.values()) - set(actual)
        if missing_columns:
            raise OPSDError(
                f"Country {country} is not available in OPSD package {VERSION}: "
                f"{sorted(missing_columns)}."
            )
    try:
        frame = pd.read_csv(
            path,
            usecols=list(expected.values()),
            parse_dates=[expected["timestamp_utc"]],
        )
    except (OSError, ValueError, UnicodeError) as exc:
        raise OPSDError(f"Cannot parse OPSD time-series CSV: {exc}") from exc
    frame = frame.rename(columns={value: key for key, value in expected.items()})
    timestamps = pd.to_datetime(frame["timestamp_utc"], utc=True, errors="coerce")
    if timestamps.isna().any():
        raise OPSDError("OPSD data contains invalid UTC timestamps.")
    frame["timestamp_utc"] = timestamps
    if frame["timestamp_utc"].duplicated().any():
        raise OPSDError("OPSD data contains duplicate hourly timestamps.")
    for column in ("demand_mw", "solar_mw", "wind_mw"):
        values = pd.to_numeric(frame[column], errors="coerce")
        invalid = values.notna() & (~values.map(math.isfinite) | (values < 0))
        if invalid.any():
            raise OPSDError(f"OPSD column {column} contains invalid or negative values.")
        frame[column] = values
    frame = frame.sort_values("timestamp_utc").reset_index(drop=True)
    if frame.empty:
        raise OPSDError("OPSD source contains no rows.")

    last_exclusive = frame["timestamp_utc"].max() + pd.Timedelta(hours=1)
    finish = _utc_bound(end, "end") if end is not None else last_exclusive
    begin = (
        _utc_bound(start, "start")
        if start is not None
        else finish - pd.Timedelta(days=30)
    )
    if finish <= begin:
        raise OPSDError("end must be later than start; end is exclusive.")
    selected = frame[
        (frame["timestamp_utc"] >= begin) & (frame["timestamp_utc"] < finish)
    ].copy()
    if selected.empty:
        raise OPSDError("No OPSD rows fall within the requested UTC date range.")

    if fixture:
        provenance = {
            "source": "synthetic offline OPSD-format fixture",
            "source_url": None,
            "version": None,
            "license": "See data/samples/opsd/LICENSE.txt.",
            "attribution": "No OPSD records are included in this synthetic fixture.",
            "retrieved_at_utc": None,
            "sha256": digest,
            "synthetic": True,
            "country_scope": country,
        }
    else:
        provenance = {
            "source": "Open Power System Data country-level electricity series",
            "source_url": SOURCE_URL,
            "datapackage_url": DATAPACKAGE_URL,
            "license_url": LICENSE_URL,
            "version": VERSION,
            "license": LICENSE_NOTICE,
            "attribution": ATTRIBUTION,
            "retrieved_at_utc": sidecar.get("acquired_at_utc"),
            "sha256": digest,
            "publisher_sha256": PUBLISHER_SHA256,
            "synthetic": False,
            "country_scope": country,
            "upstream_source": "ENTSO-E Transparency and other sources listed by OPSD",
        }
    provenance.update(
        {
            "timezone": "UTC",
            "resolution": "60 minutes",
            "units": {"demand_mw": "MW", "solar_mw": "MW", "wind_mw": "MW"},
            "coverage_start_utc": selected["timestamp_utc"].min().isoformat(),
            "coverage_end_exclusive_utc": (
                selected["timestamp_utc"].max() + pd.Timedelta(hours=1)
            ).isoformat(),
            "requested_start_utc": begin.isoformat(),
            "requested_end_exclusive_utc": finish.isoformat(),
            "row_count": len(selected),
            "transformations": ["Selected country series and UTC date range; MW retained."],
        }
    )
    return {
        "data": selected.reset_index(drop=True),
        "provenance": provenance,
        "missing_values": {
            column: int(selected[column].isna().sum())
            for column in ("demand_mw", "solar_mw", "wind_mw")
        },
    }


def opsd_records_for_dashboard(dataset: dict) -> list[dict]:
    """Convert OPSD MW profiles to the dashboard's kW time-series shape."""
    if not isinstance(dataset, dict) or not isinstance(dataset.get("data"), pd.DataFrame):
        raise OPSDError("Expected a loaded OPSD dataset.")
    frame = dataset["data"]
    source_scope = (
        "synthetic OPSD-format fixture"
        if dataset.get("provenance", {}).get("synthetic")
        else "country-level grid data"
    )
    records = []
    for row in frame.to_dict("records"):
        def kilowatts(value):
            return None if pd.isna(value) else round(float(value) * 1000, 3)

        records.append(
            {
                "timestamp": row["timestamp_utc"].isoformat().replace("+00:00", "Z"),
                "demand_kw": kilowatts(row["demand_mw"]),
                "solar_kw": kilowatts(row["solar_mw"]),
                "wind_kw": kilowatts(row["wind_mw"]),
                "source_unit": "MW",
                "source_scope": source_scope,
            }
        )
    return records


def canonical_opsd_sources(dataset: dict) -> list[dict]:
    """Map the three country series through the shared cleaning/schema pipeline."""
    from src.data.cleaning import clean_dataframe, load_cleaning_config

    if not isinstance(dataset, dict) or not isinstance(dataset.get("data"), pd.DataFrame):
        raise OPSDError("Expected a loaded OPSD dataset.")
    provenance = dataset.get("provenance", {})
    if not isinstance(provenance.get("synthetic"), bool):
        raise OPSDError("Dataset provenance must explicitly identify whether data is synthetic.")
    frame = dataset["data"]
    if frame.empty:
        raise OPSDError("No OPSD rows are available for canonical mapping.")
    if frame[["demand_mw", "solar_mw", "wind_mw"]].isna().any().any():
        raise OPSDError("Missing OPSD observations must be resolved explicitly before simulation.")

    country = dataset["provenance"]["country_scope"]
    provenance = deepcopy(provenance)
    origin = "simulated" if provenance["synthetic"] else "measured"
    timestamp = frame["timestamp_utc"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    config = load_cleaning_config()
    config["source_timezone"] = "UTC"
    config["duplicates"] = "error"
    config["outliers"]["method"] = "disabled"

    def clean(kind, source_id, raw_frame, mapping, units):
        policy = deepcopy(config)
        policy["column_mapping"] = mapping
        metadata = {
            "source_id": source_id,
            "origin": origin,
            "synthetic": provenance["synthetic"],
            "source_metadata": {
                **deepcopy(provenance),
                "source_columns": list(raw_frame.columns),
                "country_scope": country,
                "dataset_label": (
                    "SYNTHETIC_OFFLINE_OPSD_FORMAT_FIXTURE"
                    if provenance["synthetic"]
                    else "COUNTRY_LEVEL_GRID_DATA_NOT_CAMPUS_DATA"
                ),
            },
        }
        try:
            result = clean_dataframe(
                raw_frame,
                kind,
                units=units,
                metadata=metadata,
                config=policy,
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise OPSDError(f"Cannot map OPSD {kind} series through canonical cleaning: {exc}") from exc
        if result["report"]["canonical_validation"]["status"] != "passed":
            raise OPSDError(
                f"Canonical validation failed for OPSD source {source_id}: "
                f"{result['report']['canonical_validation'].get('reason')}"
            )
        return {
            "source_id": source_id,
            "record_type": kind,
            "measurement_kind": "interval_mean",
            "data": result["data"],
            "units": result["units"],
            "metadata": result["metadata"],
            "report": result["report"],
        }

    interval = [1.0] * len(frame)
    demand = pd.DataFrame(
        {
            "timestamp_utc": timestamp,
            "interval_hours": interval,
            "building_id": f"{country}_COUNTRY_LOAD",
            "demand_mw": frame["demand_mw"].tolist(),
        }
    )
    sources = [
        clean(
            "demand",
            f"opsd_{country}_country_load",
            demand,
            {"demand_mw": "building_load_kw"},
            {"interval_hours": "h", "demand_mw": "MW"},
        )
    ]
    for generation_type in ("solar", "wind"):
        raw_column = f"{generation_type}_mw"
        generation = pd.DataFrame(
            {
                "timestamp_utc": timestamp,
                "interval_hours": interval,
                "asset_id": f"{country}_{generation_type.upper()}_ACTUAL",
                "generation_type": generation_type,
                raw_column: frame[raw_column].tolist(),
            }
        )
        sources.append(
            clean(
                "generation",
                f"opsd_{country}_{generation_type}_actual",
                generation,
                {raw_column: "available_generation_kw"},
                {"interval_hours": "h", raw_column: "MW"},
            )
        )
    return sources


def prepare_opsd_simulation_data(
    dataset: dict,
    *,
    target_peak_kw: float,
):
    """Prepare existing simulator input with explicit scaling and synthetic tariff.

    National-grid profiles are scaled to fit the project's hypothetical asset
    and grid limits. The tariff is generated from the existing synthetic
    scenario configuration; neither transformation is represented as measured.
    """
    from src.data.synthetic import generate_synthetic, load_scenario
    from src.simulation.config import load_simulation_config
    from src.simulation.data_loader import prepare_simulation_data
    from src.data.schema import validate_dataset

    if (
        isinstance(target_peak_kw, bool)
        or not isinstance(target_peak_kw, (int, float))
        or not math.isfinite(target_peak_kw)
        or target_peak_kw <= 0
    ):
        raise OPSDError("target_peak_kw must be a positive finite number.")
    provenance = dataset.get("provenance", {}) if isinstance(dataset, dict) else {}
    if provenance.get("synthetic") is not False:
        raise OPSDError("Simulator adapter requires actual OPSD observations, not the synthetic fixture.")
    raw = dataset.get("data")
    if not isinstance(raw, pd.DataFrame) or raw.empty:
        raise OPSDError("Expected nonempty OPSD observations.")
    times = pd.DatetimeIndex(raw["timestamp_utc"])
    if len(times) != len(pd.date_range(times[0], times[-1], freq="h")):
        raise OPSDError("Simulator inputs require complete hourly OPSD coverage without gaps.")

    scenario = load_scenario()
    physical = load_simulation_config()
    if target_peak_kw > physical.grid.import_limit_kw:
        raise OPSDError(
            f"target_peak_kw exceeds the configured grid import limit "
            f"({physical.grid.import_limit_kw:g} kW)."
        )
    peaks_kw = {
        "demand": float(raw["demand_mw"].max()) * 1000,
        "solar": float(raw["solar_mw"].max()) * 1000,
        "wind": float(raw["wind_mw"].max()) * 1000,
    }
    limits_kw = {
        "demand": target_peak_kw,
        "solar": scenario["solar"]["capacity_kw"],
        "wind": scenario["wind"]["capacity_kw"],
    }
    if any(value <= 0 or not math.isfinite(value) for value in peaks_kw.values()):
        raise OPSDError("OPSD series must have a positive finite peak for simulator scaling.")
    scale = min(limits_kw[key] / peaks_kw[key] for key in peaks_kw)
    sources = canonical_opsd_sources(dataset)
    for source in sources:
        column = "building_load_kw" if source["record_type"] == "demand" else "available_generation_kw"
        source["data"][column] = source["data"][column] * scale
        source["metadata"]["origin"] = "derived"
        source["metadata"]["derived_kind"] = "calculated"
        source["metadata"]["source_metadata"]["simulation_adapter"] = {
            "power_scale": scale,
            "target_peak_kw": target_peak_kw,
            "scale_caps_kw": limits_kw,
            "origin": "scaled country-level OPSD measurements",
            "synthetic": False,
        }
        validate_dataset(
            source["data"].to_dict("records"),
            source["record_type"],
            units=source["units"],
            metadata=source["metadata"],
        )

    price_scenario = deepcopy(scenario)
    price_scenario["start_utc"] = times[0].isoformat().replace("+00:00", "Z")
    price_scenario["hours"] = len(raw)
    price_scenario["generate_categories"] = ["grid_prices"]
    synthetic_prices = generate_synthetic(price_scenario)
    if not synthetic_prices["sources"]:
        raise OPSDError("Existing synthetic price scenario did not provide a tariff source.")
    sources.extend(synthetic_prices["sources"])
    country = provenance["country_scope"]
    try:
        return prepare_simulation_data(
            sources,
            building_ids=[f"{country}_COUNTRY_LOAD"],
            solar_asset_ids=[f"{country}_SOLAR_ACTUAL"],
            wind_asset_ids=[f"{country}_WIND_ACTUAL"],
            grid_id=price_scenario["prices"]["grid_id"],
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise OPSDError(f"Could not prepare OPSD-derived simulator inputs: {exc}") from exc


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Acquire and inspect the OPSD hourly package.")
    parser.add_argument("--country", default="DE")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--start", help="UTC inclusive start (hourly boundary)")
    parser.add_argument("--end", help="UTC exclusive end (hourly boundary)")
    args = parser.parse_args(argv)
    if args.download:
        result = acquire_opsd(args.country)
        print(json.dumps(result, indent=2))
    dataset = load_opsd(args.country, start=args.start, end=args.end)
    print(json.dumps(dataset["provenance"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
