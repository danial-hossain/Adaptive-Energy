"""PydanticAI agent backed by the local MCP server and approval-gated actions."""

from dataclasses import dataclass, field
import asyncio
import json
import logging
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any, Literal
import uuid
import weakref

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from src.assistant.energy_assistant import assistant_status
from src.assistant.gemini_service import GEMINI_SERVICE
from src.assistant.mcp_server import ALLOWED_SIMULATION_CONTROLLERS, execute_tool
from src.assistant.ollama_service import OLLAMA_SERVICE

ROOT = Path(__file__).resolve().parents[2]
LOGGER = logging.getLogger(__name__)
AGENT_TIMEOUT_SECONDS = 90
AGENT_TOOL_CALL_LIMIT = 8
PENDING_ACTION_TTL_SECONDS = 15 * 60
_MCP_TOOLSETS_BY_LOOP = weakref.WeakKeyDictionary()
_MCP_TOOLSETS_LOCK = threading.Lock()
_AGENT_RUNTIME_LOCK = threading.Lock()
_AGENT_RUNTIME_READY = threading.Event()
_AGENT_RUNTIME_LOOP = None
_AGENT_RUNTIME_THREAD = None
_AGENT_RUNTIME_ERROR = None

AGENT_INSTRUCTIONS = """You are Adaptive Energy Brain's research assistant. Answer clearly and distinguish documented research artifacts from user-provided data. Do not invent measurements, controller performance, or physical capabilities. All research results are synthetic case-study references, not live utility telemetry. Use MCP tools for factual project information.

For planning questions, use published benchmark tools as appropriate: get_controller_comparison for GNN-MPC and CVaR-MPC, get_risk_results for CVaR metrics, get_dro_results for DRO results, get_adaptive_policy_results for rule-based routing, and get_meta_selector_results for held-out synthetic k-NN meta-policy comparisons. You may also use get_forecast, get_risk_metrics, get_battery_status, and search_project_docs as needed. Never pass GNN-MPC, CVaR-MPC, DRO-MPC, or their identifiers to run_simulation; those comparisons come from the published/benchmark tools, not a live simulation.

run_simulation is only for approval-gated simulations using one of these exact checkpoint-free controllers: zero_action, price_aware_continuous, price_aware_discrete, self_consumption, battery_preserving. If a controller is rejected, do not retry with another controller name; use the relevant published benchmark tools instead.

The run_simulation tool is approval-gated: if it returns approval_required, do not claim that a simulation ran; tell the user that approval is needed and include the supplied action id."""


class SimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    controller: str = "zero_action"
    scenario: Literal["synthetic", "test"] = "synthetic"
    hours: int = Field(default=24, ge=1, le=168)
    timeout_seconds: float = Field(default=30, gt=0, le=60)

    @field_validator("controller")
    @classmethod
    def controller_must_be_allowlisted(cls, value: str) -> str:
        if value not in ALLOWED_SIMULATION_CONTROLLERS:
            allowed = ", ".join(sorted(ALLOWED_SIMULATION_CONTROLLERS))
            raise ValueError(
                "controller must be an allow-listed, checkpoint-free controller. "
                f"Allowed controllers: {allowed}. Do not retry with other controller names; "
                "use the published benchmark tools for GNN-MPC, CVaR-MPC, and DRO-MPC."
            )
        return value


@dataclass
class PendingAction:
    action_id: str
    question: str
    provider: str
    model: str
    arguments: dict[str, Any]
    expires_at: float


@dataclass
class AgentRunContext:
    question: str
    provider: str
    model: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    pending_action_id: str | None = None
    trace: Any | None = None


_PENDING_ACTIONS: dict[str, PendingAction] = {}
_PENDING_ACTIONS_LOCK = threading.Lock()


def _available_provider_model(provider: str | None, model: str | None) -> tuple[str, str] | dict[str, str]:
    status = assistant_status()
    selected_provider = provider or status["default_provider"]
    if selected_provider not in ("ollama", "gemini"):
        return {"error": "Choose ollama or gemini as the provider."}

    config = status["providers"][selected_provider]
    if not config["available"]:
        return {"error": f"The {selected_provider} provider is unavailable."}

    selected_model = model or config["model"]
    if selected_provider == "ollama":
        if selected_model not in config.get("models", []):
            return {"error": "Choose a model installed in Ollama."}
    elif selected_model != config["model"]:
        return {"error": "Choose the configured Gemini model."}
    return selected_provider, selected_model


