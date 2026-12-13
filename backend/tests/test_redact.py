import pytest

from app.ingest.redact import redact


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Aadhaar on file: 4321 0987 6543", "Aadhaar on file: XXXX XXXX 6543"),
        ("Aadhaar 4321-0987-6543 here", "Aadhaar XXXX-XXXX-6543 here"),
        ("SSN (fake): 123-45-6789", "SSN (fake): XXX-XX-6789"),
        ("PAN: ABCPK1234Q", "PAN: XXXXXX234Q"),
        ("IFSC: TEST0000123", "IFSC: XXXXXXX0123"),
        ("Account number: 50100012345678", "Account number: XXXXXXXXXX5678"),
        ("Bank account: 50100012345678", "Bank account: XXXXXXXXXX5678"),
    ],
)
def test_identifiers_are_masked_keeping_last_four(raw, expected):
    text, count = redact(raw)
    assert text == expected
    assert count == 1


def test_phone_numbers_are_not_masked():
    # Phone numbers are not in the v1 redaction list (see answer_key.md).
    text, count = redact("Priya Sharma, +91 00000 00001")
    assert text == "Priya Sharma, +91 00000 00001"
    assert count == 0


def test_unlabelled_long_digit_run_is_not_treated_as_account():
    text, count = redact("Invoice total 50100012345678 for March")
    assert count == 0
    assert "50100012345678" in text


def test_text_without_identifiers_is_unchanged():
    raw = "Refund worker runs every 1 minute. Timeout is 8 seconds."
    assert redact(raw) == (raw, 0)
