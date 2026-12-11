import pytest

from src.data.opsd import OPSDError, load_opsd
from src.dashboard.api import DatasetError, _opsd_dashboard_data


def test_dashboard_opsd_payload_uses_selected_country_data_and_labels_fixture(monkeypatch):
    fixture = load_opsd(allow_synthetic_fixture=True)
    monkeypatch.setattr("src.data.opsd.load_opsd", lambda country: fixture)

    payload = _opsd_dashboard_data()

    assert payload["meta"]["id"] == "opsd-DE"
    assert payload["meta"]["synthetic"] is True
    assert payload["meta"]["local_timezone"] == "Europe/Berlin"
    assert payload["meta"]["origin"] == "synthetic_fixture"
    assert "Synthetic" in payload["meta"]["name"]
    assert len(payload["analysis"]["records"]) == 720
    assert payload["analysis"]["records"][0]["demand_kw"] == pytest.approx(
        fixture["data"].iloc[0]["demand_mw"] * 1000
    )
    assert payload["analysis"]["provenance"]["synthetic"] is True


def test_dashboard_reports_missing_opsd_cache_without_substituting_data(monkeypatch):
    def missing_source(_country):
        raise OPSDError("OPSD cache is missing.")

    monkeypatch.setattr("src.data.opsd.load_opsd", missing_source)

    with pytest.raises(DatasetError, match="cache is missing") as error:
        _opsd_dashboard_data()

    assert error.value.status == 503
