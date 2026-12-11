from src.assistant import mcp_server
from src.dashboard import api
from src.forecasting import baselines


def test_forecast_metrics_endpoint_uses_verified_test_results_and_saved_tree_ranking(
    monkeypatch,
):
    verified = mcp_server.get_forecast_metrics()
    tree = {
        "synthetic": True,
        "selection_partition": "validation",
        "test_used_for_selection": False,
        "ranking_metric": "test_rmse_kw",
        "ranking": [{"model": "random_forest", "rank": 1}],
        "models": {
            "random_forest": {
                "selected_parameters": {"n_estimators": 16},
                "validation_metrics": {"rmse_kw": 1.0},
                "test_metrics": {"rmse_kw": 2.0},
            },
        },
    }
    monkeypatch.setattr(
        baselines, "load_tree_baseline_results", lambda path: tree
    )
    handler = api.APIRequestHandler.__new__(api.APIRequestHandler)
    responses = []
    handler.send_json = responses.append

    handler.handle_forecast_metrics()

    response = responses[0]
    assert response["held_out_test_performance"] == verified["aggregate_metrics_kw"]
    assert response["tree_baselines"]["ranking"] == tree["ranking"]
    assert response["tree_baselines"]["synthetic"] is True
    assert "validation_performance" not in response
    assert "synthetic results must not be compared" in response["tree_baseline_note"]
