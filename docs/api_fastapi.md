# FastAPI service

The typed FastAPI service reuses the existing dashboard data source and MCP
tools; it does not replace `src/dashboard/api.py`.

Start it from the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api_fastapi.app:app --port 8001
```

Swagger UI is at `http://127.0.0.1:8001/docs`. The service exposes health,
energy status, forecasts, battery and risk metrics, controller comparisons,
saved simulations, bounded simulation runs, agent chat/approval, authenticated
n8n webhooks, and CSV/JSON/XLSX exports.

Simulation requests accept only the existing checkpoint-free allow-list,
`synthetic` or held-out `test` scenarios, 1–168 hours, and a maximum 60-second
simulator timeout. Agent-initiated simulations remain approval-gated through
the agent approval endpoint. The n8n webhook requires
`X-Webhook-Secret: $N8N_WEBHOOK_SECRET`.

The API tests use FastAPI's local `TestClient` and mocked agent/MCP calls; they
do not contact external services.
