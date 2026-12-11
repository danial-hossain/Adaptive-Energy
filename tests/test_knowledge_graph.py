from src.assistant.knowledge_graph import build_project_graph, search_knowledge_graph
from src.assistant.model_routing import route_question


def test_project_graph_builds_entities_and_relations():
    graph = build_project_graph()
    assert graph.number_of_nodes() >= 10
    assert graph.has_edge("MCP", "CVaR-MPC")
    assert graph.has_edge("OWID", "CVaR-MPC")


def test_knowledge_graph_multihop_answer():
    result = search_knowledge_graph("How does OWID emissions evidence relate to CVaR-MPC?")
    assert result["status"] == "success"
    names = {match["entity"] for match in result["data"]["matches"]}
    assert "OWID" in names
    assert "CVaR-MPC" in names


def test_simple_and_tool_questions_route_differently():
    assert route_question("What is SOC?", "gemini") == "ollama"
    assert route_question("Compare GNN-MPC, CVaR-MPC and DRO-MPC", "gemini") == "gemini"
