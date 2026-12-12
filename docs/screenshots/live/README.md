# Live Render screenshots

Captured **12 Dec 2026** from [https://adaptive-energy-brain-aeb.onrender.com](https://adaptive-energy-brain-aeb.onrender.com) using Chromium at **1440x900**, device scale factor **1**, and color scheme **dark**. The capture waited for network idle, the branded and route loaders to disappear, a visible heading and rendered page content, and a 1.5-second settle. Every route returned HTTP 200; all 12 route pages and the AI Agent answer had **0 console errors and 0 failed requests**. `route_check.json` contains the per-page browser, HTTP, theme, background, and rendering checks.

| Page | Screenshot | Console/network check |
|---|---|---|
| Dashboard (`/`) | `dashboard_1440.png` | 0 console errors, 0 failed requests |
| Energy use (`/energy`) | `energy_1440.png` | 0 console errors, 0 failed requests; 4 charts |
| My Energy Data (`/data`) | `data_1440.png` | 0 console errors, 0 failed requests |
| Forecast (`/forecasting`) | `forecasting_1440.png` | 0 console errors, 0 failed requests |
| Battery storage (`/battery`) | `battery_1440.png` | 0 console errors, 0 failed requests; 2 charts |
| Smart control (`/adaptive`) | `adaptive_1440.png` | 0 console errors, 0 failed requests |
| Compare strategies (`/comparison`) | `comparison_1440.png` | 0 console errors, 0 failed requests |
| Risk (`/risk`) | `risk_1440.png` | 0 console errors, 0 failed requests |
| AI Agent (`/assistant`) | `assistant_1440.png` | 0 console errors, 0 failed requests |
| Study & methods (`/research`) | `research_1440.png` | 0 console errors, 0 failed requests |
| Docs (`/docs`) | `docs_1440.png` | 0 console errors, 0 failed requests |
| About (`/about`) | `about_1440.png` | 0 console errors, 0 failed requests |
| AI Agent answer (`/assistant`) | `live-agent-answer.png` | 0 console errors, 0 failed requests; 1 partial tool card |
| Overview story (`/overview?autoplay=1`) | `overview_1440.png` | HTTP 200; 0 console/page errors, 0 failed requests, 0 non-GET requests; chapter 1 with one canvas |
| Dashboard Demo tour (`/`) | `tour_dashboard_1440.png` | 0 console errors, 0 page errors, 0 failed requests; step 1 of 5 |

Energy use and Battery storage use the app-provided `energy-example.csv` with three **synthetic** records to demonstrate measured-value charts. This sample is not campus data, and the application's default no-source onboarding behavior was not changed. The AI Agent answer follows the question, “What is the battery status right now?”; it reports partial status because no live battery telemetry is configured. No Approve action was clicked. `contact_sheet.png` shows the 12 route captures plus the answer state.

The Overview autoplay and Dashboard Demo tour captures were taken after the new
build was served by Render, at 1440x900, device scale factor 1, and dark color
scheme. Both routes returned HTTP 200 and were visually checked for the
rendered dusk scene, absence of the loader, and expected page content. The
Overview check made no non-GET requests; the tour screenshot shows the first
step and does not change settings or submit an assistant query.
