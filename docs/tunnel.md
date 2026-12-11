# Demo tunnel safety

The tunnel scripts expose the local API on port `8000` to a public tunnel
provider. This includes allowlisted API routes, synthetic study results, and
any assistant provider configured in the backend. Do not tunnel a production
service or a session containing real/private uploaded data.

Start the dashboard API locally first, then explicitly enable demo mode and
confirm public exposure:

```powershell
$env:DEMO_MODE = 'true'
.\scripts\tunnel.ps1 -Port 8000 -ConfirmPublicExposure
```

```bash
DEMO_MODE=true bash scripts/tunnel.sh 8000 --confirm-public-exposure
```

The scripts use an already-installed `cloudflared`, falling back to an
already-installed `ngrok`. They do not install or download tunnel software
automatically. The
tunnel process stays in the foreground; press **Ctrl+C** in that terminal to
stop it. A public tunnel URL is temporary and should not be shared with
untrusted users.

## Verified short-lived health check

On 2026-12-11, `cloudflared` 2026.12.0 was installed with the explicitly
requested Windows package manager and `scripts/tunnel.ps1` exposed the local
FastAPI process on loopback port 8001 after the explicit public-exposure
confirmation. A fresh process-only `N8N_WEBHOOK_SECRET` was set; Gemini and
NREL key variables were blank, no `.env` values were loaded, and no real or
uploaded data was used. The first public health request occurred before DNS
propagation; a retry returned HTTP 200 from `/health`. The temporary public
hostname is intentionally not recorded. The cloudflared and FastAPI processes
were stopped immediately afterward. This was a health-only smoke check, not a
security assessment; while the tunnel was up, all FastAPI routes were
reachable as the warning above states.
