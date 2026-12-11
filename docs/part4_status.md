# Part 4 status

## Streamlit and Plotly

Added `dashboard/streamlit_app.py` with separately pinned optional dependencies
in `requirements-streamlit-dashboard.txt`. It reads the existing DuckDB/Parquet
warehouse and OWID Bangladesh sample, shows cost and renewable-utilization
summaries, renders run cost, reports forecast/actual and controller comparisons
only when the required fields exist, and labels emissions as a Bangladesh
annual national-average estimate. A local Streamlit app test passed and a
Playwright screenshot is saved at `docs/screenshots/streamlit.png`.

## Prefect

The `--serve-daily` entry point now defines an active daily 07:00 Asia/Dhaka
cron schedule. The deployment was registered and inspected on a loopback
Prefect server; one scheduled deployment run completed (flow-run ID
`1d1b4b48-335f-4c0d-b488-a0c7cc428dc6`). A separate one-shot pipeline run
completed 24 synthetic simulation hours and persisted forecast and simulation
Parquet records (run ID `9efea9cf412748cd976dcb854b4cc3be`). These runs are
synthetic and not measured campus results.

## n8n

**Partial / blocked:** the local n8n service returned HTTP 200 at `/healthz`,
but workflow-management endpoints returned HTTP 401. Without an authorized
account or API credential, the existing workflow could not be activated via
the UI/REST API. The prior production webhook 404 remains unresolved; no
authentication bypass or direct database edits were attempted. See
`docs/n8n_live_run.md`.

## Tunnel

Ran the requested PowerShell tunnel script with Cloudflare Quick Tunnel,
exposing only the loopback FastAPI service on port 8001 for a short health
check. The public `/health` request returned HTTP 200 after one DNS-propagation
retry. The service and tunnel were stopped; no public hostname or secret is
recorded. See `docs/tunnel.md` for the security posture.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_streamlit_dashboard.py tests/test_energy_pipeline.py tests/test_warehouse.py -q -p no:cacheprovider
```

Result: **8 passed**. `pip check` reported no broken requirements. The n8n
activation/webhook path is the remaining Part 4 blocker.
