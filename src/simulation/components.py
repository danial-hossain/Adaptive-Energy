"""Build renewable generation and campus-demand components from validated data."""

from pathlib import Path

import yaml

from src.simulation.config import _UniqueKeyLoader
from src.simulation.demand import CampusDemand
from src.simulation.renewables import SolarPV, WindGeneration


def build_components(data, asset_path, rating_origin):
    assets = yaml.load(Path(asset_path).read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    if not isinstance(assets, dict):
        raise ValueError("Asset configuration must be a YAML mapping.")
    metadata = data.metadata

    def provenance(kind, entity):
        candidates = [
            source["metadata"]
            for source in metadata["sources"].values()
            if source["record_type"] == kind and entity in source["entity_ids"]
        ]
        if len(candidates) != 1:
            raise ValueError(f"Expected one unambiguous {kind} provenance for {entity}.")
        return candidates[0]

    components = []
    for kind, component in (("solar", SolarPV), ("wind", WindGeneration)):
        entries = assets.get(kind)
        entries = [entries] if isinstance(entries, dict) else entries
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"Asset configuration requires explicit {kind} ratings.")
        if any(not isinstance(entry, dict) or not {"asset_id", "capacity_kw"} <= entry.keys() for entry in entries):
            raise ValueError(f"Each {kind} asset requires asset_id and capacity_kw.")
        if len({entry["asset_id"] for entry in entries}) != len(entries):
            raise ValueError(f"Duplicate {kind} asset IDs.")
        if {entry["asset_id"] for entry in entries} != set(metadata["entities"][kind]):
            raise ValueError(f"{kind} ratings must match processed dataset entity IDs.")
        for entry in entries:
            components.append(
                component(
                    entry["asset_id"],
                    entry["capacity_kw"],
                    provenance("generation", entry["asset_id"]),
                    capacity_origin=rating_origin,
                )
            )
    buildings = metadata["entities"]["buildings"]
    demand = CampusDemand(
        {building: provenance("demand", building) for building in buildings},
        building_ids=list(buildings),
    )
    return components, demand
