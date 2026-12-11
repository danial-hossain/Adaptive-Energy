# Adaptive Energy demo implementation specification

## Purpose

Deliver a local research/demo stack around the existing data pipeline,
`MicrogridEnvironment`, controller interfaces, and React dashboard without
claiming live campus measurements or physical control.

## User-facing requirements

- Offer local Ollama and optional Gemini assistants with visible provider/model.
- Expose bounded read-only MCP tools and approval-gated simulations.
- Keep forecasting train/validation/test boundaries and the masked-target
  contract intact; never use test results for selection.
- Support validated CSV, XLSX, and JSON uploads without altering research data.
- Present unavailable metrics as unavailable and label synthetic/illustrative
  charts.
- Preserve existing routes and make the UI keyboard-accessible and responsive.

## Safety and data constraints

- Do not download models, expose credentials, or connect to live equipment.
- Treat uploaded content as untrusted user data and do not execute it.
- Keep the physical simulator and completed baseline controllers unchanged.
- Never overwrite existing datasets, split bundles, or experiment artifacts.
- All service-dependent tests use mocks or local test doubles.

## Acceptance criteria

- Existing and added Python/frontend tests pass with no failures beyond the
  recorded baseline list.
- Research metrics match the source reports; baseline model selection uses only
  validation data and test is evaluated once.
- Documentation lists implementations and verification status honestly.
