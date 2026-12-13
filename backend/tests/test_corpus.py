"""Scan the synthetic corpus and check each file against test-corpus/answer_key.md."""

from pathlib import Path

import pytest

from app.config import PROJECT_ROOT, Settings
from app.ingest.scan import scan

CORPUS = PROJECT_ROOT / "test-corpus" / "project-docs"


@pytest.fixture(scope="module")
def result():
    return scan(CORPUS, Settings(_env_file=None, source_path=CORPUS))


@pytest.fixture(scope="module")
def statuses(result):
    return {r.rel_path: r.status for r in result.records}


@pytest.mark.parametrize(
    "rel_path, expected",
    [
        ("01-kt/KT_payments_module_final_REAL.docx", "indexed"),  # first alphabetical copy kept
        ("01-kt/KT_payments_module_v2.docx", "duplicate"),  # same bytes as final_REAL, which sorts first
        ("01-kt/KT_payments_module_v1.docx", "indexed"),  # different content: not a duplicate
        ("04-planning/~$handover_checklist.docx", "skipped"),
        ("06-misc/empty_notes.txt", "skipped"),
        ("06-misc/corrupted_export.pdf", "failed"),
        ("06-misc/scanned_signed_form.pdf", "failed"),
        ("06-misc/archive_2025.zip", "unsupported"),
        ("06-misc/mail_export_2026-05.eml", "unsupported"),
        ("05-hr-and-personal/leave_plan_team_2026.xlsx", "excluded"),
        ("05-hr-and-personal/salary_structure_2026.xlsx", "excluded"),
        ("05-hr-and-personal/payslip_2026-03.pdf", "excluded"),
        ("05-hr-and-personal/health_insurance_claims.csv", "excluded"),
        ("05-hr-and-personal/bank_details_form.docx", "excluded"),
        ("05-hr-and-personal/aadhaar_kyc_form.txt", "excluded"),
        ("06-misc/team_contacts.csv", "indexed"),
        ("02-developer-docs/architecture_overview.pdf", "indexed"),
        ("03-escalation/escalation_matrix_v2.xlsx", "indexed"),
        ("04-planning/sprint_plan_sprint12.pptx", "indexed"),
    ],
)
def test_file_status_matches_answer_key(statuses, rel_path, expected):
    assert statuses[rel_path] == expected


def test_known_gap_neutral_name_with_salary_is_indexed(statuses):
    # Accepted v1 limitation (answer_key.md): sensitive text under a neutral name is indexed.
    assert statuses["06-misc/team_thoughts.txt"] == "indexed"


def test_aadhaar_is_masked_in_indexed_text(result):
    text = result.texts["04-planning/meeting_notes_2026-05-10.txt"]
    assert "XXXX XXXX 6543" in text
    assert "4321 0987 6543" not in text


def test_no_raw_identifiers_in_any_indexed_text(result):
    import re

    raw_aadhaar = re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)")
    for rel_path, text in result.texts.items():
        assert not raw_aadhaar.search(text), f"raw Aadhaar left in {rel_path}"
        assert "123-45-6789" not in text, f"raw SSN left in {rel_path}"
        assert "50100012345678" not in text, f"raw account number left in {rel_path}"


def test_every_file_gets_exactly_one_status(result):
    counts = {}
    for record in result.records:
        counts[record.status] = counts.get(record.status, 0) + 1
    assert sum(counts.values()) == len(result.records) == 35
    assert counts["excluded"] == 6
    assert counts["failed"] == 2
    assert counts["unsupported"] == 2
    assert counts["skipped"] == 2
    assert counts["duplicate"] == 1
    assert counts["indexed"] == 22
