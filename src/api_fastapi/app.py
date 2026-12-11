"""Typed FastAPI endpoints backed by the existing dashboard and MCP services."""

import csv
from io import BytesIO, StringIO
import json
import os
import re
import secrets
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.assistant.mcp_server import ALLOWED_SIMULATION_CONTROLLERS, execute_tool

app = FastAPI(
    title="Adaptive Energy Brain API",
    description="Typed API over the existing research data sources, simulator, and assistant.",
    version="1.0.0",
)


class HealthResponse(BaseModel):
    status: str
    service: str
    mode: str
    version: str
    test_evaluation_present: bool
    validation_evaluation_present: bool


class ToolResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str
    data: Any | None = None
    source: str
    synthetic: bool
    error: str | None = None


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
            raise ValueError("controller must be an allow-listed, checkpoint-free controller.")
        return value


class AgentChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    provider: Literal["ollama", "gemini"] | None = None
    model: str | None = Field(default=None, max_length=100)


class AgentToolCall(BaseModel):
    name: str
    args: dict[str, Any]
    result: Any


class AgentChatResponse(BaseModel):
    status: str
    answer: str
    tool_calls: list[AgentToolCall] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    provider: str | None = None
    model: str | None = None
    action_id: str | None = None
    error: str | None = None
    debug: str | None = None
    trace_id: str | None = None


class AgentApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(min_length=1, max_length=64)
    decision: Literal["approve", "reject"]


class AgentApproveResponse(BaseModel):
    status: str
    action_id: str | None = None
    answer: str | None = None
    result: ToolResponse | None = None
    provider: str | None = None
    model: str | None = None
    error: str | None = None


class WebhookRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)
    message: str | None = Field(default=None, max_length=4000)
    provider: Literal["ollama", "gemini"] | None = None
    model: str | None = Field(default=None, max_length=100)


class WebhookResponse(BaseModel):
    status: str
    event: str
    agent_result: AgentChatResponse | None = None


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    from src.dashboard.api import TEST_RESULTS_DIR, VAL_RESULTS_DIR

    return HealthResponse(
        status="online",
        service="Adaptive Energy Brain FastAPI",
        mode="read_only_research_api",
        version="1.0.0",
        test_evaluation_present=(TEST_RESULTS_DIR / "test_benchmark_results.json").is_file(),
        validation_evaluation_present=(VAL_RESULTS_DIR / "comparative_benchmark_results.json").is_file(),
    )


@app.get("/energy/status", response_model=ToolResponse)
def energy_status(
    dataset_id: str | None = Query(default=None, pattern=r"^[a-f0-9]{32}$"),
    partition: Literal["test", "val"] = "test",
    controller_id: str = "mpc_gnn_transformer",
) -> dict[str, Any]:
    return execute_tool(
        "get_energy_status",
        {"dataset_id": dataset_id, "partition": partition, "controller_id": controller_id},
    )


@app.get("/forecast", response_model=ToolResponse)
def forecast(horizon_hours: int = Query(default=24, ge=1, le=168)) -> dict[str, Any]:
    return execute_tool("get_forecast", {"horizon_hours": horizon_hours})


@app.get("/battery", response_model=ToolResponse)
def battery_status(
    dataset_id: str | None = Query(default=None, pattern=r"^[a-f0-9]{32}$"),
    run_id: str | None = Query(default=None, pattern=r"^[a-f0-9]{32}$"),
) -> dict[str, Any]:
    return execute_tool("get_battery_status", {"dataset_id": dataset_id, "run_id": run_id})


@app.get("/risk", response_model=ToolResponse)
def risk_metrics() -> dict[str, Any]:
    return execute_tool("get_risk_metrics")


@app.get("/controllers/comparison", response_model=ToolResponse)
def controller_comparison(partition: Literal["test", "val"] = "test") -> dict[str, Any]:
    return execute_tool("get_controller_comparison", {"partition": partition})


