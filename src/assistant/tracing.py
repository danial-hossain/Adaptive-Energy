"""Small OpenTelemetry-inspired JSONL tracing, optional and local."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter
from typing import Any
import uuid


TRACE_ROOT = Path("traces")


class AgentTrace:
    def __init__(self, trace_id: str | None = None, root: Path | None = None) -> None:
        self.trace_id = trace_id or uuid.uuid4().hex
        self.root = root or TRACE_ROOT
        self.started = perf_counter()
        self.tool_names: list[str] = []
        self.path = self.root / f"{self.trace_id}.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._write("invoke_agent", {"trace_id": self.trace_id})

    def _write(self, span: str, fields: dict[str, Any]) -> None:
        record = {"trace_id": self.trace_id, "span": span, **fields}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def chat(self, chars: int) -> None:
        self._write("chat", {"chars": chars, "latency_ms": round((perf_counter() - self.started) * 1000, 3)})

    def tool(self, name: str, chars: int) -> None:
        self.tool_names.append(name)
        self._write(
            "execute_tool",
            {"tool": name, "chars": chars, "latency_ms": round((perf_counter() - self.started) * 1000, 3)},
        )

    def finish(self, status: str) -> None:
        self._write(
            "agent_finish",
            {
                "status": status,
                "latency_ms": round((perf_counter() - self.started) * 1000, 3),
                "tool_names": list(dict.fromkeys(self.tool_names)),
            },
        )
