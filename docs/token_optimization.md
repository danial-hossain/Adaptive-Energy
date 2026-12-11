# Token optimization

The agent and assistant use bounded context representation to prevent
unbounded conversation growth.

## Implemented controls

- Sliding-window trimming: assistant history is limited to the most recent six
  turns before provider calls.
- Rolling summaries: when a conversation exceeds
  `AGENT_MEMORY_TRIGGER_CHARS=4000`, `src/assistant/memory.py` summarizes older
  turns deterministically and retains the last
  `AGENT_MEMORY_KEEP_LAST=6` verbatim. It does not call an external summarizer.
- Structured JSON outputs: MCP tool calls return the bounded
  `{"status","data","source","synthetic"}` envelope and agent responses retain
  short tool results.
- Semantic deduplication: RAG ingestion skips passages with cosine similarity
  greater than `0.95`.
- MCP document search: `search_project_docs(query, top_k)` uses ChromaDB hybrid
  retrieval when available and deterministic local Markdown/BM25 fallback.

## Measured deterministic memory reduction

The test fixture used 20 synthetic long user turns plus one assistant turn.
Before rolling, it contained **9,978 characters**. With 4-turn retention and
the 500-character test trigger, 17 older turns were represented by a 5,416-character
deterministic summary plus recent-turn text. The implementation reported
**7,052 characters after**, a **29.32% reduction**.

This measurement is synthetic test data, not live user traffic. It verifies
the deterministic memory function rather than an external model token count.

## Live provider result

The local Ollama executable was resolved at
`C:\Users\dania\AppData\Local\Programs\Ollama\ollama.exe`.
`ollama list` showed `qwen2.5:3b` installed. `llama3.2:3b` was not installed,
so no download or pull was performed and the llama live check was not available.
