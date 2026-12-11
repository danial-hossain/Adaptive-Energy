"""NOAA NCEI Global Hourly (ISD) acquisition and canonical weather records."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import re
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.data.schema import validate_dataset

ROOT = Path(__file__).resolve().parents[2]
STATION_ID = "41922099999"
STATION_NAME = "HAZRAT SHAHJALAL INTL"
STATION_LATITUDE = 23.843333
STATION_LONGITUDE = 90.397781
ISD_HISTORY_URL = "https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv"
NCEI_URL_TEMPLATE = "https://www.ncei.noaa.gov/data/global-hourly/access/{year}/{station_id}.csv"
S3_URL_TEMPLATE = "https://noaa-global-hourly-pds.s3.amazonaws.com/{year}/{station_id}.csv"
LICENSE_URL = "https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database"
RAW_DIR = ROOT / "data" / "raw" / "noaa"
SAMPLE_PATH = ROOT / "data" / "samples" / "noaa" / "noaa_dhaka_2024.csv"
MAX_BYTES = 50 * 1024 * 1024


class NOAADataError(ValueError):
    """NOAA source, station, parsing, range, or provenance failure."""


def _fetch(url: str, max_bytes: int = MAX_BYTES) -> bytes:
    request = Request(url, headers={"User-Agent": "AdaptiveEnergyBrain/1.0"})
    try:
        with urlopen(request, timeout=60) as response:
            content = response.read(max_bytes + 1)
    except HTTPError as exc:
        raise NOAADataError(f"NOAA request failed with HTTP {exc.code}.") from None
    except (URLError, TimeoutError, OSError):
        raise NOAADataError("NOAA request could not reach the public data service.") from None
    prefix = content[:512].lstrip().lower()
    if not content or len(content) > max_bytes or b"<html" in prefix or prefix.startswith(b"<!doctype"):
        raise NOAADataError("NOAA returned an empty, oversized, or non-CSV response.")
    return content


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def find_nearest_dhaka_station(*, history_csv: bytes | None = None) -> dict:
    """Find the nearest current Bangladesh ISD station from NOAA's station index."""
    content = history_csv if history_csv is not None else _fetch(ISD_HISTORY_URL, 20 * 1024 * 1024)
    rows = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))

    def distance_km(latitude, longitude):
        from math import asin, cos, radians, sin, sqrt

        dlat = radians(latitude - 23.81)
        dlon = radians(longitude - 90.41)
        value = sin(dlat / 2) ** 2 + cos(radians(23.81)) * cos(radians(latitude)) * sin(dlon / 2) ** 2
        return 6371.0 * 2 * asin(sqrt(value))

    candidates = []
    for row in rows:
        if row.get("CTRY", "").strip() != "BG":
            continue
        try:
            latitude = float(row["LAT"])
            longitude = float(row["LON"])
        except (KeyError, ValueError):
            continue
        if row.get("END", "").strip() < "20240101":
            continue
        station_id = row.get("USAF", "").strip() + row.get("WBAN", "").strip()
        if len(station_id) != 11 or not station_id.isdigit():
            continue
        candidates.append((distance_km(latitude, longitude), station_id, row, latitude, longitude))
    if not candidates:
        raise NOAADataError("No current NOAA ISD station was found in the Bangladesh station index.")
    distance, station_id, row, latitude, longitude = min(candidates, key=lambda item: item[0])
    return {
        "station_id": station_id,
        "station_name": row["STATION NAME"].strip(),
        "latitude": latitude,
        "longitude": longitude,
        "distance_from_dhaka_km": round(distance, 3),
        "station_index_url": ISD_HISTORY_URL,
        "station_index_sha256": _sha256(content),
    }


