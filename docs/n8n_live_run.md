# n8n live run

**Status:** the local n8n workflow was exercised end to end on 2026-12-11.
Docker Desktop's Linux engine and n8n 2.9.4 were available. The uploaded
dataset was not used by the demo simulation.

## Executed

- Started FastAPI on `0.0.0.0:8001` and n8n on loopback `127.0.0.1:5678`.
- Imported a temporary local test copy of
  `n8n/workflows/dataset_uploaded.json`, published it, and POSTed a
  `dataset_uploaded` event to `/webhook/dataset-uploaded`.
- The n8n webhook returned HTTP 200. Its authenticated callback to
  `/webhooks/n8n` was accepted; the next node ran the existing synthetic
  `zero_action` simulation for 24 hours.
- Confirmed the run through `GET /simulations/{run_id}`:

```text
HTTP status: 200
Simulation status: success
Run ID: 7551108d469c43ada4299770930a8fcc
Hours completed: 24
Origin: synthetic
Artifact: results/agent_runs/7551108d469c43ada4299770930a8fcc.json
```

The source workflow's n8n Header Auth credential and SMTP notification were
not configured. For this loopback-only run, the temporary test copy removed
the ingress-auth requirement and the email node; the FastAPI callback still
used a generated callback secret that was not added to the repository or
`.env`. The workflow was unpublished after the run. No mail was sent, no
credential was created, and no secret was printed or committed.

## Limitations

This workflow only acknowledges the upload event and starts its documented
synthetic demo simulation. It does not feed uploaded records into the
simulation, and the result is not an evaluation of those records. Configure
the n8n Header Auth credential, email credential, and variables before using
the full notification workflow described in [automation.md](automation.md).
The n8n container remains available locally with the test workflow
unpublished.
