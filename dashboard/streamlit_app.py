"""Optional local Streamlit and Plotly view over the DuckDB/Parquet warehouse."""

from __future__ import annotations

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data.owid_energy import estimate_grid_import_emissions, latest_bangladesh_intensity
from src.storage.warehouse import (
    DEFAULT_WAREHOUSE_ROOT,
    cost_summary,
    register_views,
    renewable_utilisation_summary,
)


def _warehouse_root() -> Path:
    return Path(os.environ.get("ADAPTIVE_ENERGY_WAREHOUSE", DEFAULT_WAREHOUSE_ROOT))


def _table_frame(connection, name: str) -> pd.DataFrame:
    tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
    if name not in tables:
        return pd.DataFrame()
    return connection.execute(f'SELECT * FROM "{name}" ORDER BY timestamp_utc').df()


def main() -> None:
    st.set_page_config(page_title="Adaptive Energy Research", layout="wide")
    st.title("Adaptive Energy Research Dashboard")
    st.caption("Local DuckDB/Parquet warehouse • synthetic and public-source scope is retained")
    root = _warehouse_root()
    st.caption(f"Warehouse: `{root}`")

    costs = cost_summary(root=root)
    renewables = renewable_utilisation_summary(root=root)
    first, second, third = st.columns(3)
    first.metric(
        "Recorded net operating cost",
        "Unavailable" if costs["total_net_operating_cost"] is None
        else f'{costs["currency"]} {costs["total_net_operating_cost"]:,.2f}',
    )
    second.metric(
        "Renewable utilization",
        "Unavailable" if renewables["overall_utilisation"] is None
        else f'{renewables["overall_utilisation"]:.1%}',
    )
    third.metric("Simulation runs", len(costs["runs"]))

    connection = register_views(root=root)
    try:
        results = _table_frame(connection, "simulation_results")
        series = _table_frame(connection, "time_series")
    finally:
        connection.close()

    left, right = st.columns(2)
    with left:
        st.subheader("Cost by run")
        if costs["runs"]:
            frame = pd.DataFrame(costs["runs"])
            frame["run_label"] = frame["run_id"].astype(str).str[:8]
            st.plotly_chart(
                px.bar(frame, x="run_label", y="net_operating_cost", color="currency_code"),
                width="stretch",
            )
        else:
            st.info("No simulation cost records are available in this warehouse.")
    with right:
        st.subheader("Controller comparison")
        if not results.empty and "controller_id" in results and "net_operating_cost" in results:
            comparison = (
                results.groupby("controller_id", as_index=False)["net_operating_cost"]
                .sum()
                .sort_values("net_operating_cost")
            )
            st.plotly_chart(
                px.bar(comparison, x="controller_id", y="net_operating_cost"),
                width="stretch",
            )
        elif costs["runs"]:
            st.info("Run totals are shown at left; controller IDs are not stored in these records.")
        else:
            st.info("No controller-comparison records are available.")

    st.subheader("Forecast versus actual")
    forecast_column = next(
        (name for name in ("forecast_demand_kw", "forecast_kw") if name in series.columns),
        None,
    )
    actual_column = next(
        (name for name in ("actual_demand_kw", "actual_kw", "campus_demand_kw") if name in series.columns),
        None,
    )
    if forecast_column and actual_column and "timestamp_utc" in series:
        st.plotly_chart(
            px.line(series, x="timestamp_utc", y=[forecast_column, actual_column]),
            width="stretch",
        )
    elif forecast_column:
        st.info("Forecast rows exist, but no aligned actual-demand field is stored; no comparison is fabricated.")
    else:
        st.info("No forecast rows are available in the warehouse.")

    st.subheader("Grid-import emissions estimate")
    if not results.empty and "grid_import_energy_kwh" in results:
        import_kwh = float(results["grid_import_energy_kwh"].fillna(0).sum())
        factor = latest_bangladesh_intensity()
        estimate = estimate_grid_import_emissions(import_kwh, factor=factor)
        st.metric(
            "Estimated grid-import emissions",
            f'{estimate["estimated_emissions_kg_co2e"]:.2f} kg CO2e',
        )
        st.caption(
            f'Bangladesh annual national-average factor: {factor["year"]}; '
            "not real-time or site-specific."
        )
    else:
        st.info("No grid-import energy is available for an emissions estimate.")

    st.subheader("Data and provenance")
    if results.empty and series.empty:
        st.info("No Parquet partitions were found. Run the documented pipeline to populate a new warehouse.")
    else:
        provenance_columns = [
            column for column in (
                "run_id", "timestamp_utc", "synthetic", "source",
                "forecast_issue_time_utc", "forecast_model", "currency_code",
            )
            if column in (results.columns if not results.empty else series.columns)
        ]
        st.dataframe(
            results[provenance_columns].head(100)
            if not results.empty and provenance_columns
            else series.head(100),
            width="stretch",
        )


if __name__ == "__main__":
    main()
