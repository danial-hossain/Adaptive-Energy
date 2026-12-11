import ast
from pathlib import Path


def test_streamlit_dashboard_keeps_optional_frontend_out_of_hosted_profile():
    root = Path(__file__).resolve().parents[1]
    source = (root / "dashboard" / "streamlit_app.py").read_text(encoding="utf-8")
    ast.parse(source)
    optional = (root / "requirements-streamlit-dashboard.txt").read_text(encoding="utf-8")
    hosted = (root / "requirements-render.txt").read_text(encoding="utf-8")

    assert "streamlit==" in optional and "plotly==" in optional
    assert "streamlit" not in hosted.lower()
    assert "plotly" not in hosted.lower()
