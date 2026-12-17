"""Exit gate for M2: the right source appears in the top 3 for the 10 known questions.

Questions come from test-corpus/answer_key.md (rows 1-10). The expected sets list every
indexed file that correctly answers the question. Note: the copy of the KT document that is
indexed is KT_payments_module_final_REAL.docx (same bytes as v2, which is marked duplicate).

Needs PostgreSQL running. Skipped if it is not.
"""

import psycopg
import pytest

from app.config import PROJECT_ROOT, Settings
from app.db import connect, ensure_schema
from app.ingest.scan import scan
from app.ingest.store import store_scan
from app.search import search

CORPUS = PROJECT_ROOT / "test-corpus" / "project-docs"
KT = "01-kt/KT_payments_module_final_REAL.docx"
RELEASE_13 = "02-developer-docs/release_notes_1.3.md"

KNOWN_QUESTIONS = [
    ("Who is the L2 contact for Sev1 payment failures?",
     {"03-escalation/escalation_matrix_v2.xlsx"}),
    ("How often does the refund worker run?",
     {KT, RELEASE_13}),
    ("What is the refund API timeout?",
     {RELEASE_13}),
    ("How many times are payment failures retried?",
     {KT, RELEASE_13}),
    ("How do I roll back a bad release?",
     {"02-developer-docs/deployment_runbook.docx"}),
    ("What is the Sprint 12 goal?",
     {"04-planning/sprint_plan_sprint12.pptx"}),
    ("Which port does the API use locally?",
     {"02-developer-docs/local_setup_guide.txt", "01-kt/KT_api_gateway.md"}),
    ("Which header carries the API key?",
     {"02-developer-docs/api_reference.md", "01-kt/KT_api_gateway.md"}),
    ("Who is the primary on-call for the week starting 2026-06-08?",
     {"03-escalation/on_call_rota.csv"}),
    ("What caused the February 2026 refund delay?",
     {"03-escalation/incident_postmortem_2026-02.pdf"}),
]


@pytest.fixture(scope="module")
def settings():
    s = Settings(_env_file=None, source_path=CORPUS)
    try:
        with connect(s.database_url) as conn:
            ensure_schema(conn)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running (docker compose up -d db)")
    store_scan(scan(CORPUS, s), s, rebuild=True)  # test the current chunking code, not stale rows
    return s


def test_top_3_contains_the_right_source_for_all_10_questions(settings):
    misses = []
    for question, expected in KNOWN_QUESTIONS:
        sources = [hit.source_path for hit in search(question, k=3, settings=settings)]
        if not expected & set(sources):
            misses.append((question, sources))
    assert not misses, "\n".join(f"{q!r} -> top 3: {s}" for q, s in misses)
