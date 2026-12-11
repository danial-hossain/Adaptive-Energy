import json
from pathlib import Path

from src.published_study import PUBLISHED_STUDY_PATH, load_published_study_summary


ROOT = Path(__file__).resolve().parents[1]


def _value_records(value):
    if isinstance(value, dict):
        if "value" in value:
            yield value
        else:
            for child in value.values():
                yield from _value_records(child)
    elif isinstance(value, list):
        for child in value:
            yield from _value_records(child)


def test_published_study_values_are_verbatim_in_cited_sections():
    summary = load_published_study_summary()
    records = list(_value_records(summary))
    assert records

    for record in records:
        assert record["synthetic"] is True
        source_path, heading = record["source"].split("#", 1)
        document = (ROOT / source_path).read_text(encoding="utf-8")
        assert f"# {heading}" in document or f"## {heading}" in document or f"### {heading}" in document
        if record["value"] is not None:
            assert record["verbatim"] in document


def test_published_study_summary_is_well_formed_json():
    assert json.loads(PUBLISHED_STUDY_PATH.read_text(encoding="utf-8")) == load_published_study_summary()
    assert load_published_study_summary()["controller_costs"]["oracle_adjusted_net_cost_usd"]["value"] is None


def test_fastapi_forecast_uses_published_metrics_when_artifacts_are_missing():
    from fastapi.testclient import TestClient

    from src.api_fastapi.app import app

    response = TestClient(app).get("/forecast")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["metrics"]["aggregate_metrics_kw"]["gnn_transformer"]["rmse"] == 17.2082
    assert data["metrics"]["source"] == "results/published/study_summary.json"


def test_offline_agent_uses_cited_controller_costs_without_inventing_an_oracle_cost():
    from src.assistant.mcp_server import get_controller_comparison
    from src.assistant.orchestrator import AssistantOrchestrator

    answer = AssistantOrchestrator()._generate_offline_fallback(
        "compare controllers",
        [],
        {"get_controller_comparison": get_controller_comparison()},
    )
    assert "$36,532.73" in answer
    assert "not reported in the cited sources" in answer
    assert "$39,267.88" not in answer
    assert "not one directly comparable ranking" in answer
