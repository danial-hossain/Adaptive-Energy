# Claims verification

“Verified live” means exercised against a running local service or generated
from an actual local run. Unit tests and static configuration checks alone do
not count. No hosted deployment or cloud tunnel was used. A real Gemini
assistant request and a real Gemini agent request both succeeded; no key value
was printed or committed.

| Technology / feature | Implemented | File path | Test name / evidence | Verified live | How to demo |
|---|---|---|---|---|---|
| Ollama provider | yes | `src/assistant/ollama_service.py` | `tests/test_ollama_assistant.py::test_ollama_chat_contract_and_history` | yes | Run Ollama locally and ask a question in AI Agent. |
| Qwen2.5:3b | yes | `.env.example`, `src/assistant/ollama_service.py` | Live same-question check: “What does battery state of charge (SOC) mean in an energy storage system?” Answer described the stored/available share of capacity (including a 50% example). | yes | Select `qwen2.5:3b` in the local Ollama assistant. |
| Llama3.2:3b | yes | `src/assistant/ollama_service.py` | Same live question as Qwen; answer described SOC as the battery capacity available for use, ranging from 0% to 100%. | yes | Select `llama3.2:3b` in the local Ollama assistant. |
| Gemini provider | yes | `src/assistant/gemini_service.py` | Live assistant question: “What does a battery's state of charge (SOC) percentage indicate?” Gemini described SOC as stored energy relative to total capacity and compared it to a fuel gauge. Configured model `gemini-2.5-flash` returned success; PydanticAI warned that it routes to `gemini-3.5-flash-lite`. | yes | Configure a server-side `GEMINI_API_KEY` and select Gemini. |
| PydanticAI agent | yes | `src/assistant/agent.py` | `tests/test_agent.py`; live Ollama `/api/agent/chat` plus approval; live Gemini agent question: “In one sentence, what does battery state of charge tell an energy operator?” Gemini described the stored and discharge-ready fraction of total capacity. | yes (Ollama and Gemini) | Ask the planning question from README, then approve the pending simulation. |
| MCP server | yes | `src/assistant/mcp_server.py` | `tests/test_mcp_server.py::test_mcp_tools_registration`; stdio/HTTP server and 16-tool registry verified | yes | Run the documented MCP stdio client command or Streamable HTTP on port 8765. |
| MCP `search_project_docs` | yes | `src/assistant/mcp_server.py` | `tests/test_agentic_rag_memory.py::test_document_search_uses_registered_mcp_tool_fallback`; live MiniLM query | yes | Call `search_project_docs` with a project question; hosted builds use BM25 fallback. |
| MCP `get_system_overview` | yes | `src/assistant/mcp_server.py` | `test_mcp_system_overview` | no | Call `get_system_overview` from an MCP client. |
| MCP `get_energy_summary` | yes | `src/assistant/mcp_server.py` | `test_mcp_tools_use_standard_source_envelope` | no | Call `get_energy_summary` from an MCP client. |
| MCP `get_forecast_metrics` | yes | `src/assistant/mcp_server.py` | `test_mcp_forecast_metrics` | no | Call `get_forecast_metrics`; results use documented held-out metrics. |
| MCP `get_energy_status` | yes | `src/assistant/mcp_server.py` | `test_energy_status_uses_latest_selected_research_record` | no | Call with no arguments or a selected uploaded dataset ID. |
| MCP `get_forecast` | yes | `src/assistant/mcp_server.py` | `test_forecast_missing_artifacts_returns_only_documented_metrics`; `test_forecast_loads_saved_arrays_at_latest_issue_time` | no | Call with a horizon; absent forecasts are reported unavailable. |
| MCP `run_simulation` | yes | `src/assistant/mcp_server.py` | `test_run_simulation_writes_retrievable_synthetic_result_only`; approved live run | yes | Request a one-hour `zero_action` synthetic run; approve it; inspect its run ID. |
| MCP `get_simulation_results` | yes | `src/assistant/mcp_server.py` | `test_run_simulation_writes_retrievable_synthetic_result_only` | no | Call using a previously generated run ID. |
| MCP `get_battery_status` | yes | `src/assistant/mcp_server.py` | `test_mcp_battery_status`; `test_battery_status_uses_run_soc_and_throughput_degradation` | no | Call from an MCP client; missing SOC remains unavailable. |
| MCP `get_risk_metrics` | yes | `src/assistant/mcp_server.py` | `test_risk_metrics_combine_cvar_dro_and_constraint_violations` | no | Call from an MCP client; absent benchmark artifacts are disclosed. |
| MCP `get_controller_comparison` | yes | `src/assistant/mcp_server.py` | `test_mcp_controller_comparison_test_partition` (known baseline failure: missing Colab results) | no | Call for validation or test; test results require the absent benchmark artifacts. |
| MCP `get_risk_results` | yes | `src/assistant/mcp_server.py` | `test_mcp_risk_and_dro_results` | no | Call from an MCP client. |
| MCP `get_dro_results` | yes | `src/assistant/mcp_server.py` | `test_mcp_risk_and_dro_results` | no | Call from an MCP client. |
| MCP `get_adaptive_policy_results` | yes | `src/assistant/mcp_server.py` | `test_mcp_adaptive_policy_results` | no | Call from an MCP client. |
| MCP `get_simulation_metadata` | yes | `src/assistant/mcp_server.py` | `test_mcp_tools_use_standard_source_envelope` | no | Call from an MCP client to inspect provenance metadata. |
| MCP `get_research_limitations` | yes | `src/assistant/mcp_server.py` | `test_mcp_research_limitations` | no | Call from an MCP client. |
| MCP stdio transport | yes | `src/assistant/mcp_server.py` | Registered 16-tool stdio server; live transport startup and tool registry | yes | `python -m src.assistant.mcp_server --transport stdio` with an MCP client. |
| MCP Streamable HTTP | yes | `src/assistant/mcp_server.py` | Started on `127.0.0.1:8765`; unauthenticated protocol probe received MCP JSON-RPC 400 missing-session response | yes | Opt in with `--transport streamable-http --port 8765`; use an MCP session-aware client. |
| ChromaDB | yes | `src/assistant/rag.py` | Real local ingestion created 1,394 chunks and 26 skipped duplicates | yes | Run `scripts/ingest_rag_docs.py`, then query the persistent collection. |
| Sentence Transformers | yes | `src/assistant/rag.py`, `requirements-assistant.txt` | Real `all-MiniLM-L6-v2` download and 1,394-chunk index | yes | Re-run `scripts/ingest_rag_docs.py`; it uses the real MiniLM model and caches its weights. |
| Contextual RAG | yes | `src/assistant/rag.py` | Real live RAG query returned project docs | yes | Run `scripts/ingest_rag_docs.py` and query the local index. |
| Semantic Markdown chunking | yes | `src/assistant/rag.py` | `test_markdown_chunking_deterministic` | no | Ingest a Markdown file with headings and paragraphs. |
| Semantic deduplication | yes | `src/assistant/rag.py` | `test_semantic_dedup_skips_identical_content_from_a_new_file` | no | Ingest duplicate passages and inspect skipped-chunk counts. |
| Hybrid vector/BM25 search | yes | `src/assistant/rag.py`, `configs/rag.yaml` | `test_hybrid_search_uses_lexical_terms_and_source_filter` | no | Query the ingested corpus with lexical terms and a source filter. |
| FastAPI / Swagger | yes | `src/api_fastapi/app.py` | `tests/test_api_fastapi.py::test_swagger_and_openapi_are_available` | no | Run the documented Uvicorn command and open `/docs`. |
| Prefect flow | yes | `flows/energy_pipeline.py` | `tests/test_energy_pipeline.py::test_flow_connects_validation_forecast_simulation_and_storage` | yes | Run `python -m flows.energy_pipeline --hours 2` with a new warehouse path. |
| n8n workflows | partial | `n8n/workflows/`, `docs/n8n_live_run.md` | Live local webhook execution returned HTTP 200 and completed a 24-hour synthetic simulation (`7551108d469c43ada4299770930a8fcc`). This test clone omitted SMTP notification and was unpublished afterward; uploaded records were not used. | yes (local demo) | Configure n8n credentials before using the full notification workflow. |
| Rolling summary memory | yes | `src/assistant/memory.py`, `src/assistant/agent.py` | `tests/test_agentic_rag_memory.py::test_rolling_summary...`; live 9,978→7,052-character run | yes | Send more than the configured trigger length and inspect `/agent/chat` memory counts. |
| OPSD public data | yes | `src/data/opsd.py`, `docs/opsd.md` | `tests/test_opsd.py`, real cached 720-hour DE run, existing-simulator replay | yes | Select OPSD Germany in the UI after downloading the official cache. |
| OPSD tree baselines | yes | `src/forecasting/opsd.py`, `scripts/run_opsd_tree_baselines.py` | `tests/test_opsd_tree_adapter.py`; real and synthetic fixture runs | yes | Run the documented OPSD tree-baseline command; country scope remains explicit. |
| DuckDB warehouse | yes | `src/storage/warehouse.py` | `test_writes_utc_date_partitions_and_registers_duckdb_views` | yes | Run the Prefect one-shot flow and query its warehouse views. |
| Parquet storage | yes | `src/storage/warehouse.py` | `test_writes_utc_date_partitions_and_registers_duckdb_views` | yes | Run the one-shot flow with a fresh warehouse directory. |
| XGBoost baseline | yes | `src/forecasting/baselines.py` | `tests/test_forecasting_tree_baselines.py::test_tree_models_select_on_validation_and_test_only_after_selection`; synthetic artifact | yes | Run `scripts/run_tree_baselines.py`; artifact is explicitly synthetic. |
| RandomForest baseline | yes | `src/forecasting/baselines.py` | `test_tree_models_select_on_validation_and_test_only_after_selection`; synthetic artifact | yes | Run `scripts/run_tree_baselines.py`; selection uses validation only. |
| GNN-Transformer | yes | `src/forecasting/models/` | `tests/test_gnn_transformer.py`; saved study reports | no | Load the existing study artifacts; the laptop lacks the held-out Colab checkpoint/splits. |
| PPO | partial | `src/rl/`, `src/evaluation/ppo_validation.py` | `tests/test_ppo_discrete.py`, `tests/test_ppo_validation.py` | no | Run the relevant validation with available checkpoints; no deployable trained policy is claimed. |
| CVaR | yes | `src/control/cvar_mpc.py`, `src/assistant/mcp_server.py` | `tests/test_cvar_math.py`, `tests/test_cvar_mpc_controller.py` | no | Use the saved research benchmark; current checkout lacks some benchmark artifacts. |
| DRO | yes | `src/control/dro_mpc.py`, `src/assistant/mcp_server.py` | `tests/test_dro_math.py`, `tests/test_dro_mpc_controller.py` | no | Use the saved research benchmark; not a live control service. |
| Adaptive policy selection | yes | `src/control/adaptive_policy_selector.py` | `tests/test_adaptive_policy_selector.py` | no | Run the existing validation experiment with its required study artifacts. |
| CSV/XLSX/JSON upload | yes | `src/data/user_datasets.py`, `src/dashboard/api.py` | `tests/test_user_datasets.py`, `tests/test_user_dataset_formats.py` | no | Upload a file from **My Energy Data**; unsupported mappings remain unavailable. |
| JSON/CSV/XLSX exports | yes | `src/api_fastapi/app.py` | `tests/test_api_fastapi.py::test_exports_support_json_csv_and_xlsx` | no | Request `/exports/{run_id}?format=csv`, `json`, or `xlsx`. |
| cloudflared/ngrok tunnel scripts | yes | `scripts/tunnel.ps1`, `scripts/tunnel.sh` | PowerShell AST parse and Bash `-n` syntax checks | no | Review `docs/tunnel.md`; public exposure requires `DEMO_MODE=true` and explicit confirmation. |
| Spec-Kit-style documents | partial | `specs/spec.md`, `specs/plan.md`, `specs/tasks.md` | Manual content review; no Spec-Kit CLI was run | no | Read the three project specification documents. |
| AGENTS.md | yes | `AGENTS.md` | Read at task start; no automated test | no | Open the repository instructions before development. |
| React / Recharts | yes | `frontend/src/` | Frontend tests/build; refreshed `docs/screenshots/dashboard.png` shows dataset-local chart hours and the solar peak near noon. | yes | Run Vite and open the Dashboard or Forecast page. |
| Glass UI theme | yes | `frontend/src/index.css`, `frontend/src/components/GridBackdrop.jsx` | Frontend tests/build; Dashboard, Battery, and AI Agent screenshots | yes | Open the local dashboard in dark or light appearance. |
| Render deployment configuration | partial | `render.yaml`, `requirements-render.txt`, `scripts/start_render.py` | Minimal profile resolved, hosted build not deployed | no | Deploy through Render with required Gemini environment variables; no hosted deployment is claimed. |
