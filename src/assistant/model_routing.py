"""Deterministic small-model routing for short and tool-planning questions."""

from __future__ import annotations

import re

TOOL_TERMS = (
    "compare",
    "plan",
    "simulation",
    "forecast",
    "risk",
    "battery schedule",
    "controller",
)


def route_question(question: str, default_provider: str = "ollama") -> str:
    if not isinstance(question, str) or not question.strip():
        return default_provider
    lower = question.lower()
    if len(question) <= 80 and not any(term in lower for term in TOOL_TERMS):
        return "ollama"
    return "gemini" if default_provider == "gemini" else "ollama"
