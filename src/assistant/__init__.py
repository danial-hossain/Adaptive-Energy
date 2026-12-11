"""Assistant package for Adaptive Energy Brain."""

from importlib import import_module

_EXPORTS = {
    "GEMINI_SERVICE": ("gemini_service", "GEMINI_SERVICE"),
    "GeminiService": ("gemini_service", "GeminiService"),
    "RAG_PIPELINE": ("rag", "RAG_PIPELINE"),
    "ProjectRAGPipeline": ("rag", "ProjectRAGPipeline"),
    "ASSISTANT_ORCHESTRATOR": ("orchestrator", "ASSISTANT_ORCHESTRATOR"),
    "AssistantOrchestrator": ("orchestrator", "AssistantOrchestrator"),
    "list_registered_tools": ("mcp_server", "list_registered_tools"),
    "execute_tool": ("mcp_server", "execute_tool"),
    "READ_ONLY_TOOLS": ("mcp_server", "READ_ONLY_TOOLS"),
}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attribute_name = _EXPORTS[name]
    value = getattr(import_module(f"{__name__}.{module_name}"), attribute_name)
    globals()[name] = value
    return value
