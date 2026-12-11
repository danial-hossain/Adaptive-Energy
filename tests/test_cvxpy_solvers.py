import pytest

pytest.importorskip("cvxpy")

from src.control.cvar_mpc_solver import CVaRSolverConfig, solve_cvar_mpc_linear_program
from src.control.dro_mpc_solver import DROSolverConfig, solve_dro_mpc_linear_program
from src.control.scenario_generator import UncertaintyScenario
from src.simulation.config import load_simulation_config
from src.simulation.metrics import load_cost_config


def _scenarios():
    return [
        UncertaintyScenario(
            scenario_id=0,
            name="nominal",
            probability=0.6,
            demand_kw=(240.0, 250.0, 260.0),
            solar_generation_kw=(40.0, 50.0, 20.0),
            wind_generation_kw=(15.0, 10.0, 15.0),
            import_price=(0.12, 0.18, 0.25),
            export_price=(0.03, 0.03, 0.03),
            description="Fixed small equivalence fixture",
        ),
        UncertaintyScenario(
            scenario_id=1,
            name="stress",
            probability=0.4,
            demand_kw=(280.0, 320.0, 300.0),
            solar_generation_kw=(10.0, 5.0, 0.0),
            wind_generation_kw=(5.0, 10.0, 5.0),
            import_price=(0.15, 0.30, 0.35),
            export_price=(0.03, 0.03, 0.03),
            description="Fixed small equivalence fixture",
        ),
    ]


def test_cvxpy_cvar_lp_matches_existing_scipy_highs_solution():
    scenarios = _scenarios()
    sim = load_simulation_config()
    costs = load_cost_config()
    highs = solve_cvar_mpc_linear_program(
        initial_energy_kwh=sim.battery.capacity_kwh * 0.5,
        scenarios=scenarios,
        sim_config=sim,
        cost_config=costs,
        cvar_config=CVaRSolverConfig(alpha=0.8, risk_aversion_lambda=0.7),
    )
    cvxpy = solve_cvar_mpc_linear_program(
        initial_energy_kwh=sim.battery.capacity_kwh * 0.5,
        scenarios=scenarios,
        sim_config=sim,
        cost_config=costs,
        cvar_config=CVaRSolverConfig(alpha=0.8, risk_aversion_lambda=0.7, solver_backend="cvxpy_clarabel"),
    )
    assert highs.success and cvxpy.success
    assert cvxpy.total_objective_usd == pytest.approx(highs.total_objective_usd, abs=1e-3)
    assert cvxpy.first_requested_power_kw == pytest.approx(highs.first_requested_power_kw, abs=1e-3)
    assert cvxpy.scenario_costs_usd == pytest.approx(highs.scenario_costs_usd, abs=1e-3)


def test_cvxpy_dro_lp_matches_existing_scipy_highs_solution():
    scenarios = _scenarios()
    sim = load_simulation_config()
    costs = load_cost_config()
    highs = solve_dro_mpc_linear_program(
        initial_energy_kwh=sim.battery.capacity_kwh * 0.5,
        scenarios=scenarios,
        sim_config=sim,
        cost_config=costs,
        dro_config=DROSolverConfig(ambiguity_radius_epsilon=0.3),
    )
    cvxpy = solve_dro_mpc_linear_program(
        initial_energy_kwh=sim.battery.capacity_kwh * 0.5,
        scenarios=scenarios,
        sim_config=sim,
        cost_config=costs,
        dro_config=DROSolverConfig(ambiguity_radius_epsilon=0.3, solver_backend="cvxpy_clarabel"),
    )
    assert highs.success and cvxpy.success
    assert cvxpy.worst_case_robust_cost_usd == pytest.approx(highs.worst_case_robust_cost_usd, abs=1e-3)
    assert cvxpy.first_requested_power_kw == pytest.approx(highs.first_requested_power_kw, abs=1e-3)
    assert cvxpy.scenario_losses_usd == pytest.approx(highs.scenario_losses_usd, abs=1e-3)
