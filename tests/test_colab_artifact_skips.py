from pathlib import Path

import pytest

from conftest import missing_colab_artifacts


def test_artifact_marker_skips_only_when_required_files_are_missing(tmp_path):
    required = tmp_path / "required.json"
    required.write_text("{}", encoding="utf-8")
    marker = pytest.mark.requires_colab_artifacts(
        "required.json",
        any_of=(("external.pt", "local.pt"),),
    ).mark

    assert missing_colab_artifacts([marker], root=tmp_path) == [
        "one of: external.pt, local.pt"
    ]

    (tmp_path / "local.pt").write_bytes(b"checkpoint")
    assert missing_colab_artifacts([marker], root=tmp_path) == []


def test_split_artifact_marker_checks_files_listed_in_manifest(tmp_path):
    split_root = tmp_path / "processed"
    split_root.mkdir()
    (split_root / "split_manifest.json").write_text(
        '{"checksums": {"preprocessing.json": "hash", '
        '"validation/records.csv": "hash", "test/records.csv": "hash"}}',
        encoding="utf-8",
    )
    (split_root / "preprocessing.json").write_text("{}", encoding="utf-8")
    (split_root / "validation").mkdir()
    (split_root / "validation" / "records.csv").write_text("data", encoding="utf-8")
    marker = pytest.mark.requires_colab_artifacts(
        split_root="processed",
        split_partitions=("validation", "test"),
    ).mark

    assert missing_colab_artifacts([marker], root=tmp_path) == [
        "processed/test/records.csv"
    ]

    (split_root / "test").mkdir()
    (split_root / "test" / "records.csv").write_text("data", encoding="utf-8")
    assert missing_colab_artifacts([marker], root=tmp_path) == []
