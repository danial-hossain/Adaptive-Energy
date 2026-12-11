# Claims verification

“Verified live” means exercised against a running local service or generated
from an actual local run. Unit tests and static configuration checks alone do
not count. No hosted deployment, cloud tunnel, Gemini request, Docker/n8n
service, or Sentence Transformers model download was used.

| Technology / feature | Implemented | File path | Test name / evidence | Verified live | How to demo |
|---|---|---|---|---|---|
| Ollama provider | yes | `src/assistant/ollama_service.py` | `tests/test_ollama_assistant.py::test_ollama_chat_contract_and_history` | yes | Run Ollama locally and ask a question in AI Agent. |
| Qwen2.5:3b | yes | `.env.example`, `src/assistant/ollama_service.py` | `test_ollama_defaults_to_qwen_and_honors_model_environment` | yes | Set `OLLAMA_MODEL=qwen2.5:3b`; the installed local model answered through `/api/assistant/chat`. |
| Gemini provider | partial | `src/assistant/gemini_service.py` | `tests/test_ollama_assistant.py::test_explicit_gemini_selection_uses_gemini` (mocked) | no | Configure a server-side `GEMINI_API_KEY` and select Gemini. A real request was not made. |
| PydanticAI agent | yes | `src/assistant/agent.py` | `tests/test_agent.py`; live `/api/agent/chat` plus approval | yes | Ask the planning question from README, then approve the pending simulation. |
| MCP server | yes | `src/assistant/mcp_server.py` | `tests/test_mcp_server.py::test_mcp_tools_registration`; stdio client listed 15 tools | yes | Run the documented MCP stdio client command. |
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
| MCP stdio transport | yes | `src/assistant/mcp_server.py` | Local stdio client initialized and listed 15 tools | yes | `python -m src.assistant.mcp_server --transport stdio` with an MCP client. |
| MCP Streamable HTTP | yes | `src/assistant/mcp_server.py` | `test_mcp_cli_supports_stdio_and_streamable_http_without_binding_ports` (mocked) | no | Opt in with `--transport streamable-http --port 8765`; not started here. |
| ChromaDB | yes | `src/assistant/rag.py` | `test_rag_ingestion_and_retrieval` | no | Install assistant dependencies and run the RAG ingestion script. |
| Sentence Transformers | partial | `src/assistant/rag.py`, `requirements-assistant.txt` | RAG tests use a tiny fake embedder to avoid model downloads | no | Ingest docs with the configured `all-MiniLM-L6-v2` model already cached. |
| Contextual RAG | yes | `src/assistant/rag.py` | `test_rag_ingestion_and_retrieval` | no | Run `scripts/ingest_rag_docs.py` and query the local index. |
| Semantic Markdown chunking | yes | `src/assistant/rag.py` | `test_markdown_chunking_deterministic` | no | Ingest a Markdown file with headings and paragraphs. |
| Semantic deduplication | yes | `src/assistant/rag.py` | `test_semantic_dedup_skips_identical_content_from_a_new_file` | no | Ingest duplicate passages and inspect skipped-chunk counts. |
| Hybrid vector/BM25 search | yes | `src/assistant/rag.py`, `configs/rag.yaml` | `test_hybrid_search_uses_lexical_terms_and_source_filter` | no | Query the ingested corpus with lexical terms and a source filter. |
| FastAPI / Swagger | yes | `src/api_fastapi/app.py` | `tests/test_api_fastapi.py::test_swagger_and_openapi_are_available` | no | Run the documented Uvicorn command and open `/docs`. |
| Prefect flow | yes | `flows/energy_pipeline.py` | `tests/test_energy_pipeline.py::test_flow_connects_validation_forecast_simulation_and_storage` | yes | Run `python -m flows.energy_pipeline --hours 2` with a new warehouse path. |
| n8n workflows | partial | `n8n/workflows/` | Workflow JSONs are configuration examples; no n8n runtime test | no | Import a workflow into a local n8n instance; callbacks remain demo-only. |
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
| React / Recharts | yes | `frontend/src/` | `npm test --prefix frontend` (12 passed); production build; local screenshots | yes | Run Vite and open the Dashboard or Forecast page. |
| Glass UI theme | yes | `frontend/src/index.css`, `frontend/src/components/GridBackdrop.jsx` | Frontend tests/build; Dashboard, Battery, and AI Agent screenshots | yes | Open the local dashboard in dark or light appearance. |
| Render deployment configuration | partial | `render.yaml`, `scripts/start_render.py` | Build configuration reviewed; hosted deployment not run | no | Deploy through Render with required environment variables; no hosted verification is claimed. |
