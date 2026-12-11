# Form evidence

| Form item | Exact evidence |
|---|---|
| Data sources | `docs/opsd.md`; `src/data/opsd.py`; `src/data/noaa.py`; `src/data/nrel.py`; `src/data/owid_energy.py`; `docs/data_requirements.md`; samples in `data/samples/{opsd,noaa,owid}/` |
| Acquisition methods | `src/data/acquisition.py`; NOAA 2024 raw cache plus station provenance; OWID raw SHA-256 and retrieval/source/license details; NREL fetcher implemented but API host was unreachable, so no sample is claimed |
| Formats/parsers | `src/data/user_datasets.py`; `tests/test_user_dataset_formats.py`; `tests/test_opsd.py` |
| Storage | `src/storage/warehouse.py`; Prefect one-shot result in `data/warehouse/` |
| Visualization | React dashboard and weather analytics: `frontend/src/pages/OverviewDashboard.jsx`, `frontend/src/components/WeatherDatasetAnalytics.jsx`; optional warehouse dashboard: `dashboard/streamlit_app.py` with Streamlit/Plotly, `requirements-streamlit-dashboard.txt`; emissions use OWID's annual national-average factor |
| ML methods | GNN-Transformer: `src/forecasting/models/`; RandomForest/XGBoost: `src/forecasting/baselines.py`; OPSD: `src/forecasting/opsd.py`; optional PyG encoder: `src/forecasting/models/pyg_encoder.py`; optional Hugging Face PatchTST CPU run and synthetic-only metrics: `docs/part3_methods_status.md` |
| Optimization methods | Optional CVXPY/Clarabel backend for existing CVaR-MPC and DRO-MPC LPs: `src/control/cvxpy_solvers.py`; equivalence tests in `tests/test_cvxpy_solvers.py`; SciPy HiGHS remains default |
| PPO framework | Stable-Baselines3 usage in `src/rl/training.py` and lazy controller registration in `src/evaluation/controller_registry.py`; optional pin in `requirements-rl-training.txt` |
| Meta-learning | Partial / not implemented; `src/control/adaptive_policy_selector.py` remains rule-based. No meta-training or held-out comparison is claimed; status in `docs/part3_methods_status.md`. |
| Orchestration | `flows/energy_pipeline.py`; one local 24-hour Prefect flow completed as run `9efea9cf412748cd976dcb854b4cc3be`; active loopback deployment schedule inspected as daily 07:00 Asia/Dhaka. `docker-compose.n8n.yml`; latest n8n callback/synthetic run `020746b529d746a38a14b147dc224e04`; production webhook ingress limitation recorded in `docs/n8n_live_run.md` |
| APIs/exports | `src/dashboard/api.py`; `src/api_fastapi/app.py`; `tests/test_api_fastapi.py` |
| Embeddings/RAG | `src/assistant/rag.py`; real 1,394-chunk MiniLM ingestion; `tests/test_rag.py` |
| Agentic RAG | `search_project_docs` in `src/assistant/mcp_server.py`; `tests/test_agentic_rag_memory.py` |
| Tunneling | `scripts/tunnel.ps1`; `scripts/tunnel.sh`; verified short-lived Cloudflare Quick Tunnel to loopback FastAPI port 8001 returned `/health` 200 and was stopped; details/security posture in `docs/tunnel.md` |
| LLMs used | Same live SOC question answered by Qwen2.5:3b and Llama3.2:3b through Ollama. Live Render Gemini assistant call succeeded. After `ba1936c`, the exact Gemini planning request ran three times: two successful responses using published benchmark tools and one `partial` response with `ModelUnavailableError`; no `run_simulation` call occurred. A separate Gemini agent simulation request and approval succeeded for a one-hour synthetic `zero_action` run. No key value was printed or committed. |
| Prompt usage | `docs/prompt_library.md`; `AGENT_INSTRUCTIONS` in `src/assistant/agent.py` |
| Token optimization | `src/assistant/memory.py`; `docs/token_optimization.md`; measured 9,978→7,052 characters |
| RAG techniques | Contextual headers, heading chunking, 0.95 cosine dedup, hybrid vector/BM25 in `src/assistant/rag.py` |
| MCP servers/tools | `src/assistant/mcp_server.py`; 16 registered tools including `search_project_docs`; `docs/mcp_server.md` |
| MCP transports | stdio and Streamable HTTP in `src/assistant/mcp_server.py`; live HTTP listener on port 8765 |
| MCP client/framework | PydanticAI `src/assistant/agent.py`; `tests/test_agent.py` |
| Evaluation | `docs/claims_verification.md`; `docs/test_baseline_failures.txt`; final full suite: 1,265 passed, 32 failures, 27 warnings. All 32 failing test IDs match the recorded baseline; no new failure. Frontend: 18 tests passed and production build succeeded; eval gate: 4 passed. |
| Guardrails | Approval gate in `src/assistant/agent.py`; loopback Ollama guard; MCP 168-hour/60-second simulation limits |
| Workflow automation | Previous live local n8n webhook run (`7551108d469c43ada4299770930a8fcc`) and latest n8n one-shot callback/synthetic run (`020746b529d746a38a14b147dc224e04`) are recorded in `docs/n8n_live_run.md`. The latest run completed 24 synthetic hours; ingress returned 404 for CLI-imported workflows, uploaded records were not consumed, and SMTP was omitted. |
| Local runtimes/models | Ollama live checks with both installed `qwen2.5:3b` and `llama3.2:3b`, using the same battery-SOC question |
| AI-DLC | `AGENTS.md`; phase commits; `docs/development_handoff.md`; `specs/` |
| /docs page | `frontend/src/pages/DocsPage.jsx` includes source, use, license, sample-path, and live-fetch-status table; `docs/screenshots/docs_page.png`; `docs/screenshots/gateway/docs_1440.png` and `docs/screenshots/gateway/docs_1920.png` (local port 8787) |
| Streamlit visualization evidence | `dashboard/streamlit_app.py`; screenshot `docs/screenshots/streamlit.png`; optional requirements stay outside Render |
| Render gateway | `src/dashboard/public_preview.py`; route/static/dependency-isolation tests; all 12 routes and the chart verified against the deployed URL with no browser/HTTP errors. After `ba1936c`, the exact Gemini planning prompt returned two successful benchmark-tool responses and one partial response preserving results after a `ModelUnavailableError`; no simulation was attempted. Live screenshots and response summaries are recorded in `docs/screenshots/live/` and `docs/live_agent_check.md`. |
| Glass UI theme | `frontend/src/index.css`; `frontend/src/components/GridBackdrop.jsx`; dashboard, all-pages contact sheet, and dusk screenshots under `docs/screenshots/gateway/` |
| Hosting | `render.yaml`; `requirements-render.txt`; the public Render deployment is live at https://adaptive-energy-brain-aeb.onrender.com; hosted routes and chart were verified as recorded in `docs/claims_verification.md` |
| FDE industry research | `research/INDUSTRY.md`; 12 cited public-sector lenses with access dates; unverified points labelled hypothesis |
| FDE discovery/scope/handoff | `capstone/discovery.md`; `capstone/scope.md`; `capstone/handoff.md`; ASI01-ASI10 register and teach-back checklist |
| Eval set/runner | `capstone/eval_set.jsonl`; `tests/test_evals.py`; `promptfooconfig.yaml`; no live key required |
| Guardrails | `src/assistant/rails.py`; English/Bangla prompt-injection patterns, untrusted document quarantine, PII masking, and external-action/output checks |
| Tracing | `src/assistant/tracing.py`; trace_id in agent JSON; JSONL under gitignored `traces/`; Langfuse remains optional |
| DOCX/export reports | Optional `python-docx` export in `src/api_fastapi/app.py`; `requirements-docx.txt`; live report screenshot remains partial until run |
| Stack/SBOM/CI | `Dockerfile`; `frontend/Dockerfile`; `docker-compose.yml`; `.github/workflows/ci.yml`; `scripts/pin_check.py`; `scripts/generate_sbom.py`; `docs/sbom/software_bill_of_materials.json` |
| Knowledge graph/Graph RAG | `src/assistant/knowledge_graph.py`; `search_knowledge_graph` MCP tool; `tests/test_knowledge_graph.py`; Neo4j optional and Docker-only |
| Cheap-model routing | `src/assistant/model_routing.py`; offline routing tests; Gemini context-cache before/after measurement remains partial |
| Extra local models | `gemma2:2b` and `deepseek-r1:1.5b` live SOC answers; summary in `docs/token_optimization.md` |
| MCP usage record | `docs/mcp_used.md`; project MCP server and Playwright used; GitHub MCP explicitly not claimed in this continuation |
