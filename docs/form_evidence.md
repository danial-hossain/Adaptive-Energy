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
| LLMs used | Same live question (“What does battery state of charge (SOC) mean in an energy storage system?”) answered by Qwen2.5:3b and Llama3.2:3b through Ollama. Also made a live Gemini assistant call asking what SOC indicates and a Gemini agent question asking what SOC tells an energy operator; both succeeded with configured model `gemini-2.5-flash` (SDK warned it routes to `gemini-3.5-flash-lite`). No API key value was printed or committed. |
| Prompt usage | `docs/prompt_library.md`; `AGENT_INSTRUCTIONS` in `src/assistant/agent.py` |
| Token optimization | `src/assistant/memory.py`; `docs/token_optimization.md`; measured 9,978→7,052 characters |
| RAG techniques | Contextual headers, heading chunking, 0.95 cosine dedup, hybrid vector/BM25 in `src/assistant/rag.py` |
| MCP servers/tools | `src/assistant/mcp_server.py`; 16 registered tools including `search_project_docs`; `docs/mcp_server.md` |
| MCP transports | stdio and Streamable HTTP in `src/assistant/mcp_server.py`; live HTTP listener on port 8765 |
| MCP client/framework | PydanticAI `src/assistant/agent.py`; `tests/test_agent.py` |
| Evaluation | `docs/claims_verification.md`; `docs/test_baseline_failures.txt`; 32 final baseline failures |
| Guardrails | Approval gate in `src/assistant/agent.py`; loopback Ollama guard; MCP 168-hour/60-second simulation limits |
| Workflow automation | Live local n8n webhook run recorded in `docs/n8n_live_run.md`; it ran a 24-hour synthetic simulation (`7551108d469c43ada4299770930a8fcc`). The uploaded records were not consumed; SMTP notification was omitted and the temporary test workflow was unpublished. |
| Local runtimes/models | Ollama live checks with both installed `qwen2.5:3b` and `llama3.2:3b`, using the same battery-SOC question |
| AI-DLC | `AGENTS.md`; phase commits; `docs/development_handoff.md`; `specs/` |
| /docs page | `frontend/src/pages/DocsPage.jsx`; `docs/screenshots/docs_page.png` |
| Glass UI theme | `frontend/src/index.css`; `frontend/src/components/GridBackdrop.jsx`; dashboard/battery/agent screenshots |
| Hosting | `render.yaml`; `requirements-render.txt`; no live Render deployment claim |