@app.get("/simulations/{run_id}", response_model=ToolResponse)
def simulation_results(run_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise HTTPException(status_code=422, detail="run_id must be a 32-character hexadecimal id.")
    return execute_tool("get_simulation_results", {"run_id": run_id})


@app.post("/simulations", response_model=ToolResponse)
def create_simulation(request: SimulationRequest) -> dict[str, Any]:
    return execute_tool("run_simulation", request.model_dump())


@app.post("/agent/chat", response_model=AgentChatResponse)
async def agent_chat(request: AgentChatRequest) -> dict[str, Any]:
    from src.assistant.agent import run_agent_chat

    return await run_agent_chat(request.message, request.provider, request.model)


@app.post("/agent/approve", response_model=AgentApproveResponse)
async def agent_approve(request: AgentApproveRequest) -> dict[str, Any]:
    from src.assistant.agent import approve_action

    return await approve_action(request.action_id, request.decision)


@app.post("/webhooks/n8n", response_model=WebhookResponse)
async def n8n_webhook(
    request: WebhookRequest,
    webhook_secret: str | None = Header(default=None, alias="X-Webhook-Secret"),
) -> dict[str, Any]:
    configured_secret = os.environ.get("N8N_WEBHOOK_SECRET", "")
    if not configured_secret:
        raise HTTPException(status_code=503, detail="N8N_WEBHOOK_SECRET is not configured.")
    if not webhook_secret or not secrets.compare_digest(webhook_secret, configured_secret):
        raise HTTPException(status_code=401, detail="Invalid webhook secret.")

    agent_result = None
    if request.message:
        from src.assistant.agent import run_agent_chat

        agent_result = await run_agent_chat(request.message, request.provider, request.model)
    return {"status": "accepted", "event": request.event, "agent_result": agent_result}


@app.get("/exports/{run_id}", response_model=None)
def export_simulation(
    run_id: str,
    format: Literal["csv", "json", "xlsx", "docx"] = Query(default="csv"),
) -> Response:
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise HTTPException(status_code=422, detail="run_id must be a 32-character hexadecimal id.")
    envelope = execute_tool("get_simulation_results", {"run_id": run_id})
    if envelope.get("status") != "success" or not isinstance(envelope.get("data"), dict):
        raise HTTPException(status_code=404, detail=envelope.get("error", "Simulation result not found."))
    result = envelope["data"]
    filename = f"simulation-{run_id}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

    if format == "json":
        return Response(
            content=json.dumps(result, indent=2, allow_nan=False),
            media_type="application/json",
            headers=headers,
        )

    records = result.get("records")
    rows = records if isinstance(records, list) and all(isinstance(row, dict) for row in records) else []
    if format == "csv":
        output = StringIO(newline="")
        if rows:
            fieldnames = list(dict.fromkeys(key for row in rows for key in row))
            writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        else:
            writer = csv.writer(output)
            writer.writerow(["run_id", "controller", "scenario", "hours_completed", "source", "synthetic"])
            writer.writerow([
                result.get("run_id"),
                result.get("controller"),
                result.get("scenario"),
                result.get("hours_completed"),
                result.get("source"),
                result.get("synthetic"),
            ])
        return Response(content=output.getvalue(), media_type="text/csv", headers=headers)

    if format == "docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise HTTPException(status_code=503, detail="DOCX export dependency is not installed.") from exc
        document = Document()
        document.add_heading("Adaptive Energy Brain - Simulation Report", level=1)
        document.add_paragraph(
            "Research report for a synthetic or user-selected simulation. "
            "This is not a real-time operational dispatch."
        )
        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Field"
        table.rows[0].cells[1].text = "Value"
        for key, value in result.items():
            if key == "records":
                continue
            cells = table.add_row().cells
            cells[0].text = str(key)
            cells[1].text = json.dumps(value, ensure_ascii=False, allow_nan=False, default=str)
        if rows:
            document.add_heading("Interval records", level=2)
            for row in rows[:100]:
                document.add_paragraph(json.dumps(row, ensure_ascii=False, allow_nan=False, default=str))
        output = BytesIO()
        document.save(output)
        return Response(
            content=output.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers=headers,
        )

    from openpyxl import Workbook

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    summary.append(["Field", "Value"])
    for key, value in result.items():
        if key != "records":
            summary.append([key, json.dumps(value, allow_nan=False, default=str)])
    intervals = workbook.create_sheet("Intervals")
    if rows:
        fieldnames = list(dict.fromkeys(key for row in rows for key in row))
        intervals.append(fieldnames)
        for row in rows:
            intervals.append([json.dumps(row.get(key), allow_nan=False, default=str) if isinstance(row.get(key), (dict, list)) else row.get(key) for key in fieldnames])
    output = BytesIO()
    workbook.save(output)
    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )
