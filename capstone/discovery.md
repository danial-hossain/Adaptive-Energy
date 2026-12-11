# Discovery

## Users

Primary users are campus/microgrid operators and renewable-community operators
who need a bounded research assistant and explainable dispatch evidence.

## Workflow

1. Select synthetic, OPSD, or a validated user source.
2. Review forecasts and controller benchmarks.
3. Ask the assistant for an English or Bangla explanation.
4. Request a checkpoint-free simulation.
5. Review approval details and approve/reject without direct equipment actuation.
6. Export JSON, CSV, XLSX, or DOCX evidence.

## Systems

The UI calls the FastAPI/Dashboard API; the agent uses PydanticAI plus MCP,
RAG, approved local/Gemini models, and existing simulation interfaces.

## Data access

Synthetic, OPSD, NOAA, OWID, and bounded user uploads are supported to the
extent implemented. A real 168-hour Dhaka sample of NSRDB from NLR (formerly
NREL), Himawari PSM v3, was fetched and joined with NOAA weather; it is
regional satellite-derived weather, not campus telemetry. The associated
simulator replay uses explicitly synthetic load and economic assumptions.
See `docs/nlr_weather_join_run.md` for source hashes and run details.

## One measurable KPI

The acceptance KPI is whether users can reach a cited, approval-gated planning
answer or an honest partial result without an unhandled 500. Offline tests cover
tool limits and rejection; live evidence is recorded separately.

## Risks

LLM hallucination, stale benchmarks, PII, prompt injection, unsupported actions,
missing artifacts, and public-host resource limits. Controls are rails,
MCP allowlists, human approval, bounded payloads, trace-only operational IDs,
and honest partial/error statuses.
