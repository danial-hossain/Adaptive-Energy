#!/usr/bin/env bash
set -euo pipefail

port="${1:-8000}"
if [[ ! "$port" =~ ^[0-9]+$ ]] || (( port < 1 || port > 65535 )); then
  echo "Usage: DEMO_MODE=true $0 <port> --confirm-public-exposure" >&2
  exit 2
fi
if [[ "${2:-}" != "--confirm-public-exposure" ]]; then
  echo "This demo tunnel exposes the local API publicly. Review docs/tunnel.md and pass --confirm-public-exposure." >&2
  exit 2
fi
if [[ "${DEMO_MODE:-}" != "true" ]]; then
  echo "Set DEMO_MODE=true before opening a demo tunnel." >&2
  exit 2
fi

target="http://127.0.0.1:${port}"
echo "Exposing ${target} publicly. API routes, demo data, and any enabled assistant provider are reachable."
echo "Do not expose real user datasets, API credentials, or production services."
echo "Press Ctrl+C to stop the tunnel."

if command -v cloudflared >/dev/null 2>&1; then
  exec cloudflared tunnel --url "$target"
elif command -v ngrok >/dev/null 2>&1; then
  exec ngrok http "$port"
else
  echo "Neither cloudflared nor ngrok is installed. This script never downloads tunnel software." >&2
  exit 1
fi
