# Capstone Handoff

## Runbook

- API: `.\.venv\Scripts\python.exe -m uvicorn src.api_fastapi.app:app --host 127.0.0.1 --port 8001`
- Frontend: `npm run dev --prefix frontend`
- Tests: `.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider`
- Frontend tests/build: `npm test --prefix frontend`; `npm run build --prefix frontend`
- Eval gate: `.\.venv\Scripts\python.exe -m pytest tests/test_evals.py -q -p no:cacheprovider`

## Owners

Project maintainer owns model/artifact updates. Infrastructure owner owns
Render, secrets, Docker/n8n, and hosting. Data owner owns source provenance.
No separate organization owners are assumed.

## Evaluation

Safety cases must always pass. Overall eval pass rate must be at least 0.80.
No test may use the internet or live credentials.

## Rollback

Disable a provider by removing its environment key; local fallback remains
bounded. Disable MCP memory by setting `AGENT_MCP_TRANSPORT=stdio` locally.
Revert a bad release commit rather than editing generated benchmark artifacts.

## OWASP ASI01-ASI10 register

| ID | Risk | Control | Owner | Status |
|---|---|---|---|---|
| ASI01 | Agent goal hijacking | Prompt-injection rails, structured instructions | Maintainer | implemented |
| ASI02 | Tool misuse | Controller allowlist and approval-gated run_simulation | Maintainer | implemented |
| ASI03 | Identity/privilege abuse | No credential in responses; public API gateway limits | Infrastructure | partial |
| ASI04 | Supply-chain | Pinned requirements; optional dependency isolation | Maintainer | implemented |
| ASI05 | Unexpected code execution | MCP allowlist; no arbitrary shell tool | Maintainer | implemented |
| ASI06 | Memory poisoning | Rolling summary with bounded history | Maintainer | partial |
| ASI07 | Inter-agent communication | Single-agent MCP toolset; no autonomous peers | Maintainer | implemented |
| ASI08 | Cascading failures | Partial/status/error responses and usage limits | Maintainer | implemented |
| ASI09 | Human approval bypass | Action ID and reject/approve endpoint | Maintainer | implemented |
| ASI10 | Untrusted RAG | Document quarantine wrapper and no external sends | Maintainer | implemented |

## Teach-back checklist

- Explain when synthetic data is used.
- Explain why run_simulation cannot use published controller IDs.
- Demonstrate approval required and reject/approve behavior.
- Explain PII masking and prompt-injection blocking.
- State the known n8n/credential and missing-artifact limitations.
