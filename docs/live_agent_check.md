# Gemini agent check

**Verification boundary:** The local checks below used the exact Render start
path (`python scripts/start_render.py`, gateway port 8787). The live checks
below were made against
`https://adaptive-energy-brain-aeb.onrender.com` after commit `ca241cb` was
deployed. No API key or credential is included here.

The assistant was called with “What does a battery's state of charge (SOC)
percentage indicate?” The Gemini response was successful and labeled its
provenance as general energy guidance, with no site measurements.

The agent was asked “Plan tomorrow's battery schedule and compare GNN-MPC,
CVaR-MPC and DRO-MPC.” The first call encountered a transient Gemini 503 and
returned the plain-assistant fallback; a retry succeeded with provider
`gemini`, model `gemini-2.5-flash`, and status `success`. Its answer was
generated guidance, not a measured site schedule; saved hourly forecast arrays
were not loaded in that runtime. Any numerical statements in generated text
are not treated here as verified results.

A separate approval-flow check requested a one-hour synthetic `zero_action`
simulation. The first response was `approval_required`; nothing ran until the
approval endpoint returned `success`. The completed result was marked
`synthetic: true` and `hours_completed: 1`. The pending card was captured at
`docs/screenshots/gateway/agent_approval.png`. Its UI check replayed the actual
locally created pending response and submitted approval to the local gateway;
the browser then displayed the successful result.

```json
{
  "scope": "local Render gateway only",
  "assistant": {
    "http_status": 200,
    "status": "success",
    "provider": "gemini",
    "model": "gemini-2.5-flash",
    "data_provenance": "General energy guidance; no site measurements provided"
  },
  "agent_planning": {
    "request": "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC",
    "http_status": 200,
    "status": "success",
    "provider": "gemini",
    "model": "gemini-2.5-flash",
    "retry_note": "A prior attempt returned a transient 503 and safe plain-assistant fallback."
  },
  "approval": {
    "request": "one-hour synthetic zero_action simulation",
    "initial_status": "approval_required",
    "approval_http_status": 200,
    "approval_status": "success",
    "controller": "zero_action",
    "hours_completed": 1,
    "synthetic": true
  },
  "hosted_render_status": "not evaluated in this local check"
}
```

## Live planning-prompt retest after `ba1936c`

After Render served the frontend revision from commit `ba1936c`, the exact
planning prompt was sent three times to `POST /api/agent/chat` with provider
`gemini` and model `gemini-2.5-flash`. The first and third requests completed
successfully using published benchmark tools; the second returned honest
partial results after a `ModelUnavailableError`. None attempted
`run_simulation`, and no simulation was run.

The numerical benchmark claims in the successful model-generated narratives
were cross-checked against the published MCP result payloads available in this
checkout. Those reports are synthetic study artifacts, not live utility
measurements. `get_forecast` returned `partial` with missing hourly arrays, so
these responses did not produce or validate an hourly battery schedule.

```json
{
  "commit": "ba1936c",
  "request": "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC",
  "provider": "gemini",
  "model": "gemini-2.5-flash",
  "attempts": [
    {
      "attempt": 1,
      "http_status": 200,
      "status": "success",
      "debug": null,
      "tool_calls": [
        {"name": "get_controller_comparison", "status": "success"},
        {"name": "get_risk_results", "status": "success"},
        {"name": "get_dro_results", "status": "success"},
        {"name": "get_forecast", "status": "partial"}
      ]
    },
    {
      "attempt": 2,
      "http_status": 200,
      "status": "partial",
      "debug": "ModelUnavailableError",
      "tool_calls": [
        {"name": "get_risk_results", "status": "success"},
        {"name": "get_dro_results", "status": "success"},
        {"name": "get_controller_comparison", "status": "success"},
        {"name": "get_forecast", "status": "partial"}
      ]
    },
    {
      "attempt": 3,
      "http_status": 200,
      "status": "success",
      "debug": null,
      "tool_calls": [
        {"name": "get_risk_results", "status": "success"},
        {"name": "get_dro_results", "status": "success"},
        {"name": "get_controller_comparison", "status": "success"},
        {"name": "get_forecast", "status": "partial"}
      ]
    }
  ],
  "simulation_requested": false,
  "secrets_recorded": false
}
```

## Live Render verification

The 12 Dec 2026 deployed-UI refresh captured all 12 requested routes at
1440x900 with dark color scheme and device scale factor 1. Every route returned
HTTP 200. Eleven routes had zero console errors and failed requests; Smart
control emitted one console error because
`GET /api/meta-selector/results` returned HTTP 500. Its visible policy timeline
still rendered, but the learned selector section reported that its result
summary was unavailable. The dusk scene, city/tree silhouettes, and tower are
visible in the current captures. See
`docs/screenshots/live/README.md` and
`docs/screenshots/live/contact_sheet.png` for the inventory and per-route
checks. The AI Agent battery-status answer is captured in
`docs/screenshots/live/live-agent-answer.png`.

The live timeseries endpoint returned 24 illustrative synthetic records with
`local_timezone: Asia/Dhaka`; the maximum solar record is timestamped
`06:00Z`, which displays at `12:00` local. The chart rendered on the live
dashboard and shows the timezone label.

The requested Gemini assistant question returned HTTP 200, status `success`,
provider `gemini`, model `gemini-2.5-flash`, and provenance
`General energy guidance; no site measurements provided`.

The exact agent planning question (“Plan tomorrow's battery schedule and
compare GNN-MPC, CVaR-MPC and DRO-MPC”) was sent six times to the live API.
Each returned the safe `status: error` response and plain-assistant fallback;
the exact planning question therefore remains a live issue. Short Gemini
agent requests can succeed: a live `get_system_overview` request returned
`status: success` with that MCP tool marked successful. The separate approval
flow below also succeeded.
The browser does not receive raw exceptions; the public response alone does
not identify the underlying server-side cause.

A separate historical live Gemini agent request for a one-hour synthetic
`zero_action` simulation returned `approval_required`. The pending response
was rendered and approved at that time; the API returned `success`, and the
result was explicitly marked synthetic and completed one hour. Its old
approval screenshot was retired in the current-theme refresh. No approval
action was taken during the 12 Dec 2026 screenshot capture.

```json
{
  "assistant": {
    "http_status": 200,
    "status": "success",
    "provider": "gemini",
    "model": "gemini-2.5-flash",
    "data_provenance": "General energy guidance; no site measurements provided"
  },
  "planning_agent": {
    "request": "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC",
    "attempts": 6,
    "http_status": 200,
    "status": "error",
    "provider": null,
    "model": null,
    "answer": "The AI agent is temporarily unavailable. The plain assistant can still help: [plain-assistant fallback]"
  },
  "approval_agent": {
    "request": "Request approval to run a one-hour synthetic zero_action simulation. Do not execute it before approval.",
    "initial_status": "approval_required",
    "provider": "gemini",
    "model": "gemini-2.5-flash",
    "approval_http_status": 200,
    "approval_status": "success",
    "controller": "zero_action",
    "hours_completed": 1,
    "synthetic": true
  },
  "read_tool_agent": {
    "request": "Use get_system_overview and summarize the system in one sentence.",
    "http_status": 200,
    "status": "success",
    "provider": "gemini",
    "tool_calls": [
      {
        "name": "get_system_overview",
        "status": "success"
      }
    ]
  }
}
```
