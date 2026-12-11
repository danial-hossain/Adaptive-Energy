"""Bangladesh electricity carbon intensity and generation mix from OWID."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = "https://catalog.ourworldindata.org/energy/owid_energy/owid_energy.csv"
SOURCE_PAGE = "https://ourworldindata.org/grapher/electricity-mix?frequency=annual&metric=carbon_intensity&source=total"
LICENSE_URL = "https://ourworldindata.org/how-to-use-our-world-in-data"
RAW_PATH = ROOT / "data" / "raw" / "owid" / "owid_energy.csv"
SAMPLE_PATH = ROOT / "data" / "samples" / "owid" / "bangladesh_electricity.csv"
MAX_BYTES = 200 * 1024 * 1024
DIRECT_INTENSITY_COLUMNS = (
    "carbon_intensity_elec",
    "electricity_carbon_intensity_gco2eq_per_kwh",
    "electricity_carbon_intensity_gco2e_per_kwh",
    "carbon_intensity_electricity_gco2e_per_kwh",
)
MIX_SUFFIX = "_electricity_share_pct"


class OWIDEnergyError(ValueError):
    """OWID file, Bangladesh selection, or emission-factor error."""


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download_owid_if_missing(path: str | Path = RAW_PATH, *, timeout: int = 120) -> dict:
    """Download the CSV only when the requested cache path is absent; never replace it."""
    target = Path(path)
    if target.is_file():
        size = target.stat().st_size
        if not size or size > MAX_BYTES:
            raise OWIDEnergyError("Cached OWID file is empty or exceeds the supported size.")
        return {"path": str(target), "sha256": sha256_file(target), "cached": True}
    request = Request(SOURCE_URL, headers={"User-Agent": "AdaptiveEnergyBrain/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        raise OWIDEnergyError(f"OWID download failed with HTTP {exc.code}.") from None
    except (URLError, TimeoutError, OSError):
        raise OWIDEnergyError("OWID download could not reach the public catalog.") from None
    if not payload or len(payload) > MAX_BYTES or not payload.lstrip(b"\xef\xbb\xbf").startswith(b"country,"):
        raise OWIDEnergyError("OWID catalog response was not the expected CSV.")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, prefix=".owid-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
        temporary.replace(target)
    except OSError as exc:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise OWIDEnergyError("Could not save OWID data to the raw cache.") from exc
    return {"path": str(target), "sha256": sha256_file(target), "cached": False}


def _intensity_column(fieldnames: list[str]) -> str | None:
    return next((name for name in DIRECT_INTENSITY_COLUMNS if name in fieldnames), None)


def _number(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        result = float(value)
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def read_bangladesh(path: str | Path = SAMPLE_PATH) -> dict:
    """Read Bangladesh annual rows, preserving all available electricity mix-share columns."""
    source = Path(path)
    if not source.is_file():
        raise OWIDEnergyError(f"OWID CSV is unavailable: {source.name}.")
    try:
        with source.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames or not {"country", "year"} <= set(reader.fieldnames):
                raise OWIDEnergyError("OWID CSV requires country and year columns.")
            intensity_field = _intensity_column(reader.fieldnames)
            emissions_field = "electricity_emissions_mtco2eq" if "electricity_emissions_mtco2eq" in reader.fieldnames else None
            generation_field = "electricity_generation_twh" if "electricity_generation_twh" in reader.fieldnames else None
            if intensity_field is None and not (emissions_field and generation_field):
                raise OWIDEnergyError("OWID CSV has no supported electricity carbon-intensity field or emissions/generation pair.")
            mix_fields = [name for name in reader.fieldnames if name.endswith(MIX_SUFFIX)]
            rows = []
            for row in reader:
                if row.get("country", "").strip().casefold() != "bangladesh" and row.get("iso_code", "").strip() != "BGD":
                    continue
                intensity = _number(row.get(intensity_field)) if intensity_field else None
                calculation = None
                if intensity is None and emissions_field and generation_field:
                    emissions_mt = _number(row.get(emissions_field))
                    generation_twh = _number(row.get(generation_field))
                    if emissions_mt is not None and generation_twh and generation_twh > 0:
                        intensity = emissions_mt / generation_twh * 1000
                        calculation = f"{emissions_field} / {generation_field} * 1000 gCO2e/kWh"
                item = {
                    "country": row["country"],
                    "year": int(row["year"]),
                    "iso_code": row.get("iso_code") or "BGD",
                    "electricity_carbon_intensity_gco2e_per_kwh": intensity,
                    "carbon_intensity_source_column": row.get("carbon_intensity_source_column") or intensity_field or calculation,
                }
                for field in mix_fields:
                    item[field] = _number(row.get(field))
                rows.append(item)
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        if isinstance(exc, OWIDEnergyError):
            raise
        raise OWIDEnergyError("Cannot parse the OWID electricity CSV.") from exc
    if not rows:
        raise OWIDEnergyError("The OWID dataset contains no Bangladesh records.")
    rows.sort(key=lambda item: item["year"])
    sample_provenance_path = source.with_suffix(".provenance.json")
    sample_provenance = {}
    if sample_provenance_path.is_file():
        try:
            sample_provenance = json.loads(sample_provenance_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise OWIDEnergyError("OWID sample provenance sidecar is invalid.")
    return {
        "rows": rows,
        "columns": {
            "intensity": intensity_field or "computed from electricity emissions and generation",
            "mix_shares": mix_fields,
        },
        "provenance": {
            "source_url": SOURCE_URL,
            "source_page": SOURCE_PAGE,
            "license_url": LICENSE_URL,
            "license": "CC BY 4.0 for OWID's work; underlying electricity data includes Ember, which must be attributed.",
            "underlying_source": "Ember – Yearly Electricity Data (as cited by OWID)",
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "raw_sha256": sample_provenance.get("raw_sha256", sha256_file(source)),
            "sample_sha256": sha256_file(source),
            "raw_path": sample_provenance.get(
                "raw_path",
                str(source.relative_to(ROOT)).replace("\\", "/") if source.is_relative_to(ROOT) else source.name,
            ),
            "row_count": len(rows),
            "country_scope": "Bangladesh (BGD)",
            "carbon_intensity_column": sample_provenance.get("carbon_intensity_column") or intensity_field,
            "carbon_intensity_formula": sample_provenance.get(
                "carbon_intensity_formula",
                None if intensity_field else "electricity_emissions_mtco2eq / electricity_generation_twh * 1000",
            ),
            "mix_share_columns": mix_fields,
            "synthetic": False,
            "download_method": sample_provenance.get("download_method"),
        },
    }


def latest_bangladesh_intensity(path: str | Path = SAMPLE_PATH) -> dict:
    dataset = read_bangladesh(path)
    eligible = [
        row for row in dataset["rows"]
        if row["electricity_carbon_intensity_gco2e_per_kwh"] is not None
        and row["electricity_carbon_intensity_gco2e_per_kwh"] >= 0
    ]
    if not eligible:
        raise OWIDEnergyError("No Bangladesh year has a usable electricity carbon-intensity value.")
    row = max(eligible, key=lambda item: item["year"])
    return {
        "country": "Bangladesh",
        "year": row["year"],
        "factor_gco2e_per_kwh": row["electricity_carbon_intensity_gco2e_per_kwh"],
        "source_column": row["carbon_intensity_source_column"],
        "generation_mix_shares": {key: row.get(key) for key in dataset["columns"]["mix_shares"]},
        "label": "yearly national average; not real-time or site-specific",
        "provenance": dataset["provenance"],
    }


def estimate_grid_import_emissions(import_kwh: float, *, factor: dict | None = None) -> dict:
    if isinstance(import_kwh, bool) or not isinstance(import_kwh, (int, float)) or not math.isfinite(import_kwh) or import_kwh < 0:
        raise OWIDEnergyError("import_kwh must be a finite nonnegative number.")
    factor = factor or latest_bangladesh_intensity()
    grams = import_kwh * factor["factor_gco2e_per_kwh"]
    return {
        "grid_import_kwh": import_kwh,
        "estimated_emissions_kg_co2e": grams / 1000,
        "factor_gco2e_per_kwh": factor["factor_gco2e_per_kwh"],
        "year": factor["year"],
        "country": factor["country"],
        "label": factor["label"],
        "source_column": factor["source_column"],
    }


def write_bangladesh_sample(
    dataset: dict,
    *,
    path: str | Path = SAMPLE_PATH,
    max_bytes: int = 500 * 1024,
    download_method: str | None = None,
) -> dict:
    rows = dataset.get("rows")
    if not isinstance(rows, list) or not rows:
        raise OWIDEnergyError("Cannot write an empty Bangladesh sample.")
    mix_fields = dataset["columns"]["mix_shares"]
    fields = [
        "country",
        "year",
        "iso_code",
        "electricity_carbon_intensity_gco2e_per_kwh",
        "carbon_intensity_source_column",
        *mix_fields,
    ]
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fields})
    size = target.stat().st_size
    if size > max_bytes:
        target.unlink()
        raise OWIDEnergyError("Bangladesh OWID sample exceeds the 500 KB contract.")
    provenance = {
        **dataset["provenance"],
        "sample_path": str(target.relative_to(ROOT)).replace("\\", "/"),
        "sample_sha256": sha256_file(target),
        "sample_bytes": size,
        "sample_rows": len(rows),
        "download_method": (
            download_method
            or dataset["provenance"].get("download_method")
            or "not recorded"
        ),
    }
    target.with_suffix(".provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    return provenance
