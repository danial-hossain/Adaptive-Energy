import asyncio
import builtins
from unittest.mock import patch

import pytest

pydantic_ai = pytest.importorskip("pydantic_ai")
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.test import TestModel

from src.assistant import agent


@pytest.fixture(autouse=True)
def clear_pending_actions():
    with agent._PENDING_ACTIONS_LOCK:
        agent._PENDING_ACTIONS.clear()
    yield
    with agent._PENDING_ACTIONS_LOCK:
        agent._PENDING_ACTIONS.clear()


def _function_model(tool_calls, output="The requested information is available."):
    called = False

    def respond(messages, info):
        nonlocal called
        if called:
            return ModelResponse(parts=[TextPart(output)])
        called = True
        available = {tool.name for tool in info.function_tools}
        assert all(name in available for name, _ in tool_calls)
        return ModelResponse(
            parts=[
                ToolCallPart(name, arguments, tool_call_id=f"test-call-{index}")
                for index, (name, arguments) in enumerate(tool_calls)
            ]
        )

    return FunctionModel(respond)


def _run(message, model):
    return asyncio.run(
        agent.run_agent_chat(
            message,
            provider="test",
            model_override=model,
            toolset_override=agent._create_mcp_toolset(),
        )
    )


def test_function_model_selects_mcp_forecast_tool():
    response = _run(
        "Show me the forecast for tomorrow.",
        _function_model([("get_forecast", {"horizon_hours": 24})]),
    )

    assert response["status"] == "success"
    assert response["tool_calls"][0]["name"] == "get_forecast"
    assert response["tool_calls"][0]["result"]["status"] == "partial"


def test_run_simulation_is_held_for_approval_and_rejection_does_not_execute():
    response = _run(
        "Run a 24 hour synthetic simulation with zero action.",
        _function_model([(
            "run_simulation",
            {"controller": "zero_action", "scenario": "synthetic", "hours": 24, "timeout_seconds": 30},
        )]),
    )

    assert response["status"] == "approval_required"
    assert "No simulation has run" in response["answer"]
    assert "within 15 minutes" in response["answer"]
    action_id = response["action_id"]
    assert agent.get_pending_action(action_id).arguments["hours"] == 24
    with patch.object(agent, "execute_tool") as execute:
        rejected = asyncio.run(agent.approve_action(action_id, "reject"))
    assert rejected["status"] == "rejected"
    execute.assert_not_called()


def test_approval_runs_simulation_once_and_returns_agent_explanation():
    response = _run(
        "Run a 3 hour synthetic simulation.",
        _function_model([(
            "run_simulation",
            {"controller": "zero_action", "scenario": "synthetic", "hours": 3, "timeout_seconds": 30},
        )]),
    )
    result = {
        "status": "success",
        "data": {"run_id": "a" * 32, "hours_completed": 3},
        "source": "synthetic simulation",
        "synthetic": True,
    }
    with patch.object(agent, "execute_tool", return_value=result) as execute:
        approved = asyncio.run(agent.approve_action(response["action_id"], "approve"))
        repeated = asyncio.run(agent.approve_action(response["action_id"], "approve"))

    assert approved["status"] == "success"
    assert "zero_action simulation completed successfully for 3 hour(s)" in approved["answer"]
    assert "a" * 32 in approved["answer"]
    assert repeated["status"] == "not_found"
    execute.assert_called_once_with("run_simulation", {
        "controller": "zero_action",
        "scenario": "synthetic",
        "hours": 3,
        "timeout_seconds": 30.0,
    })


def test_expired_approval_cannot_run_simulation():
    response = _run(
        "Run a 2 hour simulation.",
        _function_model([(
            "run_simulation",
            {"controller": "zero_action", "scenario": "synthetic", "hours": 2, "timeout_seconds": 30},
        )]),
    )
    with patch.object(agent.time, "time", return_value=10**12), patch.object(agent, "execute_tool") as execute:
        expired = asyncio.run(agent.approve_action(response["action_id"], "approve"))

    assert expired["status"] == "expired"
    execute.assert_not_called()


