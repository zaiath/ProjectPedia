"""Save a scan into PostgreSQL, re-embedding only what changed.

Per file:
- status indexed and same SHA-256 as before, with chunks present -> unchanged, nothing is re-embedded
- status indexed and new or changed                             -> chunk, embed, replace chunks
- any other status                                              -> keep the document row, drop its chunks

Per run:
- a document that is no longer in the folder                    -> status removed, chunks dropped
"""

from __future__ import annotations

from datetime import datetime

from app.config import Settings
from app.db import connect, ensure_schema
from app.embeddings import get_embedder, to_pgvector
from app.ingest.chunk import chunk_text
from app.ingest.scan import ScanResult

_UPSERT_DOCUMENT = """
INSERT INTO documents (source_path, status, reason, sha256, size_bytes, modified_at, chars, redactions, indexed_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now())
ON CONFLICT (source_path) DO UPDATE SET
    status = EXCLUDED.status,
    reason = EXCLUDED.reason,
    sha256 = EXCLUDED.sha256,
    size_bytes = EXCLUDED.size_bytes,
    modified_at = EXCLUDED.modified_at,
    chars = EXCLUDED.chars,
    redactions = EXCLUDED.redactions,
    indexed_at = now()
RETURNING id
"""


def store_scan(result: ScanResult, settings: Settings, rebuild: bool = False) -> dict[str, int]:
    """Store the scan. rebuild=True drops every chunk first, so all indexed files are chunked and embedded again."""
    embedder = get_embedder(settings)
    counts = {"embedded": 0, "unchanged": 0, "removed": 0}

    with connect(settings.database_url) as conn:
        ensure_schema(conn)
        if rebuild:
            conn.execute("DELETE FROM chunks")

        for rec in result.records:
            previous = conn.execute(
                "SELECT sha256, status FROM documents WHERE source_path = %s", (rec.rel_path,)
            ).fetchone()

            doc_id = conn.execute(
                _UPSERT_DOCUMENT,
                (
                    rec.rel_path,
                    rec.status,
                    rec.reason,
                    rec.sha256,
                    rec.size_bytes,
                    datetime.fromisoformat(rec.modified) if rec.modified else None,
                    rec.chars,
                    rec.redactions,
                ),
            ).fetchone()[0]

            if rec.status != "indexed":
                conn.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
                continue

            has_chunks = conn.execute(
                "SELECT EXISTS (SELECT 1 FROM chunks WHERE document_id = %s)", (doc_id,)
            ).fetchone()[0]
            if previous and previous[0] == rec.sha256 and previous[1] == "indexed" and has_chunks:
                counts["unchanged"] += 1
                continue

            conn.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
            chunks = chunk_text(
                result.texts[rec.rel_path],
                size=settings.chunk_size_chars,
                overlap=settings.chunk_overlap_chars,
            )
            vectors = embedder.embed_many([c.text for c in chunks])
            for chunk, vector in zip(chunks, vectors):
                conn.execute(
                    "INSERT INTO chunks (document_id, chunk_index, section, content, embedding) "
                    "VALUES (%s, %s, %s, %s, %s::vector)",
                    (doc_id, chunk.index, chunk.section, chunk.text, to_pgvector(vector)),
                )
            counts["embedded"] += 1

        gone = conn.execute(
            "UPDATE documents SET status = 'removed', reason = 'no longer in source folder', indexed_at = now() "
            "WHERE status <> 'removed' AND NOT (source_path = ANY(%s)) RETURNING id",
            ([rec.rel_path for rec in result.records],),
        ).fetchall()
        for (doc_id,) in gone:
            conn.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
        counts["removed"] = len(gone)

    return counts
