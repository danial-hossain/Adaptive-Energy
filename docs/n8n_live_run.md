# n8n live run

## Production activation attempt (2026-12-12)

The existing n8n container was healthy (`GET /healthz` returned HTTP 200), but
the REST workflow-management endpoint returned HTTP 401 and no n8n API or
login credential was configured for this process. A production
`POST /webhook/dataset-uploaded` returned HTTP 404. The local FastAPI callback
was not listening on port 8001 during this attempt. Therefore the workflow
could not be activated through the authenticated REST API/UI, and this attempt
did not trigger a callback or simulation. No authentication bypass, direct
database edit, or CLI-only activation was used. The production webhook remains
**unresolved**.

## Part 4 rerun (2026-12-11)

The existing Docker n8n service was healthy at `/healthz` (HTTP 200), but its
workflow-management endpoints required authentication: `GET /rest/workflows`,
`GET /api/v1/workflows`, and `GET /rest/login` each returned HTTP 401. No
usable n8n account/API credential was provided to this process. Per the
requested UI/REST activation constraint, I did not bypass authentication via
the database or CLI. The workflow was not activated or changed, and no new
production webhook POST was made; therefore the existing 404 ingress issue
remains **unresolved**. The previously documented 404 and manual-trigger
success remain the latest webhook evidence below. No n8n secret or credential
was recorded.

**Latest rerun (2026-12-11):** Docker Desktop 29.8.1 and n8n 2.9.4
completed the dataset-demo workflow's authenticated callback and synthetic
simulation nodes. The n8n container was healthy again after the run. The
latest rerun used a one-shot manual trigger because production webhook
registration could not be verified with the CLI-imported workflow.

## Latest rerun

- FastAPI ran on port 8001 with a temporary process-only
  `N8N_WEBHOOK_SECRET` matching the test workflow's callback header. The secret
  was neither printed nor committed.
- A temporary inactive clone retained the workflow's authenticated
  `/webhooks/n8n` callback and its existing 24-hour `zero_action` synthetic
  simulation request, but used a manual trigger and omitted SMTP.
- Executed it with
  `docker run --rm --volumes-from adaptive-energy-n8n-1 n8nio/n8n:2.9.4 execute --id=phase17manual933dbc568e984f50bb5ff2cf74394cc --rawOutput`.
  The Compose container was stopped during the one-shot run to avoid a task
  broker port collision, then restarted and checked at `/healthz` (HTTP 200).
- The workflow returned run
  `020746b529d746a38a14b147dc224e04`. `GET
  /simulations/020746b529d746a38a14b147dc224e04` returned `success`,
  `synthetic=true`, 24 requested/completed hours, and zero constraint
  violations. The result is stored at
  `results/agent_runs/020746b529d746a38a14b147dc224e04.json`.

**Webhook limitation:** production `POST /webhook/...` requests to the
CLI-imported workflows returned 404 even after n8n logged them as activated.
This rerun therefore verifies the real n8n-to-FastAPI callback and simulation
nodes, not the production webhook ingress. No uploaded records were consumed,
no email was sent, and no credentials were created.

## Previous webhook run

The earlier local run used a temporary copy of
`n8n/workflows/dataset_uploaded.json`, published it, and POSTed a
`dataset_uploaded` event to `/webhook/dataset-uploaded`. The webhook returned
HTTP 200, its authenticated callback to `/webhooks/n8n` was accepted, and the
workflow completed a 24-hour synthetic simulation:

```text
HTTP status: 200
Simulation status: success
Run ID: 7551108d469c43ada4299770930a8fcc
Hours completed: 24
Origin: synthetic
Artifact: results/agent_runs/7551108d469c43ada4299770930a8fcc.json
```

That test copy removed the ingress-auth requirement and email node; the API
callback used a generated secret that was not added to the repository or
`.env`. The workflow was unpublished afterward. The uploaded dataset was not
used by the simulation.

## Limitations

The dataset-upload workflow acknowledges an upload event and starts its
documented synthetic demo simulation. It does not feed uploaded records into
the simulation, and the result is not an evaluation of those records.
Configure n8n Header Auth, SMTP credentials, and required variables before
using the full notification workflow described in
[automation.md](automation.md).
