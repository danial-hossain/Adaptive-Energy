"""Loader for documented synthetic study values used when result artifacts are absent."""

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PUBLISHED_STUDY_PATH = ROOT / "results" / "published" / "study_summary.json"


def load_published_study_summary() -> dict[str, Any]:
    with PUBLISHED_STUDY_PATH.open("r", encoding="utf-8") as file:
        summary = json.load(file)
    if not isinstance(summary, dict):
        raise ValueError(f"Published study summary must be a JSON object: {PUBLISHED_STUDY_PATH}")
    return summary
