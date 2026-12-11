# PydanticAI energy agent

The agent is an optional interface layered over the existing dashboard API and
MCP server. Ollama uses the OpenAI-compatible loopback endpoint at
`http://127.0.0.1:11434/v1`; Gemini uses the configured Google Gen AI model.
Provider credentials stay on the backend.

```mermaid
flowchart LR
    UI[AI Assistant page] -->|POST /api/agent/chat| API[Dashboard API]
    UI -->|POST /api/agent/approve| API
    API --> Agent[PydanticAI agent]
    Agent -->|Ollama OpenAI-compatible API or Gemini| Model[Selected model]
    Agent -->|stdio locally / in-memory on Render| MCP[MCP server]
    MCP --> Tools[Existing data tools and simulator]
    Agent -->|run_simulation request| Gate[Pending approval store]
    Gate -->|approve only| Tools
    Gate -->|reject or expire| Stop[No simulation executed]
```

`POST /api/agent/chat` accepts `message`, optional `provider` (`ollama` or
`gemini`), and optional `model`. A request is limited to 4,000 characters, 8
MCP tool calls, and a 90-second overall run timeout. The response includes the
answer, provider/model, sources, and a short result for each tool call.

`run_simulation` never executes during the agent's initial run. The server
creates a pending action and returns an `action_id`; a user must submit that id
to `POST /api/agent/approve` with `decision` set to `approve` or `reject`.
Pending actions expire after 15 minutes, are consumed once, and are held in
process memory. Approval executes the already validated, allow-listed
simulation through the MCP server; it does not grant access to arbitrary
controllers or data. After a successful run the selected model explains the
saved result.

`AGENT_MCP_TRANSPORT` selects `stdio` (the local default) or `memory`. The
Render profile uses `memory`, reusing the existing in-process MCP server and a
long-lived client session without starting a second Python process. The local
stdio mode invokes the existing MCP server as a subprocess. The server and all
PydanticAI models can be tested locally with `TestModel` and
`FunctionModel`; tests do not contact Ollama, Gemini, or the internet. Install
the optional pinned dependencies with:

```powershell
python -m pip install -r requirements-assistant.txt
```

The approval queue is intentionally in-memory: pending actions are lost on
server restart and are not shared across multiple server workers. Configure a
shared, authenticated persistence layer before using multiple workers or
exposing approval endpoints publicly.
