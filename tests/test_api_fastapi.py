import io
import json

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from src.api_fastapi import app as api_module

client = TestClient(api_module.app)


def _envelope(name, arguments=None):
    return {
        "status": "success",
        "data": {"tool": name, "arguments": arguments or {}},
        "source": "test fixture",
        "synthetic": True,
    }


def test_health_and_typed_data_routes(monkeypatch):
    calls = []

    def fake_execute(name, arguments=None):
        calls.append((name, arguments or {}))
        return _envelope(name, arguments)

    monkeypatch.setattr(api_module, "execute_tool", fake_execute)
    assert client.get("/health").status_code == 200
    assert client.get("/energy/status?partition=val").json()["data"]["tool"] == "get_energy_status"
    assert client.get("/forecast?horizon_hours=12").json()["data"]["arguments"]["horizon_hours"] == 12
    assert client.get("/battery").json()["data"]["tool"] == "get_battery_status"
    assert client.get("/risk").json()["data"]["tool"] == "get_risk_metrics"
    assert client.get("/controllers/comparison?partition=test").json()["data"]["tool"] == "get_controller_comparison"
    assert client.get(f"/simulations/{'a' * 32}").json()["data"]["tool"] == "get_simulation_results"
    assert [call[0] for call in calls] == [
        "get_energy_status",
        "get_forecast",
        "get_battery_status",
        "get_risk_metrics",
        "get_controller_comparison",
        "get_simulation_results",
    ]
    assert client.get("/forecast?horizon_hours=169").status_code == 422
    assert client.get("/simulations/../../outside").status_code in (404, 422)


def test_simulation_request_validates_limits_and_allowlist(monkeypatch):
    calls = []
    monkeypatch.setattr(api_module, "execute_tool", lambda name, arguments: calls.append((name, arguments)) or _envelope(name, arguments))

    response = client.post("/simulations", json={
        "controller": "zero_action",
        "scenario": "synthetic",
        "hours": 24,
        "timeout_seconds": 30,
    })
    assert response.status_code == 200
    assert calls[0][0] == "run_simulation"
    assert client.post("/simulations", json={"hours": 169}).status_code == 422
    assert client.post("/simulations", json={"controller": "mpc_gnn_transformer"}).status_code == 422
    assert len(calls) == 1


def test_agent_chat_and_approval_endpoints_use_existing_agent(monkeypatch):
    from src.assistant import agent

    async def fake_chat(message, provider, model):
        return {
            "status": "approval_required",
            "answer": "Approval is needed.",
            "tool_calls": [{"name": "run_simulation", "args": {"hours": 2}, "result": {"status": "approval_required"}}],
            "sources": [],
            "provider": provider,
            "model": model,
            "action_id": "b" * 32,
        }

    async def fake_approve(action_id, decision):
        return {"status": "rejected", "action_id": action_id, "answer": "Not run."}

    monkeypatch.setattr(agent, "run_agent_chat", fake_chat)
    monkeypatch.setattr(agent, "approve_action", fake_approve)
    chat = client.post("/agent/chat", json={"message": "Plan", "provider": "ollama", "model": "qwen2.5:3b"})
    assert chat.status_code == 200
    assert chat.json()["status"] == "approval_required"
    assert chat.json()["tool_calls"][0]["name"] == "run_simulation"
    decision = client.post("/agent/approve", json={"action_id": "b" * 32, "decision": "reject"})
    assert decision.status_code == 200
    assert decision.json()["status"] == "rejected"
    assert client.post("/agent/chat", json={"message": ""}).status_code == 422


def test_webhook_requires_constant_time_secret_and_can_call_agent(monkeypatch):
    from src.assistant import agent

    monkeypatch.setenv("N8N_WEBHOOK_SECRET", "test-secret")
    async def fake_chat(message, provider, model):
        return {"status": "success", "answer": message, "tool_calls": [], "sources": [], "provider": "ollama", "model": "qwen2.5:3b"}

    monkeypatch.setattr(agent, "run_agent_chat", fake_chat)
    payload = {"event": "daily-plan", "message": "Summarize tomorrow"}
    assert client.post("/webhooks/n8n", json=payload).status_code == 401
    assert client.post("/webhooks/n8n", json=payload, headers={"X-Webhook-Secret": "wrong"}).status_code == 401
    accepted = client.post("/webhooks/n8n", json=payload, headers={"X-Webhook-Secret": "test-secret"})
    assert accepted.status_code == 200
    assert accepted.json()["agent_result"]["answer"] == "Summarize tomorrow"


def test_exports_support_json_csv_and_xlsx(monkeypatch):
    run_id = "c" * 32
    simulation = {
        "run_id": run_id,
        "controller": "zero_action",
        "scenario": "synthetic",
        "hours_completed": 1,
        "source": "synthetic scenario",
        "synthetic": True,
        "records": [{"hour": 0, "load_kw": 10.0, "battery_soc": 0.5}],
    }
    monkeypatch.setattr(api_module, "execute_tool", lambda name, arguments: {
        "status": "success",
        "data": simulation,
        "source": "synthetic scenario",
        "synthetic": True,
    })

    json_response = client.get(f"/exports/{run_id}?format=json")
    csv_response = client.get(f"/exports/{run_id}?format=csv")
    xlsx_response = client.get(f"/exports/{run_id}?format=xlsx")
    assert json.loads(json_response.text)["run_id"] == run_id
    assert "load_kw" in csv_response.text
    workbook = load_workbook(io.BytesIO(xlsx_response.content), read_only=True)
    assert workbook.sheetnames == ["Summary", "Intervals"]
    assert client.get(f"/exports/{run_id}?format=xml").status_code == 422


def test_swagger_and_openapi_are_available():
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/agent/chat" in schema["paths"]
    assert "/exports/{run_id}" in schema["paths"]
