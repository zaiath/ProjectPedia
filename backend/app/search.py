"""Find the chunks closest to a question.

Each chunk gets two scores:
- vector score: cosine similarity between the question and the chunk embeddings (meaning, roughly)
- keyword score: PostgreSQL full-text rank of the question words against the chunk (exact words, stemmed)

The final score blends them: (1 - w) * vector + w * keyword, where the keyword score is scaled to 0..1
within the candidates for this question. w = 0 gives vectors only; w = 1 gives keywords only.

Usage:  python -m app.search "How often does the refund worker run?" -k 3 --keyword-weight 0.5
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from app.config import Settings, get_settings
from app.db import connect
from app.embeddings import get_embedder, to_pgvector


@dataclass
class Hit:
    source_path: str
    section: str
    content: str
    vector_score: float  # cosine similarity, roughly 0..1; used for the "not found" check
    score: float  # blended score used for ranking; roughly 0..1, higher is better


_HYBRID_SQL = """
WITH query AS (
    SELECT websearch_to_tsquery('english', %s) AS tsq
),
scored AS (
    SELECT d.source_path, c.section, c.content,
           1 - (c.embedding <=> %s::vector) AS vec_score,
           ts_rank(c.tsv, query.tsq)        AS kw_score
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
    CROSS JOIN query
    WHERE d.status = 'indexed'
)
SELECT source_path, section, content, vec_score,
       %s * vec_score
       + %s * COALESCE(kw_score / NULLIF(MAX(kw_score) OVER (), 0), 0) AS score
FROM scored
ORDER BY score DESC
LIMIT %s
"""


def search(query: str, k: int, settings: Settings, keyword_weight: float | None = None) -> list[Hit]:
    weight = settings.search_keyword_weight if keyword_weight is None else keyword_weight
    if not 0.0 <= weight <= 1.0:
        raise ValueError("keyword weight must be between 0 and 1")

    vector = to_pgvector(get_embedder(settings).embed(query))
    with connect(settings.database_url) as conn:
        rows = conn.execute(
            _HYBRID_SQL,
            (query, vector, 1.0 - weight, weight, k),
        ).fetchall()
    return [Hit(*row) for row in rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.search")
    parser.add_argument("question")
    parser.add_argument("-k", type=int, default=3, help="number of chunks to return")
    parser.add_argument(
        "--keyword-weight",
        type=float,
        default=None,
        help="0 = vectors only, 1 = keywords only (default: SEARCH_KEYWORD_WEIGHT)",
    )
    args = parser.parse_args(argv)

    hits = search(args.question, args.k, get_settings(), keyword_weight=args.keyword_weight)
    if not hits:
        print("No indexed chunks. Run: python -m app.ingest")
        return 1
    for rank, hit in enumerate(hits, start=1):
        snippet = " ".join(hit.content.split())[:160]
        print(f"{rank}. [{hit.score:.3f}] {hit.source_path}")
        if hit.section:
            print(f"   section: {hit.section}")
        print(f"   {snippet}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
