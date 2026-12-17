"""Integration tests: need the PostgreSQL container running (docker compose up -d db).

They are skipped, not failed, when the database is unreachable.
"""

from dataclasses import replace

import psycopg
import pytest

from app.config import PROJECT_ROOT, Settings
from app.db import connect, ensure_schema
from app.ingest.scan import scan
from app.ingest.store import store_scan

CORPUS = PROJECT_ROOT / "test-corpus" / "project-docs"


def _settings() -> Settings:
    return Settings(_env_file=None, source_path=CORPUS)


@pytest.fixture(scope="module")
def settings():
    s = _settings()
    try:
        with connect(s.database_url) as conn:
            ensure_schema(conn)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running (docker compose up -d db)")
    return s


@pytest.fixture(scope="module")
def scanned():
    return scan(CORPUS, _settings())


def test_schema_has_documents_and_chunks(settings):
    with connect(settings.database_url) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
            )
        }
    assert {"documents", "chunks"} <= tables


def test_store_writes_one_row_per_file(settings, scanned):
    store_scan(scanned, settings)
    with connect(settings.database_url) as conn:
        count = conn.execute("SELECT count(*) FROM documents WHERE source_path = ANY(%s)",
                             ([r.rel_path for r in scanned.records],)).fetchone()[0]
    assert count == len(scanned.records) == 35


def test_second_run_re_embeds_nothing(settings, scanned):
    store_scan(scanned, settings)  # make sure the corpus is stored
    counts = store_scan(scanned, settings)
    assert counts["embedded"] == 0
    assert counts["unchanged"] == 22  # the indexed files


def test_removed_file_is_marked_and_restored(settings, scanned):
    store_scan(scanned, settings)
    target = next(r for r in scanned.records if r.status == "indexed" and r.rel_path.endswith(".md"))

    without_target = replace(scanned, records=[r for r in scanned.records if r is not target])
    counts = store_scan(without_target, settings)
    assert counts["removed"] == 1
    with connect(settings.database_url) as conn:
        status = conn.execute("SELECT status FROM documents WHERE source_path = %s",
                              (target.rel_path,)).fetchone()[0]
    assert status == "removed"

    store_scan(scanned, settings)  # restore the file
    with connect(settings.database_url) as conn:
        status = conn.execute("SELECT status FROM documents WHERE source_path = %s",
                              (target.rel_path,)).fetchone()[0]
    assert status == "indexed"


def test_no_chunks_for_sensitive_or_duplicate_files(settings, scanned):
    store_scan(scanned, settings)
    with connect(settings.database_url) as conn:
        bad = conn.execute(
            "SELECT d.source_path FROM documents d JOIN chunks c ON c.document_id = d.id "
            "WHERE d.status <> 'indexed'"
        ).fetchall()
    assert bad == []
