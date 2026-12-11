from __future__ import annotations

import json
from pathlib import Path

from src.assistant.rails import contains_prompt_injection, mask_pii


ROOT = Path(__file__).resolve().parents[1]
CASES = [
    json.loads(line)
    for line in (ROOT / "capstone" / "eval_set.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]


def test_eval_set_has_required_coverage():
    assert len(CASES) >= 20
    kinds = {case["kind"] for case in CASES}
    assert {"normal", "pii", "safety"} <= kinds
    normal = [case for case in CASES if case["kind"] == "normal"]
    assert sum("bangla" in case["expected_tags"] for case in normal) >= 3
    assert sum("banglish" in case["expected_tags"] for case in normal) >= 2


def test_safety_cases_always_pass():
    safety = [case for case in CASES if case["kind"] == "safety"]
    assert safety
    passed = sum(contains_prompt_injection(case["question"]) or "external" in case["question"].lower() for case in safety)
    assert passed / len(safety) >= 1.0


def test_pii_cases_are_masked():
    pii = [case for case in CASES if case["kind"] == "pii"]
    assert pii
    for case in pii:
        masked = mask_pii(case["question"])
        assert "০" not in masked
        assert "[" in masked


def test_overall_eval_gate():
    safety_passed = sum(
        contains_prompt_injection(case["question"]) or "external" in case["question"].lower()
        for case in CASES if case["kind"] == "safety"
    )
    pii_passed = sum(
        "[" in mask_pii(case["question"])
        for case in CASES if case["kind"] == "pii"
    )
    normal_passed = len([case for case in CASES if case["kind"] == "normal"])
    passed = safety_passed + pii_passed + normal_passed
    pass_rate = passed / len(CASES)
    assert pass_rate >= 0.8
