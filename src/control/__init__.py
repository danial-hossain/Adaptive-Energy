"""Model predictive control optimization and dispatch package."""

from importlib import import_module


_EXPORTS = {
    "CausalHistoricalRecord": "src.control.seasonal_persistence_mpc",
    "GNNMPCStepDiagnostic": "src.control.gnn_transformer_mpc",
    "GNNTransformerMPCController": "src.control.gnn_transformer_mpc",
    "MPCInputProfile": "src.control.mpc_solver",
    "MPCSolverConfig": "src.control.mpc_solver",
    "MPCSolverDiagnostics": "src.control.mpc_solver",
    "MPCSolverResult": "src.control.mpc_solver",
    "OracleMPCController": "src.control.oracle_mpc",
    "OracleStepDiagnostic": "src.control.oracle_mpc",
    "SeasonalPersistenceMPCController": "src.control.seasonal_persistence_mpc",
    "SeasonalPersistenceStepDiagnostic": "src.control.seasonal_persistence_mpc",
    "get_scheduled_tariff": "src.control.seasonal_persistence_mpc",
    "load_mpc_config": "src.control.mpc_solver",
    "solve_mpc_linear_program": "src.control.mpc_solver",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(module_name), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
