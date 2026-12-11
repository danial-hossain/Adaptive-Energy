"""NREL NSRDB PSM3 acquisition and canonical weather records.

The API credential is read only at request time and is never written to
provenance, exceptions, or logs. Tests use the committed offline sample.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from src.data.schema import validate_dataset

ROOT = Path(__file__).resolve().parents[2]
API_URL = "https://developer.nrel.gov/api/nsrdb/v2/solar/psm3-download.csv"
LICENSE_URL = "https://nsrdb.nrel.gov/data-sets"
RAW_DIR = ROOT / "data" / "raw" / "nrel"
RAW_NAME_TEMPLATE = "nsrdb_dhaka_{year}.csv"
SAMPLE_PATH = ROOT / "data" / "samples" / "nrel" / "nsrdb_dhaka_sample.csv"
MAX_BYTES = 30 * 1024 * 1024
ATTRIBUTES = ("ghi", "dni", "dhi", "air_temperature", "wind_speed")


class NRELDataError(ValueError):
    """NSRDB credentials, source, parsing, or provenance failure."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _credentials() -> tuple[str, str]:
    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env", override=False)
    except ImportError:
        pass
    api_key = os.environ.get("NREL_API_KEY", "").strip()
    email = os.environ.get("NREL_EMAIL", "").strip()
    if not api_key or not email:
        raise NRELDataError("NREL_API_KEY and NREL_EMAIL must be configured on the backend.")
    return api_key, email


def _request_params(year: int, api_key: str, email: str) -> dict[str, str]:
    if isinstance(year, bool) or not isinstance(year, int) or not 2007 <= year <= 2035:
        raise NRELDataError("year must be an integer from 2007 through 2035.")
    return {
        "api_key": api_key,
        "wkt": "POINT(90.41 23.81)",
        "names": str(year),
        "attributes": ",".join(ATTRIBUTES),
        "interval": "60",
        "utc": "true",
        "email": email,
        "full_name": "Adaptive Energy research",
        "affiliation": "Research",
        "reason": "Research and reproducibility",
        "mailing_list": "false",
    }


