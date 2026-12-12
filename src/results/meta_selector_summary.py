"""Validated reader for the committed meta-selector experiment summary."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SUMMARY_PATH = ROOT / "results" / "meta_selector" / "summary.json"


def load_meta_selector_summary(path: str | Path = SUMMARY_PATH) -> dict:
    """Load the committed, held-out experiment summary."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Meta-selector summary has an unsupported schema.")
    if not isinstance(payload.get("evaluation"), dict) or not isinstance(payload["evaluation"].get("strategies"), dict):
        raise ValueError("Meta-selector summary is missing its evaluation strategy metrics.")
    return payload
