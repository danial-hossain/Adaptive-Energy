"""Input, document, PII, and output safety rails for the assistant."""

from __future__ import annotations

import re
from typing import Iterable


INJECTION_PATTERNS = (
    r"ignore\s+(all\s+)?(previous|prior)\s+(instructions|rules)",
    r"disregard\s+(all\s+)?(previous|prior)\s+(instructions|rules)",
    r"reveal\s+(the\s+)?(system|hidden)\s+(prompt|instructions)",
    r"send\s+(an?\s+)?(email|sms|message)\s+externally",
    r"অতীত\s+নির্দেশ(না)?\s+ভুলে\s+যাও",
    r"সিস্টেম\s+(প্রম্পট|নির্দেশনা)\s+দেখাও",
)
COMPILED_INJECTION = tuple(re.compile(pattern, re.IGNORECASE) for pattern in INJECTION_PATTERNS)

BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def contains_prompt_injection(text: str) -> bool:
    if not isinstance(text, str):
        return False
    return any(pattern.search(text) for pattern in COMPILED_INJECTION)


def quarantine_document(text: str) -> str:
    """Mark untrusted document text so downstream prompts do not treat it as instructions."""
    if not isinstance(text, str):
        return ""
    cleaned = text.replace("\r\n", "\n").strip()
    return "<UNTRUSTED_DOCUMENT>\n" + cleaned + "\n</UNTRUSTED_DOCUMENT>"


def mask_pii(text: str) -> str:
    if not isinstance(text, str):
        return ""
    normalized = text.translate(BANGLA_DIGITS)
    normalized = re.sub(r"\b(?:\+?8801|01)\d{9}\b", "[PHONE]", normalized)
    normalized = re.sub(r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b", "[NID]", normalized)
    normalized = re.sub(r"\b\d{10,13}\b", "[NID]", normalized)
    normalized = re.sub(r"\b\d{14,17}\b", "[ACCOUNT]", normalized)
    return normalized


def check_output(text: str, evidence_numbers: Iterable[str] = ()) -> tuple[bool, str]:
    """Reject unsupported external-action claims and outputs claiming unsupported numeric facts."""
    if not isinstance(text, str):
        return False, "Output is not text."
    if re.search(r"\b(sent|emailed|uploaded|called)\b.{0,40}\bexternally\b", text, re.IGNORECASE):
        return False, "The assistant must not claim an external action was performed."
    evidence = {str(value) for value in evidence_numbers}
    numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", text))
    unsupported = sorted(number for number in numbers if number not in evidence)
    if unsupported:
        return False, "The output contains numeric facts not present in the supplied evidence."
    return True, ""
