"""Evaluation helpers for reproducible simulation experiments."""

from importlib import import_module


_EXPORTS = {
    "BaselineComparisonError": "src.evaluation.baseline_comparison",
    "compare_baseline_experiment": "src.evaluation.baseline_comparison",
    "cost_improvement": "src.evaluation.baseline_comparison",
    "apply_baseline_scenario": "src.evaluation.baseline_scenarios",
    "available_scenarios": "src.evaluation.baseline_scenarios",
    "plot_baseline_experiment": "src.evaluation.baseline_visualization",
    "run_baseline_experiments": "src.evaluation.baseline_runner",
    "run_baseline_scenarios": "src.evaluation.baseline_scenarios",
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
