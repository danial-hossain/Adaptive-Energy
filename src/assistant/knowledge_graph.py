"""Small project knowledge graph and graph-neighborhood retrieval."""

from __future__ import annotations

import re
from typing import Iterable

try:
    import networkx as nx
except ImportError:  # pragma: no cover - optional dependency
    nx = None


ENTITIES = {
    "GNN-Transformer": {"type": "model", "source": "src/forecasting/models"},
    "CVaR-MPC": {"type": "controller", "source": "src/control/cvar_mpc_solver.py"},
    "DRO-MPC": {"type": "controller", "source": "src/control/dro_mpc_solver.py"},
    "adaptive-selector": {"type": "controller", "source": "src/control/adaptive_policy_selector.py"},
    "NOAA": {"type": "dataset", "source": "src/data/noaa.py"},
    "NSRDB": {"type": "dataset", "source": "src/data/nrel.py"},
    "NLR": {"type": "organization", "source": "src/data/nrel.py"},
    "OWID": {"type": "dataset", "source": "src/data/owid_energy.py"},
    "OPSD": {"type": "dataset", "source": "src/data/opsd.py"},
    "Prefect": {"type": "tool", "source": "flows/energy_pipeline.py"},
    "MCP": {"type": "tool", "source": "src/assistant/mcp_server.py"},
    "Gemini": {"type": "model", "source": "src/assistant/gemini_service.py"},
    "Guardrails": {"type": "risk-control", "source": "src/assistant/rails.py"},
}

RELATIONS = (
    ("GNN-Transformer", "forecast", "CVaR-MPC"),
    ("GNN-Transformer", "forecast", "DRO-MPC"),
    ("adaptive-selector", "routes", "CVaR-MPC"),
    ("adaptive-selector", "routes", "DRO-MPC"),
    ("NOAA", "supports", "GNN-Transformer"),
    ("NLR", "provides", "NSRDB"),
    ("NSRDB", "supports", "GNN-Transformer"),
    ("OPSD", "supports", "GNN-Transformer"),
    ("OWID", "estimates_emissions_for", "CVaR-MPC"),
    ("OWID", "estimates_emissions_for", "DRO-MPC"),
    ("Prefect", "orchestrates", "GNN-Transformer"),
    ("MCP", "exposes", "CVaR-MPC"),
    ("MCP", "exposes", "DRO-MPC"),
    ("MCP", "exposes", "adaptive-selector"),
    ("Gemini", "uses", "MCP"),
    ("Guardrails", "protects", "Gemini"),
)


def build_project_graph():
    if nx is None:
        raise ImportError("networkx is required for project knowledge graph retrieval.")
    graph = nx.DiGraph()
    for name, metadata in ENTITIES.items():
        graph.add_node(name, **metadata)
    for source, relation, target in RELATIONS:
        graph.add_edge(source, target, relation=relation)
    return graph


def search_knowledge_graph(query: str, hops: int = 2, limit: int = 6) -> dict:
    if not isinstance(query, str) or not query.strip():
        return {"status": "invalid_argument", "error": "query must be nonempty text."}
    if isinstance(hops, bool) or not isinstance(hops, int) or not 1 <= hops <= 3:
        return {"status": "invalid_argument", "error": "hops must be from 1 to 3."}
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
        return {"status": "invalid_argument", "error": "limit must be from 1 to 20."}
    graph = build_project_graph()
    terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    aliases = {name.lower(): name for name in graph.nodes}
    seeds = [aliases[term] for term in terms if term in aliases]
    if not seeds:
        seeds = [
            name
            for name in graph.nodes
            if any(term in name.lower() or term in str(graph.nodes[name].get("type", "")).lower() for term in terms)
        ]
    expanded = set(seeds)
    neighbors = set()
    for seed in seeds:
        for _, target in graph.edges(seed):
            neighbors.add(target)
            for neighbor in graph.successors(target):
                neighbors.add(neighbor)
    for seed in seeds:
        for source, _, in graph.in_edges(seed):
            neighbors.add(source)
    neighbors.update(seeds)
    if not seeds:
        neighbors.update(list(graph.nodes)[:limit])

    matches = []
    for name in sorted(neighbors):
        relations = []
        for source, target, data in graph.edges(data=True):
            if source == name or target == name:
                relations.append({"source": source, "relation": data["relation"], "target": target})
        matches.append({"entity": name, "metadata": graph.nodes[name], "relations": relations[:10]})
        if len(matches) >= limit:
            break
    return {
        "status": "success",
        "data": {"query": query, "hops": hops, "matches": matches},
        "source": "networkx project knowledge graph",
        "synthetic": False,
    }
