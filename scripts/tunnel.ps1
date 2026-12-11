param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000,
    [switch]$ConfirmPublicExposure
)

$ErrorActionPreference = 'Stop'
if (-not $ConfirmPublicExposure) {
    throw 'This demo tunnel exposes the local API publicly. Re-run with -ConfirmPublicExposure only after reviewing docs/tunnel.md.'
}
if ($env:DEMO_MODE -ne 'true') {
    throw 'Set DEMO_MODE=true in the environment before opening a demo tunnel.'
}

$target = "http://127.0.0.1:$Port"
Write-Warning "Exposing $target publicly. API routes, demo data, and any enabled assistant provider are reachable through the tunnel."
Write-Host 'Do not expose real user datasets, API credentials, or production services.'
Write-Host 'Press Ctrl+C to stop the tunnel.'

$cloudflared = Get-Command cloudflared -ErrorAction SilentlyContinue
if ($cloudflared) {
    & $cloudflared.Source tunnel --url $target
    exit $LASTEXITCODE
}

$ngrok = Get-Command ngrok -ErrorAction SilentlyContinue
if ($ngrok) {
    & $ngrok.Source http $Port
    exit $LASTEXITCODE
}

throw 'Neither cloudflared nor ngrok is installed. Install one manually; this script never downloads tunnel software.'
