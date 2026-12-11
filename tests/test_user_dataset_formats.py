import json

import pytest

from src.data.user_datasets import DatasetError, DatasetStore, parse_dataset


JSON_RECORDS = [
    {"timestamp": "2026-01-01T00:00:00Z", "load": 10, "solar": 2},
    {"timestamp": "2026-01-01T01:00:00Z", "load": 12, "solar": 3},
]


def xlsx_bytes():
    openpyxl = pytest.importorskip("openpyxl")
    from io import BytesIO

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["timestamp", "load", "solar"])
    for record in JSON_RECORDS:
        sheet.append(list(record.values()))
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


@pytest.mark.parametrize(
    "filename,raw",
    [
        ("energy.JSON", json.dumps(JSON_RECORDS).encode()),
        ("energy.json", json.dumps({"records": JSON_RECORDS}).encode()),
    ],
)
def test_json_upload_records(filename, raw):
    columns, rows = parse_dataset(raw, filename)
    assert columns == ["timestamp", "load", "solar"]
    assert len(rows) == 2
    assert rows[0]["load"] == "10"


def test_xlsx_upload_and_store_preserves_original_format(tmp_path):
    raw = xlsx_bytes()
    columns, rows = parse_dataset(raw, "energy.XLSX")
    assert columns == ["timestamp", "load", "solar"]
    assert len(rows) == 2

    store = DatasetStore(tmp_path)
    metadata = store.upload(raw, "energy.XLSX")
    assert (tmp_path / metadata["id"] / "original.xlsx").read_bytes() == raw
    store.apply_mapping(metadata["id"], {
        "mapping": {
            "timestamp": {"column": "timestamp", "unit": "ISO8601"},
            "demand_kw": {"column": "load", "unit": "kW"},
            "solar_kw": {"column": "solar", "unit": "kW"},
        },
        "confirm_conversions": True,
    })
    assert store.analysis(metadata["id"])["summary"]["record_count"] == 2


@pytest.mark.parametrize(
    "filename,raw",
    [
        ("bad.xlsx", b"not a workbook"),
        ("bad.json", b'{"records":[{"a":1,"a":2}]}'),
        ("bad.json", b'{"records":[{"a":1},{"b":2}]}'),
        ("bad.json", b'{"records":[{"a":NaN}]}'),
        ("bad.json", b'{"records":[{"a":{"nested":true}}]}'),
    ],
)
def test_malformed_xlsx_and_json_are_rejected(filename, raw):
    with pytest.raises(DatasetError):
        parse_dataset(raw, filename)


def test_json_upload_enforces_table_and_extension_rules():
    with pytest.raises(DatasetError, match="column headings"):
        parse_dataset(b'[{"only":1}]', "one-column.json")
    with pytest.raises(DatasetError, match="CSV, XLSX, or JSON"):
        parse_dataset(b"a,b\n1,2", "file.txt")