def test_invalid_simulation_controller_uses_published_comparison_tool():
    responses = [
        ("run_simulation", {
            "controller": "dro_mpc",
            "scenario": "synthetic",
            "hours": 24,
            "timeout_seconds": 30,
        }),
        ("get_controller_comparison", {"partition": "test"}),
    ]
    response_index = 0

    def respond(messages, info):
        nonlocal response_index
        if response_index < len(responses):
            name, arguments = responses[response_index]
            response_index += 1
            assert name in {tool.name for tool in info.function_tools}
            return ModelResponse(parts=[ToolCallPart(name, arguments, tool_call_id=f"step-{response_index}")])
        return ModelResponse(parts=[TextPart("I used the published controller comparison for this request.")])

    response = _run(
        "Compare GNN-MPC, CVaR-MPC, and DRO-MPC.",
        FunctionModel(respond),
    )

    assert response["status"] == "success"
    assert [call["name"] for call in response["tool_calls"]] == [
        "run_simulation",
        "get_controller_comparison",
    ]
    rejection = response["tool_calls"][0]["result"]["error"]
    assert "dro_mpc" in rejection
    assert "Do not retry with other controller names" in rejection
    assert "published controller comparison" in response["answer"]


def test_agent_returns_partial_results_when_tool_call_limit_is_exceeded():
    selected_tools = [
        ("get_system_overview", {}),
        ("get_energy_summary", {"hours": 1}),
        ("get_forecast_metrics", {}),
        ("get_controller_comparison", {"partition": "test"}),
        ("get_risk_results", {"condition": "all"}),
        ("get_dro_results", {"condition": "all"}),
        ("get_adaptive_policy_results", {}),
        ("get_simulation_metadata", {}),
        ("get_research_limitations", {}),
    ]
    response_index = 0

    def keep_calling_tools(messages, info):
        nonlocal response_index
        batch = selected_tools[:7] if response_index == 0 else selected_tools[7:]
        response_index += 1
        if not batch:
            return ModelResponse(parts=[TextPart("The results are ready.")])
        available = {tool.name for tool in info.function_tools}
        assert all(name in available for name, _ in batch)
        return ModelResponse(
            parts=[
                ToolCallPart(name, arguments, tool_call_id=f"limit-call-{response_index}-{index}")
                for index, (name, arguments) in enumerate(batch)
            ]
        )

    response = _run("Summarize the system and research.", FunctionModel(keep_calling_tools))

    assert response["status"] == "partial"
    assert response["debug"] == UsageLimitExceeded.__name__
    assert len(response["tool_calls"]) == 7
    assert "get_system_overview" in response["answer"]
    assert "partial tool results are included below" in response["answer"]


def test_test_model_can_select_a_configured_mcp_tool():
    response = _run(
        "Forecast the next day.",
        TestModel(call_tools=["get_forecast"], custom_output_text="The forecast tool was called."),
    )

    assert response["answer"] == "The forecast tool was called."
    assert [call["name"] for call in response["tool_calls"]] == ["get_forecast"]


def test_gemini_model_does_not_import_openai(monkeypatch):
    original_import = builtins.__import__

    def reject_openai(name, *args, **kwargs):
        if name.startswith(("openai", "pydantic_ai.models.openai", "pydantic_ai.providers.openai")):
            raise ImportError("OpenAI provider is not installed")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_openai)
    monkeypatch.setattr(agent.GEMINI_SERVICE, "get_api_key", lambda: "test-key")

    model = agent._create_model("gemini", "gemini-2.5-flash")

    assert model.__class__.__name__ == "GoogleModel"


def test_memory_transport_runs_agent_without_spawning_subprocess(monkeypatch):
    import subprocess

    original_import = builtins.__import__

    def reject_openai(name, *args, **kwargs):
        if name.startswith(("openai", "pydantic_ai.models.openai", "pydantic_ai.providers.openai")):
            raise ImportError("OpenAI provider is not installed")
        return original_import(name, *args, **kwargs)

    monkeypatch.setenv("AGENT_MCP_TRANSPORT", "memory")
    monkeypatch.setattr(builtins, "__import__", reject_openai)
    monkeypatch.setattr(
        subprocess,
        "Popen",
        lambda *args, **kwargs: pytest.fail("memory transport must not spawn a subprocess"),
    )

    async def run_with_cached_toolset():
        toolset = agent._create_mcp_toolset()
        assert toolset is agent._create_mcp_toolset()
        return await agent.run_agent_chat(
            "Summarize the system.",
            provider="test",
            model_override=_function_model([("get_system_overview", {})]),
            toolset_override=toolset,
        )

    response = asyncio.run(run_with_cached_toolset())

    assert response["status"] == "success"
    assert response["tool_calls"][0]["name"] == "get_system_overview"