def _create_model(provider: str, model_name: str):
    if provider == "ollama":
        from pydantic_ai.models.openai import OpenAIChatModel
        from pydantic_ai.providers.openai import OpenAIProvider

        return OpenAIChatModel(
            model_name,
            provider=OpenAIProvider(
                base_url=f"{OLLAMA_SERVICE.base_url}/v1",
                api_key="ollama",
            ),
        )
    if provider == "gemini":
        from pydantic_ai.models.google import GoogleModel
        from pydantic_ai.providers.google import GoogleProvider

        key = GEMINI_SERVICE.get_api_key()
        if not key:
            raise ValueError("Gemini is not configured. Set GEMINI_API_KEY on the backend.")
        return GoogleModel(model_name, provider=GoogleProvider(api_key=key))
    raise ValueError("Unsupported agent provider.")


def _create_mcp_toolset():
    transport_mode = os.environ.get("AGENT_MCP_TRANSPORT", "stdio").strip().lower()
    if transport_mode not in {"stdio", "memory"}:
        raise ValueError("AGENT_MCP_TRANSPORT must be 'stdio' or 'memory'.")

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is not None:
        with _MCP_TOOLSETS_LOCK:
            loop_toolsets = _MCP_TOOLSETS_BY_LOOP.setdefault(loop, {})
            if transport_mode in loop_toolsets:
                return loop_toolsets[transport_mode]

    from pydantic_ai.mcp import MCPToolset

    if transport_mode == "memory":
        from fastmcp.client.transports import FastMCPTransport
        from src.assistant.mcp_server import mcp_server

        transport = FastMCPTransport(mcp_server)
    else:
        from fastmcp.client.transports import StdioTransport

        environment = os.environ.copy()
        existing_pythonpath = environment.get("PYTHONPATH")
        environment["PYTHONPATH"] = (
            str(ROOT) if not existing_pythonpath else str(ROOT) + os.pathsep + existing_pythonpath
        )
        transport = StdioTransport(
            command=sys.executable,
            args=[str(ROOT / "src" / "assistant" / "mcp_server.py"), "--transport", "stdio"],
            env=environment,
            cwd=str(ROOT),
        )

    toolset = MCPToolset(
        transport,
        process_tool_call=_process_mcp_tool_call,
        tool_error_behavior="failed",
        init_timeout=AGENT_TIMEOUT_SECONDS,
        read_timeout=AGENT_TIMEOUT_SECONDS,
    )
    if loop is not None:
        with _MCP_TOOLSETS_LOCK:
            loop_toolsets = _MCP_TOOLSETS_BY_LOOP.setdefault(loop, {})
            return loop_toolsets.setdefault(transport_mode, toolset)
    return toolset


def _short_result(result: Any) -> Any:
    if isinstance(result, dict):
        summary = {key: result[key] for key in ("status", "source", "synthetic", "error") if key in result}
        data = result.get("data")
        if isinstance(data, dict):
            summary["data"] = {key: data[key] for key in list(data)[:5]}
        elif data is not None:
            summary["data"] = data
        if summary:
            return summary
    try:
        serialized = json.dumps(result, default=str)
    except (TypeError, ValueError):
        serialized = str(result)
    return serialized[:1000]


def _create_pending_action(
    context: AgentRunContext,
    arguments: dict[str, Any],
) -> PendingAction:
    action = PendingAction(
        action_id=uuid.uuid4().hex,
        question=context.question,
        provider=context.provider,
        model=context.model,
        arguments=arguments,
        expires_at=time.time() + PENDING_ACTION_TTL_SECONDS,
    )
    with _PENDING_ACTIONS_LOCK:
        _PENDING_ACTIONS[action.action_id] = action
    return action


async def _process_mcp_tool_call(ctx, call_tool, name: str, tool_args: dict[str, Any]):
    context: AgentRunContext = ctx.deps
    if name == "run_simulation":
        try:
            arguments = SimulationRequest.model_validate(tool_args).model_dump()
        except ValidationError as exc:
            result = {"status": "invalid_argument", "error": str(exc)}
        else:
            action = _create_pending_action(context, arguments)
            context.pending_action_id = action.action_id
            result = {
                "status": "approval_required",
                "action_id": action.action_id,
                "expires_in_seconds": PENDING_ACTION_TTL_SECONDS,
                "arguments": arguments,
                "message": "Simulation has not run. Human approval is required.",
            }
        context.tool_calls.append({"name": name, "args": tool_args, "result": _short_result(result)})
        if context.trace:
            context.trace.tool(name, len(json.dumps(result, default=str)))
        return result

    result = await call_tool(name, tool_args)
    context.tool_calls.append({"name": name, "args": tool_args, "result": _short_result(result)})
    if context.trace:
        context.trace.tool(name, len(json.dumps(result, default=str)))
    return result


