import pytest

from src.assistant.memory import rolling_summary
from src.assistant.mcp_server import execute_tool


def test_document_search_uses_registered_mcp_tool_fallback():
    result = execute_tool(
        "search_project_docs",
        {"query": "forecast GNN Transformer", "top_k": 3},
    )

    assert result["status"] == "success"
    assert result["data"]["backend"] in {"chroma_hybrid", "bm25_fallback"}
    assert result["data"]["matches"]
    assert all("source_file" in match for match in result["data"]["matches"])


@pytest.mark.parametrize(
    ("arguments", "match"),
    [
        ({"query": "", "top_k": 3}, "query"),
        ({"query": "OPSD", "top_k": 0}, "top_k"),
        ({"query": "OPSD", "top_k": True}, "top_k"),
    ],
)
def test_document_search_rejects_invalid_arguments(arguments, match):
    result = execute_tool("search_project_docs", arguments)

    assert result["status"] == "invalid_argument"
    assert match in result["error"]


def test_rolling_summary_retains_last_turns_verbatim_and_reduces_size():
    history = [
        {"role": "user", "content": f"Question {index} " + "battery " * 60}
        for index in range(20)
    ] + [
        {"role": "assistant", "content": "Final answer with one concise result."}
    ]

    result = rolling_summary(history, keep_last=4, trigger_chars=500)

    assert result["summarized_turn_count"] == 17
    assert len(result["verbatim_turns"]) == 4
    assert result["after_chars"] < result["before_chars"]
    assert result["summary"].startswith("Earlier conversation:")
    assert result["verbatim_turns"] == history[-4:]


def test_rolling_summary_below_threshold_keeps_every_turn():
    history = [{"role": "user", "content": "short"}]

    result = rolling_summary(history, keep_last=6, trigger_chars=4000)

    assert result["summary"] == ""
    assert result["verbatim_turns"] == history
    assert result["summarized_turn_count"] == 0
