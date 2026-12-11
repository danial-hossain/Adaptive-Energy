# Part 3 methods status

## CVXPY backend

CVaR-MPC and DRO-MPC can opt into the optional `cvxpy_clarabel` backend. It
solves the existing SciPy LP matrices; `scipy_highs` remains the default.
`requirements-optimization.txt` pins CVXPY 1.6.5 and Clarabel 0.10.0 and is not
part of the Render profile. Equivalence tests cover both the CVaR and DRO
formulations, including DRO's secondary adversarial LP.

Verified with:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_cvxpy_solvers.py -q -p no:cacheprovider
```

Result: **2 passed**. The CVXPY implementation is optional and has not been
used for a published or live-control result.

## PyTorch Geometric

`src/forecasting/models/pyg_encoder.py` provides an optional GCNConv encoder
with the existing `[batch, lookback, nodes, hidden]` output contract.
`requirements-pyg.txt` pins torch-geometric 2.6.1 and is not installed by the
hosted profile. Shape and gradient check:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_pyg_encoder.py -q -p no:cacheprovider
```

Result: **1 passed**. No comparative PyG forecasting training result is
claimed.

## Hugging Face PatchTST baseline

`src/forecasting/hf_baseline.py` and
`scripts/run_hf_forecasting_baseline.py` implement a CPU-only optional
random-initialized PatchTST experiment. The script generates a 90-day
project-style scenario labelled `SYNTHETIC_SCENARIO_NOT_MEASURED`, uses a
chronological 70/15/15 split, fits standardization on training values only,
creates windows separately within each partition, selects by validation loss,
and evaluates the test partition once.

Verified command:

```powershell
.\.venv\Scripts\python.exe scripts/run_hf_forecasting_baseline.py
```

Observed result: selected epoch **3**; 62 train, 12 validation, and 12 test
windows. PatchTST test MAE/RMSE were **97.26/122.39 kW**; seasonal-persistence
MAE/RMSE were **39.98/63.23 kW**. These are synthetic-only results from one
small run, not evidence that PatchTST improves forecasting.

## Stable-Baselines3

The PPO implementation uses Stable-Baselines3 in `src/rl/training.py`;
`src/evaluation/controller_registry.py` lazily loads the frozen PPO controller.
The optional training manifest pins `stable-baselines3==2.7.1` in
`requirements-rl-training.txt`. No new PPO result is claimed in this phase.

## Meta-policy selector

**Partial / not implemented.** The current repository's
`src/control/adaptive_policy_selector.py` is a rule-based selector and its
configuration labels meta-learning as future work. This phase did not add a
meta-dataset, trained selector, Smart Control integration, MCP tool, or a
held-out episode evaluation. The local checkout lacks the split and model
artifacts needed to reproduce the published multi-controller comparisons;
no numbers are inferred from those absent artifacts.
