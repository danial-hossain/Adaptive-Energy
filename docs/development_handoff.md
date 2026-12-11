# Development Handoff

## Completed before this phased task

- Corrected the conflicting GNN-Transformer forecast claim to the documented
  held-out test results: GNN-Transformer MAE/RMSE 12.6947/17.2082 kW and
  seasonal-persistence MAE/RMSE 9.3719/16.2025 kW. The test docs explicitly
  state that seasonal persistence had lower aggregate error. Added a regression
  test tying MCP metrics to the reports.
- Pinned optional assistant dependencies, pinned SciPy, and configured Render
  to install the assistant requirements.

## Phase 1: Local Ollama and Gemini provider

- Added Ollama/Gemini provider routing, environment-based selection, local
  default selection when Ollama responds, and status reporting for both
  providers and installed Ollama models. The floating assistant and AI
  Assistant page now expose provider/model selectors and label each answer.
- Default local model is `qwen2.5:3b`. `.env.example` and README document manual
  model installation and `OLLAMA_NUM_GPU`. `ollama list` and the loopback tags
  endpoint showed the model installed; no model was downloaded.
- Focused mocked-provider tests passed **33**. `npm test --prefix frontend`
  passed **12**; `npm run build --prefix frontend` succeeded.

## Phase 2: MCP tools and approved simulations

- Retained the original ten tools and added `get_energy_status`,
  `get_forecast`, `run_simulation`, `get_simulation_results`, and
  `get_risk_metrics`; expanded `get_battery_status` with selected-source SOC,
  configuration limits, and a throughput-based degradation estimate when a
  completed run provides the necessary data.
- MCP responses use a common status/data/source/synthetic envelope. Forecast
  arrays are read only from `results/forecasting/evaluation.json` and
  `predictions.npz`; when absent, the tool returns only documented aggregate
  metrics and clearly reports that hourly arrays are unavailable.
- Simulations reuse the existing controller registry and physical simulator.
  Only checkpoint-free rule-based controllers are allow-listed; synthetic and
  held-out test data are the only accepted sources. Runs are bounded to 168
  hours with a timeout, and completed outputs are created exclusively at
  `results/agent_runs/<run_id>.json` without overwrite. `REQUIRES_APPROVAL`
  contains `run_simulation`.
- Added stdio-default and loopback Streamable HTTP CLI transports plus
  `docs/mcp_server.md` with the VS Code MCP configuration. A synthetic
  simulation was exercised through the real simulator in a temporary test
  output directory; checkpoint-dependent controller selection and unavailable
  held-out split data return explicit errors.
- MCP regression command:
  `.\.venv\Scripts\python.exe -m pytest tests\test_mcp_server.py -q -p no:cacheprovider --tb=short -k "not test_mcp_controller_comparison_test_partition"`
  passed **36 tests**. The excluded controller-comparison test is in the
  pre-change failure list because local benchmark artifacts are absent.
- Full suite after Phase 2:
  `.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --tb=no`
  completed with **1,159 passed, 33 failed, 3 warnings**. All 33 failing IDs
  match [test_baseline_failures.txt](test_baseline_failures.txt); no new
  failures were introduced. Missing split, benchmark and trained-checkpoint
  artifacts remain unavailable and were not regenerated.

## Environment and next bounded task

- Use `.\.venv\Scripts\python.exe` on this Windows machine. Do not run
  `scripts/setup_windows_storage.ps1`, use E:/F:, or pull Ollama models.
- Tests must continue to mock Ollama, Gemini, internet and any other external
  services.
- **Next task:** Phase 3, add the PydanticAI/MCP agent and human approval flow,
  preserving the offline assistant fallback.
