from pathlib import Path
import yaml
import sys


def test_render_profile_excludes_optional_heavy_modules():
    requirements = Path("requirements-render.txt").read_text(encoding="utf-8").lower()

    forbidden = (
        "sentence-transformers",
        "torch",
        "prefect",
        "chromadb",
        "duckdb",
    )
    assert all(package not in requirements for package in forbidden)
    assert "mcp==2.3.0" in requirements
    assert "fastmcp-slim[client]==4.2.5" in requirements
    assert "google-genai==2.34.0" in requirements
    assert "pydantic-ai-slim[mcp,google]==2.80.0" in requirements
    assert "python-dotenv==1.2.4" in requirements
    assert "\nopenai" not in requirements


def test_render_service_uses_minimal_profile_and_new_name():
    render = yaml.safe_load(Path("render.yaml").read_text(encoding="utf-8"))
    service = render["services"][0]

    assert service["name"] == "adaptive-energy-brain-aeb"
    assert "requirements-render.txt" in service["buildCommand"]
    assert "requirements-assistant.txt" not in service["buildCommand"]
    environment = {entry["key"]: entry["value"] for entry in service["envVars"]}
    assert environment["AGENT_MCP_TRANSPORT"] == "memory"


def test_optional_modules_missing_still_allow_bm25_document_search(monkeypatch):
    monkeypatch.setitem(sys.modules, "chromadb", None)

    from src.assistant.mcp_server import execute_tool

    result = execute_tool(
        "search_project_docs",
        {"query": "battery limits", "top_k": 2},
    )

    assert result["status"] == "success"
    assert result["data"]["backend"] == "bm25_fallback"
