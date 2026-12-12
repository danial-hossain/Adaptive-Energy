"""Shared pytest configuration and artifact-dependent test handling."""

import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPLIT_ROOT = "data/processed/splits_hypothetical_campus_v1"


def _resolve_artifact_path(path, root):
    path = Path(path)
    return path if path.is_absolute() else root / path


def missing_colab_artifacts(markers, root=ROOT):
    """Return absent required paths and unsatisfied alternative path groups."""
    missing = []
    for marker in markers:
        for path in marker.args:
            resolved = _resolve_artifact_path(path, root)
            if not resolved.exists():
                missing.append(str(path))

        for group in marker.kwargs.get("any_of", ()):
            if not any(_resolve_artifact_path(path, root).exists() for path in group):
                missing.append("one of: " + ", ".join(str(path) for path in group))

        split_root = marker.kwargs.get("split_root", DEFAULT_SPLIT_ROOT)
        split_partitions = marker.kwargs.get("split_partitions", ())
        if split_partitions:
            resolved_root = _resolve_artifact_path(split_root, root)
            manifest_path = resolved_root / "split_manifest.json"
            if not manifest_path.is_file():
                missing.append(str(Path(split_root) / "split_manifest.json"))
                continue

            try:
                checksums = json.loads(manifest_path.read_text(encoding="utf-8"))["checksums"]
            except (OSError, ValueError, KeyError, TypeError):
                # Malformed artifacts should fail in the test, not turn into skips.
                continue
            if not isinstance(checksums, dict) or any(
                not isinstance(relative_path, str) for relative_path in checksums
            ):
                continue

            for relative_path in checksums:
                parts = Path(relative_path).parts
                if relative_path != "preprocessing.json" and (
                    not parts or parts[0] not in split_partitions
                ):
                    continue
                artifact_path = _resolve_artifact_path(relative_path, resolved_root)
                try:
                    artifact_path.resolve().relative_to(resolved_root.resolve())
                except ValueError:
                    continue
                if not artifact_path.is_file():
                    missing.append((Path(split_root) / relative_path).as_posix())

    return list(dict.fromkeys(missing))


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "requires_colab_artifacts(*paths, split_partitions=(), any_of=()): "
        "skip only while the declared Colab-produced artifact paths are absent",
    )


def pytest_collection_modifyitems(items):
    for item in items:
        markers = list(item.iter_markers(name="requires_colab_artifacts"))
        if not markers:
            continue
        missing = missing_colab_artifacts(markers)
        if missing:
            reason = "required Colab artifacts are missing: " + "; ".join(missing)
            item.add_marker(pytest.mark.skip(reason=reason))


def pytest_terminal_summary(terminalreporter):
    failed = len(terminalreporter.stats.get("failed", ()))
    errors = len(terminalreporter.stats.get("error", ()))
    skipped_reports = terminalreporter.stats.get("skipped", ())
    skipped = len(skipped_reports)
    artifact_skipped = sum(
        "required Colab artifacts are missing" in str(report.longrepr)
        for report in skipped_reports
    )
    terminalreporter.write_sep(
        "=",
        f"CI pytest summary: {failed} failures, {errors} errors; {skipped} skipped "
        f"({artifact_skipped} Colab artifact skips)",
    )
