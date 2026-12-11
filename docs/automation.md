# Local automation and analytical storage

## Prefect pipeline

`flows/energy_pipeline.py` runs four bounded stages: create and validate an
isolated synthetic input using the existing Part 2/3 utilities; make a causal
24-hour seasonal-persistence forecast from its first 24 hours; run the existing
zero-action controller through the MCP simulation implementation; and append
forecast and simulation rows to DuckDB-readable Parquet files under
`data/warehouse/`. Generated inputs and forecasts are labelled synthetic.
This is an illustrative local pipeline, not a measured-data forecast or a
production scheduler. The `--serve-daily` entry point registers the
`adaptive-energy-daily-0700` Prefect deployment with a daily `0 7 * * *`
schedule in `Asia/Dhaka`; the serving process and Prefect server must remain
running.

Use the project environment for a one-shot run:

```powershell
.\.venv\Scripts\python.exe -m flows.energy_pipeline --hours 24
```

For the daily 07:00 Asia/Dhaka deployment, keep this process running:

```powershell
$env:PREFECT_API_URL = 'http://127.0.0.1:4210/api'
.\.venv\Scripts\python.exe -m flows.energy_pipeline --serve-daily --hours 24
```

Start the local scheduler in a separate terminal first:

```powershell
.\.venv\Scripts\prefect.exe server start --host 127.0.0.1 --port 4210
```

The deployment uses Prefect's `Cron` schedule with the explicit
`Asia/Dhaka` timezone. The warehouse appends new UUID-named Parquet files,
partitioned by UTC date; it never replaces existing records. In Python,
`register_views()` returns a
DuckDB connection with `time_series` and `simulation_results` views when their
files exist. `cost_summary()` reports per-run net operating cost, and
`renewable_utilisation_summary()` computes utilized renewable energy divided
by available renewable energy. An absent table or metric is returned as
unavailable rather than fabricated.

## Optional Streamlit/Plotly warehouse dashboard

The separate dashboard at `dashboard/streamlit_app.py` reads only the existing
DuckDB/Parquet warehouse and the committed OWID Bangladesh sample. Install its
optional, pinned dependencies and run it with:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-streamlit-dashboard.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard/streamlit_app.py
```

Set `ADAPTIVE_ENERGY_WAREHOUSE` to select a different local warehouse. Missing
forecast/actual fields, controller labels, or simulation rows are called out
as unavailable; the app does not infer a comparison from absent data. Emissions
are explicitly an estimate using Bangladesh's annual national-average factor,
not real-time or site-specific intensity. Streamlit and Plotly are excluded
from the hosted profile.

## n8n local demo

The Compose file pins n8n and binds its UI/webhook port to `127.0.0.1` only.
It is not started by tests and the workflows are inactive when imported.

1. Copy `.env.example` to `.env`, set a fresh `N8N_ENCRYPTION_KEY`, and set
   `N8N_WEBHOOK_SECRET` to the same random value configured for FastAPI.
2. Start the API on a Docker-reachable host interface, with local firewall
   rules limiting access:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.api_fastapi.app:app --host 0.0.0.0 --port 8001
   ```

3. In another terminal, start n8n:

   ```powershell
   docker compose -f docker-compose.n8n.yml up -d
   ```

4. Open `http://127.0.0.1:5678`, import
   `n8n/workflows/daily_energy_plan.json` and
   `n8n/workflows/dataset_uploaded.json`, configure an SMTP credential and
   the n8n variables `ENERGY_PLAN_FROM_EMAIL`, `ENERGY_PLAN_EMAIL`, and
   `N8N_WEBHOOK_SECRET`, then activate only the workflow you intend to use.
   The upload-event workflow also needs an n8n Header Auth credential for its
   incoming webhook. Set its header to the secret expected by the trigger.
5. Stop n8n with `docker compose -f docker-compose.n8n.yml down`. The named
   `n8n_data` volume is retained; `down -v` removes that service data and is
   intentionally not part of the normal stop command.

The daily workflow emails either the agent's response or localhost-only
approval/rejection links for a pending `run_simulation` action. The dataset
workflow sends its event through the secret-protected `/webhooks/n8n` endpoint,
then launches a **synthetic zero-action demo simulation**. The uploaded
dataset's records are not consumed by that simulation; it must not be
interpreted as a replay or evaluation of the uploaded file. The API uses
`host.docker.internal` to reach the host from Docker Desktop. Docker, n8n,
SMTP, and the API are not required for the Python tests.