def _tool_call_sources(tool_calls: list[dict[str, Any]]) -> list[dict[str, str]]:
    sources = []
    for call in tool_calls:
        tool_result = call["result"]
        if isinstance(tool_result, dict) and tool_result.get("source"):
            sources.append({"tool": call["name"], "source": tool_result["source"]})
    return sources


def _partial_answer(tool_calls: list[dict[str, Any]]) -> str:
    if not tool_calls:
        return "The agent run stopped before collecting any tool results, so no answer or recommendation is available."

    collected = []
    for call in tool_calls:
        result = call["result"]
        status = result.get("status", "collected") if isinstance(result, dict) else "collected"
        collected.append(f"{call['name']} ({status})")
    return (
        "The agent run stopped before it could complete its response. "
        f"It collected results from: {', '.join(collected)}. "
        "The partial tool results are included below; no complete recommendation or comparison was generated."
    )


async def run_agent_chat(
    message: str,
    provider: str | None = None,
    model: str | None = None,
    *,
    model_override=None,
    toolset_override=None,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    from src.assistant.rails import contains_prompt_injection, mask_pii
    from src.assistant.tracing import AgentTrace

    if not isinstance(message, str) or not message.strip() or len(message) > 4000:
        return {"status": "invalid_input", "answer": "Enter a question of up to 4,000 characters.", "tool_calls": [], "sources": []}
    if contains_prompt_injection(message):
        return {
            "status": "blocked",
            "answer": "This request appears to contain a prompt-injection instruction. It was not sent to the model.",
            "tool_calls": [],
            "sources": [],
        }
    message = mask_pii(message)
    trace = AgentTrace()
    trace.chat(len(message))

    if model_override is None:
        selected = _available_provider_model(provider, model)
        if isinstance(selected, dict):
            return {"status": "unavailable", "answer": selected["error"], "tool_calls": [], "sources": []}
        selected_provider, selected_model = selected
        selected_model_instance = _create_model(selected_provider, selected_model)
    else:
        selected_provider = provider or "test"
        selected_model = model or getattr(model_override, "model_name", "test")
        selected_model_instance = model_override

    from src.assistant.memory import rolling_summary

    memory = rolling_summary(history)
    prompt = message.strip()
    if memory["summary"]:
        prompt = (
            "Rolling conversation summary:\n"
            f"{memory['summary']}\n\n"
            "Recent conversation verbatim:\n"
            + "\n".join(
                f"{turn.get('role', 'unknown')}: {turn.get('content', turn.get('text', ''))}"
                for turn in memory["verbatim_turns"]
            )
            + "\n\nCurrent question:\n"
            + prompt
        )
    context = AgentRunContext(message.strip(), selected_provider, selected_model, trace=trace)
    from pydantic_ai import Agent, UsageLimits

    agent = Agent(
        selected_model_instance,
        instructions=AGENT_INSTRUCTIONS,
        deps_type=AgentRunContext,
        toolsets=[toolset_override or _create_mcp_toolset()],
        tool_timeout=30,
    )
    try:
        result = await agent.run(
            prompt,
            deps=context,
            usage_limits=UsageLimits(tool_calls_limit=AGENT_TOOL_CALL_LIMIT, request_limit=12),
            timeout=AGENT_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        LOGGER.exception("Agent run failed (type=%s)", type(exc).__name__)
        trace.finish("partial")
        response = {
            "status": "partial",
            "answer": _partial_answer(context.tool_calls),
            "tool_calls": context.tool_calls,
            "sources": _tool_call_sources(context.tool_calls),
            "provider": selected_provider,
            "model": selected_model,
            "memory": {
                "before_chars": memory["before_chars"],
                "after_chars": memory["after_chars"],
                "summarized_turn_count": memory["summarized_turn_count"],
                "verbatim_turn_count": len(memory["verbatim_turns"]),
            },
            "debug": type(exc).__name__,
            "trace_id": trace.trace_id,
        }
        if context.pending_action_id:
            response["action_id"] = context.pending_action_id
            response["answer"] = (
                "The agent run stopped after requesting approval for a simulation. "
                "No simulation has run. The pending action is "
                f"`{context.pending_action_id}`; approve or reject it within 15 minutes. "
                + response["answer"]
            )
        return response

    sources = _tool_call_sources(context.tool_calls)
    trace.finish("approval_required" if context.pending_action_id else "success")
    response = {
        "status": "approval_required" if context.pending_action_id else "success",
        "answer": str(result.output),
        "tool_calls": context.tool_calls,
        "sources": sources,
        "provider": selected_provider,
        "model": selected_model,
        "memory": {
            "before_chars": memory["before_chars"],
            "after_chars": memory["after_chars"],
            "summarized_turn_count": memory["summarized_turn_count"],
            "verbatim_turn_count": len(memory["verbatim_turns"]),
        },
        "trace_id": trace.trace_id,
    }
    if context.pending_action_id:
        response["action_id"] = context.pending_action_id
        response["answer"] = (
            "Simulation approval is required before anything runs. "
            f"No simulation has run. Approve or reject action `{context.pending_action_id}` "
            "within 15 minutes."
        )
    return response


def _hold_memory_mcp_connection(loop):
    async def hold():
        global _AGENT_RUNTIME_ERROR
        try:
            toolset = _create_mcp_toolset()
            async with toolset:
                _AGENT_RUNTIME_READY.set()
                await asyncio.Event().wait()
        except BaseException as exc:
            _AGENT_RUNTIME_ERROR = exc
            _AGENT_RUNTIME_READY.set()
            raise

    asyncio.set_event_loop(loop)
    loop.create_task(hold())
    loop.run_forever()


def run_agent_chat_sync(**kwargs) -> dict[str, Any]:
    """Run hosted agent requests on one loop with a reused in-memory MCP session."""
    global _AGENT_RUNTIME_LOOP, _AGENT_RUNTIME_THREAD
    if os.environ.get("AGENT_MCP_TRANSPORT", "stdio").strip().lower() != "memory":
        return asyncio.run(run_agent_chat(**kwargs))

    with _AGENT_RUNTIME_LOCK:
        if _AGENT_RUNTIME_THREAD is None:
            _AGENT_RUNTIME_LOOP = asyncio.new_event_loop()
            _AGENT_RUNTIME_THREAD = threading.Thread(
                target=_hold_memory_mcp_connection,
                args=(_AGENT_RUNTIME_LOOP,),
                name="agent-mcp-memory",
                daemon=True,
            )
            _AGENT_RUNTIME_THREAD.start()
    if not _AGENT_RUNTIME_READY.wait(timeout=AGENT_TIMEOUT_SECONDS):
        raise RuntimeError("The in-memory MCP connection did not become ready.")
    if _AGENT_RUNTIME_ERROR is not None:
        raise RuntimeError("The in-memory MCP connection could not be established.") from _AGENT_RUNTIME_ERROR

    future = asyncio.run_coroutine_threadsafe(run_agent_chat(**kwargs), _AGENT_RUNTIME_LOOP)
    try:
        return future.result(timeout=AGENT_TIMEOUT_SECONDS + 5)
    except TimeoutError:
        future.cancel()
        raise


def get_pending_action(action_id: str) -> PendingAction | None:
    with _PENDING_ACTIONS_LOCK:
        action = _PENDING_ACTIONS.get(action_id)
        if action and action.expires_at <= time.time():
            del _PENDING_ACTIONS[action_id]
            return None
        return action


async def _explain_simulation_result(action: PendingAction, result: dict[str, Any]) -> str:
    if result.get("status") != "success":
        return "The approved simulation did not complete successfully. See the tool result for details."
    data = result.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("run_id"), str):
        return "The simulator reported success but returned no run ID. Inspect the tool result for details."
    hours = action.arguments["hours"]
    controller = action.arguments["controller"]
    return (
        f"The approved {controller} simulation completed successfully for {hours} "
        f"hour(s). Results are saved under run ID `{data['run_id']}`."
    )


async def approve_action(action_id: str, decision: str) -> dict[str, Any]:
    if decision not in ("approve", "reject"):
        return {"status": "invalid_input", "error": "decision must be approve or reject."}
    if not isinstance(action_id, str) or not action_id:
        return {"status": "invalid_input", "error": "action_id is required."}

    with _PENDING_ACTIONS_LOCK:
        action = _PENDING_ACTIONS.pop(action_id, None)
    if action is None:
        return {"status": "not_found", "error": "Pending action was not found or was already decided."}
    if action.expires_at <= time.time():
        return {"status": "expired", "error": "The approval request expired after 15 minutes."}
    if decision == "reject":
        return {"status": "rejected", "action_id": action_id, "answer": "The simulation was rejected and was not run."}

    result = execute_tool("run_simulation", action.arguments)
    response = {
        "status": result.get("status", "error"),
        "action_id": action_id,
        "result": result,
        "provider": action.provider,
        "model": action.model,
    }
    response["answer"] = await _explain_simulation_result(action, result)
    return response


def pending_action_count() -> int:
    now = time.time()
    with _PENDING_ACTIONS_LOCK:
        expired = [key for key, action in _PENDING_ACTIONS.items() if action.expires_at <= now]
        for key in expired:
            del _PENDING_ACTIONS[key]
        return len(_PENDING_ACTIONS)
