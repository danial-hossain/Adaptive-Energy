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
already-installed `ngrok`. They never install or download tunnel software. The
tunnel process stays in the foreground; press **Ctrl+C** in that terminal to
stop it. A public tunnel URL is temporary and should not be shared with
untrusted users.
