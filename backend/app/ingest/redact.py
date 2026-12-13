"""Mask personal identifiers in extracted text.

Masking keeps the last 4 characters so a reader can still tell values apart, e.g.
Aadhaar "4321 0987 6543" becomes "XXXX XXXX 6543".

This is pattern-based. It catches formatted identifiers and labelled account numbers.
It does NOT catch free text such as "his salary is 1.8 million". See README "Known limitations".
"""

from __future__ import annotations

import re


def _mask(value: str, keep: int = 4) -> str:
    """Replace all but the last `keep` letters/digits with X, keeping separators as they are."""
    total = sum(ch.isalnum() for ch in value)
    to_mask = total - keep
    out: list[str] = []
    seen = 0
    for ch in value:
        if ch.isalnum():
            out.append("X" if seen < to_mask else ch)
            seen += 1
        else:
            out.append(ch)
    return "".join(out)


# Formatted identifiers. Order matters only where patterns could overlap.
_PATTERNS: list[re.Pattern[str]] = [
    # Aadhaar: 12 digits, optionally grouped 4-4-4, first digit 2-9 (never 0 or 1)
    re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)"),
    # US SSN: 3-2-4 with dashes
    re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    # Indian PAN: 5 letters, 4 digits, 1 letter
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    # Indian IFSC: 4 letters, a 0, then 6 letters/digits
    re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
]

# Bank account numbers are plain digits, so we only mask them when labelled.
_ACCOUNT = re.compile(
    r"(?i)((?:bank\s+)?(?:account|a/c)(?:\s+(?:number|no\.?))?\s*[:#]?\s*)(\d{9,18})(?!\d)"
)


def redact(text: str) -> tuple[str, int]:
    """Return the masked text and the number of values that were masked."""
    count = 0
    for pattern in _PATTERNS:
        text, n = pattern.subn(lambda m: _mask(m.group(0)), text)
        count += n
    text, n = _ACCOUNT.subn(lambda m: m.group(1) + _mask(m.group(2)), text)
    count += n
    return text, count
