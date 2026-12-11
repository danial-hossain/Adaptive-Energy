"""Deterministic rolling-summary memory for the conversational agent."""

from __future__ import annotations

import os
from typing import Iterable, Mapping


def _turn_text(turn: Mapping[str, object]) -> str:
    role = str(turn.get("role", "unknown")).strip() or "unknown"
    content = str(turn.get("content", turn.get("text", ""))).strip()
    return f"{role}: {content}"


def rolling_summary(
    history: Iterable[Mapping[str, object]] | None,
    *,
    keep_last: int | None = None,
    trigger_chars: int | None = None,
) -> dict:
    """Summarize older turns while retaining the last N verbatim."""
    if keep_last is None:
        keep_last = int(os.environ.get("AGENT_MEMORY_KEEP_LAST", "6"))
    if trigger_chars is None:
        trigger_chars = int(os.environ.get("AGENT_MEMORY_TRIGGER_CHARS", "4000"))
    if isinstance(keep_last, bool) or not isinstance(keep_last, int) or keep_last < 0:
        raise ValueError("keep_last must be a nonnegative integer.")
    if isinstance(trigger_chars, bool) or not isinstance(trigger_chars, int) or trigger_chars < 1:
        raise ValueError("trigger_chars must be a positive integer.")

    turns = list(history or [])
    for turn in turns:
        if not isinstance(turn, Mapping):
            raise ValueError("history must contain mapping turns.")
    plain = [_turn_text(turn) for turn in turns]
    before_chars = sum(len(text) for text in plain)
    if before_chars <= trigger_chars:
        return {
            "summary": "",
            "verbatim_turns": turns,
            "before_chars": before_chars,
            "after_chars": before_chars,
            "summarized_turn_count": 0,
        }
    split = max(0, len(turns) - keep_last)
    old = turns[:split]
    recent = turns[split:]
    sentences = []
    for turn in old:
        text = _turn_text(turn)
        text = " ".join(text.split())
        if len(text) > 320:
            text = text[:317].rstrip() + "..."
        sentences.append(text)
    summary = "Earlier conversation: " + " | ".join(sentences)
    recent_text = "\n".join(_turn_text(turn) for turn in recent)
    after_chars = len(summary) + len(recent_text)
    return {
        "summary": summary,
        "verbatim_turns": recent,
        "before_chars": before_chars,
        "after_chars": after_chars,
        "summarized_turn_count": len(old),
    }