def _write_json(path: Path, metadata: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def acquire_nrel(year: int = 2022, *, raw_dir: str | Path = RAW_DIR) -> dict:
    """Fetch one PSM3 year for the Dhaka point; existing raw files are preserved."""
    api_key, email = _credentials()
    params = _request_params(year, api_key, email)
    path = Path(raw_dir) / RAW_NAME_TEMPLATE.format(year=year)
    sidecar = path.with_name(path.name + ".metadata.json")
    if path.exists():
        payload = path.read_bytes()
        if not payload or len(payload) > MAX_BYTES:
            raise NRELDataError("Cached NREL file is empty or exceeds the supported size.")
        return {
            "path": str(path),
            "sha256": _sha256(payload),
            "cached": True,
            "provenance_path": str(sidecar) if sidecar.exists() else None,
        }

    request = Request(API_URL + "?" + urlencode(params), headers={"User-Agent": "AdaptiveEnergyBrain/1.0"})
    try:
        with urlopen(request, timeout=120) as response:
            payload = response.read(MAX_BYTES + 1)
            status = response.status
    except HTTPError as exc:
        raise NRELDataError(f"NSRDB request failed with HTTP {exc.code}; verify access and parameters.") from None
    except (URLError, TimeoutError, OSError):
        raise NRELDataError("NSRDB request could not reach the public API.") from None
    if status != 200 or not payload or len(payload) > MAX_BYTES or payload.lstrip().startswith(b"{"):
        raise NRELDataError("NSRDB returned an error or an unsupported response.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".nrel-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    except OSError as exc:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise NRELDataError("Could not save the NREL response to the raw cache.") from exc
    metadata = {
        "source": "NREL National Solar Radiation Database, PSM3",
        "source_url": API_URL,
        "license_url": LICENSE_URL,
        "request_parameters": {
            "wkt": params["wkt"],
            "names": params["names"],
            "attributes": params["attributes"],
            "interval": params["interval"],
            "utc": params["utc"],
            "email": "redacted",
            "api_key": "omitted",
        },
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "sha256": _sha256(payload),
        "bytes": len(payload),
        "attribution": "National Renewable Energy Laboratory (NREL), NSRDB PSM3.",
    }
    _write_json(sidecar, metadata)
    return {"path": str(path), "sha256": metadata["sha256"], "cached": False, "provenance_path": str(sidecar)}


def _float(value: str, context: str) -> float | None:
    if value.strip() in {"", "NA", "N/A", "null"}:
        return None
    try:
        result = float(value)
    except ValueError as exc:
        raise NRELDataError(f"Invalid numeric field {context} in NSRDB CSV.") from exc
    if context != "Temperature" and result < 0:
        raise NRELDataError(f"Invalid numeric field {context} in NSRDB CSV.")
    return result


def _raw_rows(path: Path) -> list[dict]:
    try:
        content = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise NRELDataError("Cannot read the NSRDB CSV file.") from exc
    rows = list(csv.reader(io.StringIO(content)))
    header_names = {"Year", "Month", "Day", "Hour", "Minute", "GHI", "DNI", "DHI", "Temperature", "Wind Speed"}
    header_index = next((index for index, row in enumerate(rows) if header_names <= set(row)), None)
    if header_index is None:
        raise NRELDataError("NSRDB CSV does not contain the expected PSM3 hourly header.")
    header = rows[header_index]
    names = ("Year", "Month", "Day", "Hour", "Minute", "GHI", "DNI", "DHI", "Temperature", "Wind Speed")
    indexes = {name: header.index(name) for name in names}
    records = []
    for row_number, row in enumerate(rows[header_index + 1:], start=header_index + 2):
        if len(row) <= max(indexes.values()) or not row[indexes["Year"]].strip().isdigit():
            continue
        try:
            stamp = datetime(
                int(row[indexes["Year"]]), int(row[indexes["Month"]]), int(row[indexes["Day"]]),
                int(row[indexes["Hour"]]), int(row[indexes["Minute"]]), tzinfo=timezone.utc,
            )
        except ValueError as exc:
            raise NRELDataError(f"Invalid timestamp in NSRDB row {row_number}.") from exc
        if stamp.minute not in (0, 30):
            raise NRELDataError(f"Unexpected NSRDB interval minute in row {row_number}.")
        if stamp.minute == 30:
            stamp -= timedelta(minutes=30)
        records.append({
            "timestamp_utc": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "interval_hours": 1,
            "site_id": "NSRDB_DHAKA",
            "irradiance_w_m2": _float(row[indexes["GHI"]], "GHI"),
            "air_temperature_c": _float(row[indexes["Temperature"]], "Temperature"),
            "wind_speed_m_s": _float(row[indexes["Wind Speed"]], "Wind Speed"),
            "dni_w_m2": _float(row[indexes["DNI"]], "DNI"),
            "dhi_w_m2": _float(row[indexes["DHI"]], "DHI"),
        })
    if not records:
        raise NRELDataError("NSRDB response contained no hourly records.")
    return records


def load_nrel(path: str | Path = SAMPLE_PATH, *, source_metadata: dict | None = None) -> dict:
    """Load an NSRDB sample/raw file and validate its canonical weather rows."""
    source_path = Path(path)
    if not source_path.is_file():
        raise NRELDataError(f"NSRDB file is unavailable: {source_path.name}.")
    if source_metadata is None:
        provenance_path = source_path.with_suffix(".provenance.json")
        if provenance_path.exists():
            source_metadata = json.loads(provenance_path.read_text(encoding="utf-8"))
        else:
            source_metadata = {
                "source": "NREL NSRDB PSM3",
                "source_url": API_URL,
                "license_url": LICENSE_URL,
                "sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
            }
    if source_path == SAMPLE_PATH:
        rows = []
        with source_path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                rows.append({
                    "timestamp_utc": row["timestamp_utc"],
                    "interval_hours": 1,
                    "site_id": "NSRDB_DHAKA",
                    "irradiance_w_m2": _float(row["ghi_w_m2"], "GHI"),
                    "air_temperature_c": _float(row["air_temperature_c"], "Temperature"),
                    "wind_speed_m_s": _float(row["wind_speed_m_s"], "Wind Speed"),
                    "dni_w_m2": _float(row["dni_w_m2"], "DNI"),
                    "dhi_w_m2": _float(row["dhi_w_m2"], "DHI"),
                })
    else:
        rows = _raw_rows(source_path)
    canonical = [
        {key: value for key, value in row.items() if key in {"timestamp_utc", "interval_hours", "site_id", "irradiance_w_m2", "air_temperature_c", "wind_speed_m_s"}}
        for row in rows
    ]
    units = {"interval_hours": "h"}
    for field, unit in (("irradiance_w_m2", "W/m^2"), ("air_temperature_c", "degC"), ("wind_speed_m_s", "m/s")):
        if any(row.get(field) is not None for row in canonical):
            units[field] = unit
    validated = validate_dataset(
        canonical,
        "weather",
        units=units,
        metadata={
            "source_id": "nrel_nsrdb_dhaka",
            "origin": "measured",
            "source_metadata": {**source_metadata, "location": {"latitude": 23.81, "longitude": 90.41}, "timezone": "UTC", "units_source": "NSRDB PSM3"},
        },
    )
    return {"records": rows, "canonical": validated, "provenance": source_metadata}


def write_sample(records: list[dict], provenance: dict, *, path: str | Path = SAMPLE_PATH, max_bytes: int = 500 * 1024) -> dict:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fields = ("timestamp_utc", "ghi_w_m2", "dni_w_m2", "dhi_w_m2", "air_temperature_c", "wind_speed_m_s")
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow({
                "timestamp_utc": row["timestamp_utc"],
                "ghi_w_m2": row.get("irradiance_w_m2"),
                "dni_w_m2": row.get("dni_w_m2"),
                "dhi_w_m2": row.get("dhi_w_m2"),
                "air_temperature_c": row.get("air_temperature_c"),
                "wind_speed_m_s": row.get("wind_speed_m_s"),
            })
    size = target.stat().st_size
    if size > max_bytes:
        target.unlink()
        raise NRELDataError("NREL sample exceeds the 500 KB sample contract.")
    sample_provenance = {
        **provenance,
        "sample_path": str(target.relative_to(ROOT)).replace("\\", "/"),
        "sample_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "sample_bytes": size,
        "row_count": len(records),
        "sample_contains_public_data": True,
    }
    _write_json(target.with_suffix(".provenance.json"), sample_provenance)
    return sample_provenance