def acquire_noaa(year: int = 2024, *, station_id: str = STATION_ID, raw_dir: str | Path = RAW_DIR) -> dict:
    if isinstance(year, bool) or not isinstance(year, int) or not 1901 <= year <= 2035:
        raise NOAADataError("year must be an integer from 1901 through 2035.")
    if not isinstance(station_id, str) or not re.fullmatch(r"\d{11}", station_id):
        raise NOAADataError("station_id must be an 11-digit ISD identifier.")
    path = Path(raw_dir) / f"{station_id}_{year}.csv"
    if path.exists():
        payload = path.read_bytes()
        return {"path": str(path), "sha256": _sha256(payload), "cached": True}
    official_url = NCEI_URL_TEMPLATE.format(year=year, station_id=station_id)
    mirror_url = S3_URL_TEMPLATE.format(year=year, station_id=station_id)
    download_url = official_url
    try:
        payload = _fetch(official_url)
    except NOAADataError:
        payload = _fetch(mirror_url)
        download_url = mirror_url
    try:
        first_line = payload.splitlines()[0].decode("utf-8-sig")
    except (IndexError, UnicodeError) as exc:
        raise NOAADataError("NOAA CSV header is missing or invalid.") from exc
    if "STATION" not in first_line or "DATE" not in first_line:
        payload = _fetch(mirror_url)
        download_url = mirror_url
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".noaa-", suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(payload)
        temp.replace(path)
    except OSError as exc:
        if temp is not None:
            temp.unlink(missing_ok=True)
        raise NOAADataError("Could not save NOAA data to the raw cache.") from exc
    metadata = {
        "source": "NOAA NCEI Global Hourly (Integrated Surface Database)",
        "source_url": official_url,
        "download_url": download_url,
        "license_url": LICENSE_URL,
        "license": "U.S. Government public data; no copyright asserted by NOAA for this dataset.",
        "station": {"id": station_id, "name": STATION_NAME, "latitude": STATION_LATITUDE, "longitude": STATION_LONGITUDE},
        "year": year,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "sha256": _sha256(payload),
        "bytes": len(payload),
    }
    path.with_name(path.name + ".metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return {"path": str(path), "sha256": metadata["sha256"], "cached": False}


def _number(raw: str | None, divisor: float = 10.0) -> float | None:
    if raw is None:
        return None
    token = raw.split(",", 1)[0].strip()
    if not re.fullmatch(r"[+-]?\d+", token):
        return None
    value = int(token)
    if abs(value) >= 9999:
        return None
    return value / divisor


def _wind(raw: str | None) -> float | None:
    if not raw:
        return None
    fields = raw.split(",")
    if len(fields) < 5 or not re.fullmatch(r"\d+", fields[3].strip()):
        return None
    speed = int(fields[3])
    return None if speed >= 9999 else speed / 10.0


def _normalized_number(raw: str | None) -> float | None:
    if raw is None or raw.strip() == "":
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _raw_rows(content: bytes, station_id: str) -> list[dict]:
    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        required = {"STATION", "DATE", "TMP", "DEW", "WND"}
        if not reader.fieldnames or not required <= set(reader.fieldnames):
            raise NOAADataError("NOAA CSV does not contain the expected ISD observation fields.")
        records = []
        for row in reader:
            if row.get("STATION") != station_id:
                continue
            stamp = datetime.fromisoformat(row["DATE"]).replace(tzinfo=timezone.utc)
            if stamp.minute or stamp.second or stamp.microsecond:
                continue
            record = {
                "timestamp_utc": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "interval_hours": 1,
                "site_id": f"NOAA_ISD_{station_id}",
                "air_temperature_c": _number(row.get("TMP")),
                "dew_point_c": _number(row.get("DEW")),
                "wind_speed_m_s": _wind(row.get("WND")),
                "sky_cover_code": (row.get("GA1") or "").split(",", 1)[0].strip() or None,
            }
            if any(record.get(field) is not None for field in ("air_temperature_c", "dew_point_c", "wind_speed_m_s", "sky_cover_code")):
                records.append(record)
    except (OSError, UnicodeError, csv.Error, KeyError, ValueError) as exc:
        if isinstance(exc, NOAADataError):
            raise
        raise NOAADataError("Cannot parse NOAA ISD CSV observations.") from exc
    if not records:
        raise NOAADataError("NOAA file contains no usable hourly observations for the selected station.")
    return records


def load_noaa(
    path: str | Path = SAMPLE_PATH,
    *,
    start: str | None = None,
    end: str | None = None,
    station_id: str = STATION_ID,
    source_metadata: dict | None = None,
) -> dict:
    """Load a sample/raw NOAA CSV with optional UTC start and exclusive end bounds."""
    source_path = Path(path)
    if not source_path.is_file():
        raise NOAADataError(f"NOAA file is unavailable: {source_path.name}.")
    if source_metadata is None:
        provenance_path = source_path.with_suffix(".provenance.json")
        if provenance_path.exists():
            source_metadata = json.loads(provenance_path.read_text(encoding="utf-8"))
        else:
            source_metadata = {"source": "NOAA NCEI Global Hourly (ISD)", "source_url": NCEI_URL_TEMPLATE}
    if source_path.resolve() == SAMPLE_PATH.resolve():
        records = []
        with source_path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                records.append({
                    "timestamp_utc": row["timestamp_utc"],
                    "interval_hours": 1,
                    "site_id": f"NOAA_ISD_{station_id}",
                    "air_temperature_c": _normalized_number(row.get("air_temperature_c")),
                    "dew_point_c": _normalized_number(row.get("dew_point_c")),
                    "wind_speed_m_s": _normalized_number(row.get("wind_speed_m_s")),
                    "sky_cover_code": row.get("sky_cover_code") or None,
                })
    else:
        records = _raw_rows(source_path.read_bytes(), station_id)
    begin = datetime.fromisoformat(start.replace("Z", "+00:00")) if start else None
    finish = datetime.fromisoformat(end.replace("Z", "+00:00")) if end else None
    if begin and begin.tzinfo is None:
        begin = begin.replace(tzinfo=timezone.utc)
    if finish and finish.tzinfo is None:
        finish = finish.replace(tzinfo=timezone.utc)
    selected = []
    for row in records:
        stamp = datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00"))
        if begin and stamp < begin:
            continue
        if finish and stamp >= finish:
            continue
        selected.append(row)
    if not selected:
        raise NOAADataError("No NOAA observations fall within the requested UTC period.")
    units = {"interval_hours": "h"}
    for field, unit in (("air_temperature_c", "degC"), ("dew_point_c", "degC"), ("wind_speed_m_s", "m/s")):
        if any(row.get(field) is not None for row in selected):
            units[field] = unit
    canonical = [
        {key: value for key, value in row.items() if key in {"timestamp_utc", "interval_hours", "site_id", "air_temperature_c", "dew_point_c", "wind_speed_m_s", "sky_cover_code"}}
        for row in selected
    ]
    validate_dataset(
        canonical,
        "weather",
        units=units,
        metadata={
            "source_id": "noaa_isd_dhaka",
            "origin": "measured",
            "source_metadata": {
                **source_metadata,
                "station_id": station_id,
                "timezone": "UTC",
                "period_start_utc": selected[0]["timestamp_utc"],
                "period_end_utc": selected[-1]["timestamp_utc"],
                "sky_cover_note": "GA1 source-native ISD code retained; not converted to a numeric fraction.",
            },
        },
    )
    return {"records": selected, "canonical_records": canonical, "provenance": source_metadata}


def write_sample(records: list[dict], provenance: dict, *, path: str | Path = SAMPLE_PATH, max_bytes: int = 500 * 1024) -> dict:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fields = ("timestamp_utc", "air_temperature_c", "dew_point_c", "wind_speed_m_s", "sky_cover_code")
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in records:
            writer.writerow({field: row.get(field) for field in fields})
    size = target.stat().st_size
    if size > max_bytes:
        target.unlink()
        raise NOAADataError("NOAA sample exceeds the 500 KB sample contract.")
    sample_provenance = {
        **provenance,
        "sample_path": str(target.relative_to(ROOT)).replace("\\", "/"),
        "sample_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "sample_bytes": size,
        "row_count": len(records),
        "license": "U.S. Government public data; no copyright asserted by NOAA for this dataset.",
    }
    target.with_suffix(".provenance.json").write_text(json.dumps(sample_provenance, indent=2) + "\n", encoding="utf-8")
    return sample_provenance
