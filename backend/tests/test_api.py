"""API tests. The /ask and /documents checks need PostgreSQL; they are skipped if it is not running."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import api
from app.config import PROJECT_ROOT, Settings
from app.db import connect, ensure_schema
from app.ingest.scan import scan
from app.ingest.store import store_scan

CORPUS = PROJECT_ROOT / "test-corpus" / "project-docs"


@pytest.fixture(scope="module")
def settings():
    s = Settings(_env_file=None, source_path=CORPUS)
    try:
        with connect(s.database_url) as conn:
            ensure_schema(conn)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running (docker compose up -d db)")
    store_scan(scan(CORPUS, s), s, rebuild=True)
    return s


@pytest.fixture
def client(settings, monkeypatch):
    monkeypatch.setattr(api, "_settings", lambda: settings)
    return TestClient(api.app)


def test_health_needs_no_database():
    assert TestClient(api.app).get("/health").json() == {"status": "ok"}


def test_ask_rejects_a_too_short_question_without_touching_the_database():
    response = TestClient(api.app).post("/ask", json={"question": "hi"})
    assert response.status_code == 400


def test_ask_returns_a_cited_answer_for_a_known_question(client):
    body = client.post("/ask", json={"question": "How do I roll back a bad release?"}).json()
    assert body["found"] is True
    assert body["citations"], "expected at least one citation"
    assert any(c["source_path"] == "02-developer-docs/deployment_runbook.docx" for c in body["citations"])
    assert "[1]" in body["text"]


def test_ask_says_not_found_for_an_unknown_question(client):
    body = client.post("/ask", json={"question": "What is the company stock price on Mars?"}).json()
    assert body["found"] is False
    assert body["citations"] == []


def test_documents_lists_every_catalogued_file(client):
    rows = client.get("/documents").json()
    assert len(rows) == 35
    statuses = {r["status"] for r in rows}
    assert {"indexed", "excluded", "duplicate"} <= statuses
