# Adaptive Energy Brain

[![CI](https://github.com/danial-hossain/Adaptive-Energy/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/danial-hossain/Adaptive-Energy/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![License](https://img.shields.io/badge/license-TBD-lightgrey)](#license)

Adaptive Energy Brain is a research dashboard for renewable energy forecasting,
battery dispatch, controller evaluation, risk analysis, and adaptive control.
It combines a React/Vite interface with a Python HTTP API and includes bounded
CSV dataset uploads and an optional energy-assistant interface.

**Live demo:** [adaptive-energy-brain-aeb.onrender.com](https://adaptive-energy-brain-aeb.onrender.com)
The free Render instance may take about 60 seconds to wake.

> [!IMPORTANT]
> This project is a research prototype. It uses synthetic and simulated data
> unless a user explicitly uploads and selects a dataset. It is not validated
> for real-world equipment control, safety-critical operations, or grid dispatch.

## Features

- Interactive energy monitoring and battery-discharge dashboards
- Forecasting metrics and comparative controller analysis
- CVaR, DRO, and adaptive-policy research results
- Simulation result exports
- Bounded CSV/XLSX/JSON upload, validation, analysis, and column mapping
- Read-only research API with an illustrative-data fallback
- Ollama/Qwen2.5 and optional Gemini assistants, MCP tools, and an approval-gated agent
- Contextual ChromaDB retrieval, FastAPI, Prefect, n8n examples, and DuckDB/Parquet storage
- Public-demo safeguards for rate limiting and request validation

## Overview story and Demo tour

The [Overview story](https://adaptive-energy-brain-aeb.onrender.com/overview)
explains the research workflow using repository-sourced facts and labels
synthetic study evidence. The **Demo** button (or `D`) starts a route-specific
tour of the visible widgets; tours do not submit questions or approve actions.
Story numbers are maintained in `frontend/src/config/storyFacts.js` and
checked against their source files.
The orbit-to-campus scene maps data-source arcs to repository sources; the
forecast ribbon is illustrative. **Play story** runs the nine chapters without
audio or API writes.

![Overview story, orbit chapter](docs/screenshots/overview/cinematic_01_1440.png)

![Dashboard Demo tour](docs/screenshots/tour/dashboard.png)

## Research status

The data pipeline, simulator, rule-based baselines, GNN-Transformer forecasting
pipeline, and selected risk/adaptive experiments are implemented. The GNN-
Transformer forecast did not outperform seasonal persistence overall in the
reported held-out experiment: aggregate test MAE/RMSE were 12.6947/17.2082 kW
for the GNN-Transformer and 9.3719/16.2025 kW for seasonal persistence. These
are reported synthetic-case-study results, not measured campus data.

The supervised contextual k-NN meta-policy selector is a synthetic research
result; gradient-based meta-learning, deep reinforcement learning, real-time
control, and safety-critical grid integration are not production capabilities.
See [Development Handoff](docs/development_handoff.md) for verified status and
limitations.

## Architecture

```mermaid
flowchart LR
  UI[React + Vite dashboard] -->|/api| API[Dashboard API]
  UI --> FAST[FastAPI + Swagger]
  API --> STORE[Validated CSV / XLSX / JSON uploads]
  API --> LOCAL[Ollama + Qwen2.5]
  API --> CLOUD[Optional Gemini]
  API --> AGENT[PydanticAI agent]
  AGENT -->|MCP client| MCP[MCP server]
  MCP --> RAG[ChromaDB + Sentence Transformers RAG]
  MCP --> SIM[Existing microgrid simulator]
  SIM --> CTRL[Existing controllers and baselines]
  PREFECT[Prefect pipeline] --> DATA[Data preparation + forecasting]
  DATA --> SIM
  PREFECT --> WH[DuckDB + Parquet warehouse]
  N8N[n8n workflow examples] --> FAST
```

### Data sources

| Source | What is used | License / attribution | Small sample | Live-fetch status |
|---|---|---|---|---|
| Synthetic scenario | Clearly labelled generated demand, solar, wind, and prices for reproducible simulation | Project-generated scenario; not measured campus data | `configs/synthetic_scenario.yaml` | Local generation verified; no external fetch |
| OPSD Germany | Hourly country-level load, solar, and wind; not campus data | Source-specific rights may apply; see [OPSD terms](https://open-power-system-data.org/terms) and package metadata | `data/samples/opsd/opsd_format_synthetic_fixture.csv` (synthetic format fixture) | Loader and a prior real cached acquisition were verified; current raw cache is ignored |
| NOAA ISD Dhaka | Temperature, dew point, wind, and source-native sky-cover code at Hazrat Shahjalal International station `41922099999` | NOAA NCEI public data; cite [Global Hourly / ISD](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database) | `data/samples/noaa/noaa_dhaka_2024.csv` | 2024 station data acquired and sample/provenance checks verified |
| NSRDB from NLR (formerly NREL), Dhaka | Himawari PSM v3 hourly GHI, DNI, DHI, temperature, and wind for 2020 | [NLR NSRDB Himawari download](https://developer.nlr.gov/docs/solar/nsrdb/himawari-download/) | `data/samples/nlr/nsrdb_dhaka_sample.csv` (168 hours; provenance and checksums adjacent) | Live NLR fetch verified; 2020 is the latest year in this supported Himawari product |
| Our World in Data / Ember | Bangladesh annual electricity carbon-intensity factor and electricity-generation mix shares; emissions are estimated, not real-time | OWID CC BY 4.0 with Ember attribution; see [OWID terms](https://ourworldindata.org/how-to-use-our-world-in-data) | `data/samples/owid/bangladesh_electricity.csv` | Source CSV fetched because the configured local raw cache was absent; checksum/provenance recorded |
| User uploads | User-supplied CSV, XLSX, or JSON measurements | User is responsible for rights and provenance | No project sample | Parsed and validated locally; origin is not independently verified |

NOAA/NSRDB-from-NLR weather is validated through the canonical schema. The optional
weather-to-solar adapter produces an explicitly derived, caller-capacity-based
irradiance proxy; it is not a calibrated PV performance model. Bangladesh
grid-emissions estimates use the latest available annual national average,
not site-specific or real-time intensity.

### Main directories

| Path | Purpose |
|---|---|
| `frontend/` | React, Vite, and Tailwind user interface |
| `src/dashboard/` | Python API and public-preview gateway |
| `src/data/` | Dataset ingestion, validation, splitting, and analysis |
| `src/simulation/` | Microgrid simulation environment |
| `src/baselines/` | Causal controller baselines |
| `src/forecasting/` | Forecasting models and evaluation pipeline |
| `src/assistant/` | Ollama/Gemini, RAG, MCP, and agent integrations |
| `src/risk/` | Risk-management components |
| `src/api_fastapi/` | Optional FastAPI endpoints and Swagger |
| `src/storage/` | DuckDB and Parquet warehouse helpers |
| `flows/`, `n8n/` | Prefect flow and n8n workflow examples |
| `tests/` | Python and frontend test coverage |
| `configs/` | Data, experiment, and controller configuration |
| `results/` | Generated and repository-tracked research results |

## Prerequisites

- Python 3.12
- Node.js 20 or newer
- npm
- Git
- Windows, Linux, or macOS

Python dependencies are listed in `requirements.txt`. The frontend dependencies
and exact lockfile are in `frontend/package.json` and
`frontend/package-lock.json`.

## Local setup

### 1. Clone the repository

```bash
git clone https://github.com/danial-hossain/Adaptive-Energy.git
cd Adaptive-Energy
```

### 2. Create a Python environment

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

To enable the optional Gemini/RAG/MCP assistant locally, install its pinned
dependencies as well:

```powershell
python -m pip install -r requirements-assistant.txt
```

The contextual RAG index uses the locally cached `all-MiniLM-L6-v2` Sentence
Transformers model and never downloads it at runtime. See
[docs/rag.md](docs/rag.md) for indexing and source-retrieval evaluation.

If PowerShell blocks virtual-environment activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

**Linux or macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

For the optional Gemini/RAG/MCP assistant, also install
`requirements-assistant.txt`.

### 3. Install and build the frontend

```bash
cd frontend
npm ci
npm run build
cd ..
```

## Run locally

Open two terminals from the project root.

**Terminal 1 - API**

```bash
python -m src.dashboard.api 8000
```

**Terminal 2 - Public preview**

```bash
python -m src.dashboard.public_preview
```

Open `http://127.0.0.1:8787`.

For frontend development with hot reload, open a third workflow:

```bash
cd frontend
npm run dev
```

Then open `http://127.0.0.1:5173`. Vite proxies `/api` requests to the Python
API on port 8000.

The sidebar data-source selector includes the optional **OPSD Germany ·
country-level** source. Acquire the publisher package first; see
[docs/opsd.md](docs/opsd.md) for its provenance, license caveat, offline
fixture, and simulator/tree-baseline adapters. OPSD records are national-grid
observations and must not be interpreted as campus measurements.

The `python main.py` command prints a project status summary only. It does not
start the dashboard.

## Run the full local demo

Use the project virtual environment and keep services local. Dashboard study
results are synthetic unless a user selects an uploaded dataset.

1. Install the core and optional assistant dependencies. Start Ollama locally
   with `qwen2.5:3b` already installed; the application never downloads models.
2. Start the dashboard API:

   ```powershell
   .\.venv\Scripts\python.exe -m src.dashboard.api 8000
   ```

3. In another terminal, start the Vite frontend:

   ```powershell
   npm run dev --prefix frontend
   ```

   Open `http://127.0.0.1:5173`.
4. Open **AI Agent** to use MCP tools. A requested simulation is not executed
   until explicitly approved and writes only a new
   `results/agent_runs/<run_id>.json`.
5. Connect an MCP client over stdio with
   `.\.venv\Scripts\python.exe -m src.assistant.mcp_server --transport stdio`.
   Streamable HTTP is opt-in with `--transport streamable-http --port 8765`.
6. To start the typed API and Swagger UI:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.api_fastapi.app:app --port 8001
   ```

   Open `http://127.0.0.1:8001/docs`. Prefect, DuckDB, and n8n setup are
   optional; see [docs/automation.md](docs/automation.md).

The optional Streamlit/Plotly warehouse dashboard is separate from the React
UI. Install `requirements-streamlit-dashboard.txt`, then run
`.\.venv\Scripts\python.exe -m streamlit run dashboard/streamlit_app.py`.
Forecast-versus-actual and controller comparisons are displayed only when the
warehouse contains aligned source rows.

The optional typed API can be started separately:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api_fastapi.app:app --port 8001
```

Its Swagger UI is available at `http://127.0.0.1:8001/docs`; see
[docs/api_fastapi.md](docs/api_fastapi.md).

## Assistant configuration

The assistant supports local Ollama and Gemini. It prefers Ollama when available
if `ENERGY_ASSISTANT_PROVIDER` is unset; otherwise it uses Gemini. Set the
provider explicitly to `ollama` or `gemini` to override that choice. See
`.env.example` for variable names. Never commit an actual `.env` file or API key.

Install Ollama separately, then manually install the local model (the app does
not download models):

```powershell
ollama pull qwen2.5:3b
```

`OLLAMA_NUM_GPU=0` keeps inference on the CPU for predictable local startup;
set `OLLAMA_NUM_GPU=-1` to let Ollama select GPU offload automatically.

Set environment variables on the backend only:

```dotenv
ENERGY_ASSISTANT_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:3b
OLLAMA_NUM_GPU=0
GEMINI_API_KEY=your-api-key
GEMINI_MODEL=gemini-2.5-flash
```

Gemini calls send the question, bounded conversation history, and selected
dataset summary to Google. The public preview does not require an assistant
access key; anyone who can reach the public site can send Gemini requests and
consume the configured API quota. Apply usage limits in Google AI Studio and
monitor API usage. Never put `GEMINI_API_KEY` in frontend code.

Uploaded CSV/XLSX/JSON data is validated and summarized by the backend; raw
upload content is not included in assistant prompts.

## Tests

Run the Python suite:

```bash
python -m pytest tests -q -p no:cacheprovider
```

Run the frontend unit tests:

```bash
cd frontend
npm test
npm run build
```

Run all relevant tests before releasing changes. This repository has no live equipment
dependency, GPU requirement, or external dataset requirement for the existing
test suite.

## Security boundaries

- The public preview exposes only an allowlisted set of API routes.
- Cross-origin POST requests and direct source, asset traversal, and internal
  internal model endpoints are blocked.
- Uploaded CSV/XLSX/JSON files are size and row bounded.
- Raw uploaded file content is not passed to the assistant.
- Local secrets and generated data are excluded by `.gitignore`.
- LLM output never executes forecasting, retraining, optimization, or equipment
  control.
- Review legal, privacy, cost, and data-retention requirements before accepting
  real-world data.

## Optional ML setup

The default API and dashboard do not require training dependencies. PyTorch,
GPU, Colab, or data-training configuration is only needed for reproducible
research experiments.

- [ML environment setup](docs/ml_environment_setup.md)
- [Windows storage setup](docs/windows_storage_setup.md)
- [AI stack integration plan](docs/ai_stack_integration_plan.md)

## Real vs. research/future work

| Area | Current status |
|---|---|
| Data and controller results | Synthetic research case-study artifacts, not campus telemetry |
| Dashboard and validated uploads | Implemented; uploaded data is user-supplied and not independently verified |
| GNN-Transformer forecast | Implemented; seasonal persistence had lower aggregate held-out test MAE and RMSE |
| Tree forecasting baselines | Runnable via `scripts/run_tree_baselines.py`; synthetic scores are labelled and not compared directly with the GNN held-out experiment |
| Battery simulator and rule-based controllers | Existing research simulator; not a physical controller |
| k-NN meta-policy selector | Trained/evaluated on held-out synthetic episodes; not measured campus performance |
| Ollama/Qwen2.5 | Optional local provider; model must already be installed |
| Gemini | Optional cloud provider; requires a server-side key and sends selected prompts/data to Google |
| Agent/MCP and approval | Implemented local research tooling; simulation requires approval |
| FastAPI, Prefect, warehouse, n8n | Implemented integration examples; deployment and external workflows remain opt-in |
| Real-time grid dispatch and safety certification | Future work; not implemented or validated |

## Dashboard screenshots

These local screenshots illustrate the interface, not measured energy results.

| Dashboard | Battery storage | AI Agent |
|---|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Battery storage](docs/screenshots/battery.png) | ![AI Agent](docs/screenshots/assistant.png) |

## License

No license is currently specified. Confirm the intended license before
redistributing or commercializing this project.
