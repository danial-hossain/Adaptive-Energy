# Form evidence

| Form item | Exact evidence |
|---|---|
| Data sources | `docs/opsd.md`; `src/data/opsd.py`; `configs/data_sources.yaml`; `data/samples/opsd/` |
| Acquisition methods | `src/data/acquisition.py`; real OPSD SHA-256 cache under ignored `data/raw/opsd/`; provenance sidecar |
| Formats/parsers | `src/data/user_datasets.py`; `tests/test_user_dataset_formats.py`; `tests/test_opsd.py` |
| Storage | `src/storage/warehouse.py`; Prefect one-shot result in `data/warehouse/` |
| Visualization | `frontend/src/pages/OverviewDashboard.jsx`; `frontend/src/index.css`; `docs/screenshots/dashboard.png` |
| ML methods | GNN: `src/forecasting/models/`; RandomForest/XGBoost: `src/forecasting/baselines.py`; OPSD: `src/forecasting/opsd.py` |
| Orchestration | `flows/energy_pipeline.py`; `docker-compose.n8n.yml`; `n8n/workflows/` |
| APIs/exports | `src/dashboard/api.py`; `src/api_fastapi/app.py`; `tests/test_api_fastapi.py` |
| Embeddings/RAG | `src/assistant/rag.py`; real 1,394-chunk MiniLM ingestion; `tests/test_rag.py` |
| Agentic RAG | `search_project_docs` in `src/assistant/mcp_server.py`; `tests/test_agentic_rag_memory.py` |
| Tunneling | `scripts/tunnel.ps1`; `scripts/tunnel.sh`; `docs/tunnel.md` |
| LLMs used | Qwen live check; llama3.2 unavailable; `src/assistant/ollama_service.py`; `src/assistant/gemini_service.py` |
| Prompt usage | `docs/prompt_library.md`; `AGENT_INSTRUCTIONS` in `src/assistant/agent.py` |
| Token optimization | `src/assistant/memory.py`; `docs/token_optimization.md`; measured 9,978→7,052 characters |
| RAG techniques | Contextual headers, heading chunking, 0.95 cosine dedup, hybrid vector/BM25 in `src/assistant/rag.py` |
| MCP servers/tools | `src/assistant/mcp_server.py`; 16 registered tools including `search_project_docs`; `docs/mcp_server.md` |
| MCP transports | stdio and Streamable HTTP in `src/assistant/mcp_server.py`; live HTTP listener on port 8765 |
| MCP client/framework | PydanticAI `src/assistant/agent.py`; `tests/test_agent.py` |
| Evaluation | `docs/claims_verification.md`; `docs/test_baseline_failures.txt`; 32 final baseline failures |
| Guardrails | Approval gate in `src/assistant/agent.py`; loopback Ollama guard; MCP 168-hour/60-second simulation limits |
| Workflow automation | n8n workflow JSON and `docs/n8n_live_run.md`; Docker engine limitation explicitly recorded |
| Local runtimes/models | Ollama 3B live check; `qwen2.5:3b` installed; llama3.2 not pulled |
| AI-DLC | `AGENTS.md`; phase commits; `docs/development_handoff.md`; `specs/` |
| /docs page | `frontend/src/pages/DocsPage.jsx`; `docs/screenshots/docs_page.png` |
| Glass UI theme | `frontend/src/index.css`; `frontend/src/components/GridBackdrop.jsx`; dashboard/battery/agent screenshots |
| Hosting | `render.yaml`; `requirements-render.txt`; no live Render deployment claim |
