# Adaptive Energy Brain MCP server

The MCP server retains its 10 existing tools and adds five new tool names:
`get_energy_status`, `get_forecast`, `run_simulation`,
`get_simulation_results`, and `get_risk_metrics`. `get_battery_status` is
extended to include selected-source SOC and a data-backed degradation estimate.
Every MCP response uses `status`, `data`, `source`, and `synthetic`; unavailable
artifacts are reported as unavailable or partial rather than replaced with
invented values.
Research results describe the project's synthetic hypothetical-campus case
study, not live utility measurements.

## Run locally

From the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe -m src.assistant.mcp_server --transport stdio
```

The default is `stdio`. For a loopback-only Streamable HTTP endpoint:

```powershell
.\.venv\Scripts\python.exe -m src.assistant.mcp_server --transport streamable-http --port 8765
```

The HTTP endpoint is served at `http://127.0.0.1:8765/mcp`. Stop either
transport with Ctrl+C.

## Tool list

| Tool | Purpose |
|---|---|
| `get_system_overview` | Hypothetical system and asset assumptions |
| `get_energy_summary` | Summarized saved hourly research records |
| `get_forecast_metrics` | Documented aggregate held-out forecast metrics |
| `get_energy_status` | Latest available generation, demand and SOC for an uploaded dataset or selected research partition/controller |
| `get_forecast` | Saved GNN-Transformer and seasonal-persistence forecasts; reports documented aggregate metrics if forecast arrays are absent |
| `run_simulation` | Runs the existing simulator for at most 168 hours with a checkpoint-free allow-listed controller |
| `get_simulation_results` | Reads a generated run by its 32-character ID |
| `get_battery_status` | Current available SOC, configured limits, and throughput-based degradation estimate when recorded |
| `get_risk_metrics` | CVaR, DRO and available constraint-violation results |
| `get_controller_comparison` | Saved controller comparisons for validation or held-out test |
| `get_risk_results` | Existing CVaR experiment results |
| `get_dro_results` | Existing DRO experiment results |
| `get_adaptive_policy_results` | Existing adaptive-selector results |
| `get_simulation_metadata` | Simulation provenance and reproducibility metadata |
| `get_research_limitations` | Documented scientific limitations |

`run_simulation` accepts controllers `zero_action`, `price_aware_continuous`,
`price_aware_discrete`, `self_consumption`, and `battery_preserving`. It accepts
only `synthetic` or `test` data, with `hours` from 1 through 168 and a bounded
timeout. Checkpoint-dependent controllers are not allow-listed; attempting to
select one returns a clear error. Synthetic inputs are generated in a temporary
directory, passed through the existing Part 2 data preparation and Part 3
simulator, and are not represented as measured data. Completed outputs are
created exclusively at `results/agent_runs/<run_id>.json`; existing files are
never overwritten. The shared `REQUIRES_APPROVAL` set marks `run_simulation`
for approval by agent hosts.

## VS Code client

Create `.vscode/mcp.json`:

```json
{
  "servers": {
    "adaptive-energy": {
      "type": "stdio",
      "command": "${workspaceFolder}\\.venv\\Scripts\\python.exe",
      "args": [
        "-m",
        "src.assistant.mcp_server",
        "--transport",
        "stdio"
      ]
    }
  }
}
```

The server does not download forecasting checkpoints, generate forecasts when
artifacts are absent, access future replay rows through controller observations,
or operate physical equipment.
