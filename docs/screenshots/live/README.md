# Live Render screenshots

Captured **12 Dec 2026** from [https://adaptive-energy-brain-aeb.onrender.com](https://adaptive-energy-brain-aeb.onrender.com) using Chromium at **1440x900**, device scale factor **1**, and color scheme **dark**. The branded and route loaders were checked absent, a visible main heading and chart/card panel were required, network idle was awaited for up to 20 seconds, and screenshots settled for at least 1.5 seconds. The `/adaptive` route returned an HTTP 500 from its meta-selector API; its rendered timeline and cards were captured after content settled, and the failure is recorded below.

| Page | Screenshot | Console/network check |
|---|---|---|
| Dashboard (`/`) | `dashboard_1440.png` | 0 console errors, 0 failed requests |
| Energy use (`/energy`) | `energy_1440.png` | 0 console errors, 0 failed requests |
| My Energy Data (`/data`) | `data_1440.png` | 0 console errors, 0 failed requests |
| Forecast (`/forecasting`) | `forecasting_1440.png` | 0 console errors, 0 failed requests |
| Battery storage (`/battery`) | `battery_1440.png` | 0 console errors, 0 failed requests |
| Smart control (`/adaptive`) | `adaptive_1440.png` | 1 console error, 1 failed request (`GET /api/meta-selector/results` returned HTTP 500); network idle not reached within 20 s |
| Compare strategies (`/comparison`) | `comparison_1440.png` | 0 console errors, 0 failed requests |
| Risk (`/risk`) | `risk_1440.png` | 0 console errors, 0 failed requests |
| AI Agent (`/assistant`) | `assistant_1440.png` | 0 console errors, 0 failed requests |
| Study & methods (`/research`) | `research_1440.png` | 0 console errors, 0 failed requests |
| Docs (`/docs`) | `docs_1440.png` | 0 console errors, 0 failed requests |
| About (`/about`) | `about_1440.png` | 0 console errors, 0 failed requests |
| AI Agent answer (`/assistant`) | `live-agent-answer.png` | 0 console errors, 0 failed requests; 1 agent tool card (partial) |

`contact_sheet.png` shows the 12 route captures plus the agent-answer state. `route_check.json` stores headings, theme/background checks, HTTP statuses, console errors, and failed requests. The AI Agent answer was captured after asking "What is the battery status right now?"; the tool returned a partial status because no live battery telemetry is configured. No Approve action was clicked.
