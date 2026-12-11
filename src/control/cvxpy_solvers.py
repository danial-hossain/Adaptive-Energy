"""Optional CVXPY backend for the existing HiGHS linear-program matrices."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class LinearProgramResult:
    success: bool
    status: int
    message: str
    nit: int
    x: np.ndarray | None
    fun: float | None


def solve_linear_program_cvxpy(
    *,
    c: np.ndarray,
    a_eq: np.ndarray | None = None,
    b_eq: np.ndarray | None = None,
    a_ub: np.ndarray | None = None,
    b_ub: np.ndarray | None = None,
    bounds: Sequence[tuple[float | None, float | None]],
    solver: str = "CLARABEL",
) -> LinearProgramResult:
    """Solve the same dense LP contract used by scipy.optimize.linprog."""
    try:
        import cvxpy as cp
    except ImportError as exc:
        raise ImportError(
            "The CVXPY backend is optional; install requirements-optimization.txt."
        ) from exc

    objective = np.asarray(c, dtype=np.float64)
    if objective.ndim != 1 or not objective.size or not np.isfinite(objective).all():
        raise ValueError("c must be a nonempty finite vector.")
    if len(bounds) != objective.size:
        raise ValueError("bounds must contain one pair per decision variable.")
    variable = cp.Variable(objective.size)
    constraints = []
    if a_eq is not None:
        matrix = np.asarray(a_eq, dtype=np.float64)
        vector = np.asarray(b_eq, dtype=np.float64)
        if matrix.ndim != 2 or matrix.shape[1] != objective.size or vector.shape != (matrix.shape[0],):
            raise ValueError("A_eq and b_eq dimensions do not match the objective.")
        if not np.isfinite(matrix).all() or not np.isfinite(vector).all():
            raise ValueError("Equality constraints must be finite.")
        constraints.append(matrix @ variable == vector)
    elif b_eq is not None:
        raise ValueError("b_eq cannot be provided without A_eq.")
    if a_ub is not None:
        matrix = np.asarray(a_ub, dtype=np.float64)
        vector = np.asarray(b_ub, dtype=np.float64)
        if matrix.ndim != 2 or matrix.shape[1] != objective.size or vector.shape != (matrix.shape[0],):
            raise ValueError("A_ub and b_ub dimensions do not match the objective.")
        if not np.isfinite(matrix).all() or not np.isfinite(vector).all():
            raise ValueError("Inequality constraints must be finite.")
        constraints.append(matrix @ variable <= vector)
    elif b_ub is not None:
        raise ValueError("b_ub cannot be provided without A_ub.")
    lower = []
    upper = []
    for index, pair in enumerate(bounds):
        if not isinstance(pair, tuple) or len(pair) != 2:
            raise ValueError("Each variable bound must be a (lower, upper) pair.")
        lo, hi = pair
        if lo is not None:
            lo = float(lo)
            if not math.isfinite(lo):
                raise ValueError("Finite lower bounds are required when provided.")
            lower.append((index, lo))
        if hi is not None:
            hi = float(hi)
            if not math.isfinite(hi):
                raise ValueError("Finite upper bounds are required when provided.")
            upper.append((index, hi))
        if lo is not None and hi is not None and lo > hi:
            raise ValueError("Variable lower bounds cannot exceed upper bounds.")
    if lower:
        constraints.append(variable[[index for index, _ in lower]] >= np.asarray([value for _, value in lower]))
    if upper:
        constraints.append(variable[[index for index, _ in upper]] <= np.asarray([value for _, value in upper]))
    problem = cp.Problem(cp.Minimize(objective @ variable), constraints)
    problem.solve(solver=solver, verbose=False)
    status_by_name = {
        cp.OPTIMAL: 0,
        cp.OPTIMAL_INACCURATE: 1,
        cp.INFEASIBLE: 2,
        cp.INFEASIBLE_INACCURATE: 2,
        cp.UNBOUNDED: 3,
        cp.UNBOUNDED_INACCURATE: 3,
    }
    status = status_by_name.get(problem.status, 4)
    value = None if variable.value is None else np.asarray(variable.value, dtype=np.float64).reshape(-1)
    if value is not None and (value.shape != objective.shape or not np.isfinite(value).all()):
        raise RuntimeError("CVXPY returned a non-finite or incorrectly shaped solution.")
    objective_value = None if problem.value is None else float(problem.value)
    if objective_value is not None and not math.isfinite(objective_value):
        raise RuntimeError("CVXPY returned a non-finite objective.")
    return LinearProgramResult(
        success=status in (0, 1) and value is not None,
        status=status,
        message=str(problem.status),
        nit=int(problem.solver_stats.num_iters or 0),
        x=value,
        fun=objective_value,
    )
