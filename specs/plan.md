# Implementation plan

1. Reconcile forecast claims and pin optional assistant dependencies.
2. Add Ollama/Gemini provider support, MCP tools, and an approval-gated agent.
3. Implement contextual RAG and a typed FastAPI surface.
4. Add local automation examples and append-only DuckDB/Parquet storage.
5. Add masked tree-forecast baselines and validated multi-format uploads.
6. Redesign the dashboard around the dusk grid scene and reusable glass surfaces.
7. Add demo tunnel safeguards, architecture/prompt documentation, and claims
   verification.
8. Run regression checks and bounded local smoke tests; record limitations.

Each phase updates `docs/development_handoff.md` and is committed separately.
External services and public tunnels remain opt-in and are not started by tests.
