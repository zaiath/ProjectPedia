"""HTTP API for projectPedia (M3).

Run from the backend folder:  python -m uvicorn app.api:app --reload --port 8000
Interactive docs:             http://localhost:8000/docs

Endpoints:
  GET  /health      liveness check
  GET  /documents   every file the last scan catalogued, with its status
  POST /rescan      scan SOURCE_PATH, redact, chunk and embed changed files
  POST /ask         {"question": "..."} -> cited answer, or "not found"

There is no login yet (v1 decision): anyone who can reach this API sees every indexed document.
Keep it on localhost.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from typing import Any

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pydantic_ai.exceptions import UnexpectedModelBehavior

from app.agent import answer_async
from app.config import Settings, get_settings
from app.db import connect
from app.ingest.catalogue import write_outputs
from app.ingest.scan import STATUSES, scan
from app.ingest.store import store_scan

app = FastAPI(title="projectPedia API", version="0.3.0")

# The Angular dev server (M4) runs on port 4200 and calls this API on port 8000.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def _settings() -> Settings:
    return get_settings()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/documents")
def documents() -> list[dict[str, Any]]:
    settings = _settings()
    try:
        with connect(settings.database_url) as conn:
            rows = conn.execute(
                "SELECT source_path, status, reason, chars, redactions, indexed_at "
                "FROM documents ORDER BY source_path"
            ).fetchall()
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="Database not reachable") from None
    return [
        {
            "source_path": r[0],
            "status": r[1],
            "reason": r[2],
            "chars": r[3],
            "redactions": r[4],
            "indexed_at": r[5].isoformat() if r[5] else None,
        }
        for r in rows
    ]


@app.post("/rescan")
def rescan() -> dict[str, Any]:
    settings = _settings()
    if settings.source_path is None:
        raise HTTPException(status_code=400, detail="SOURCE_PATH is not set in .env")
    if not settings.source_path.is_dir():
        raise HTTPException(status_code=400, detail="SOURCE_PATH is not a folder")

    result = scan(settings.source_path, settings)
    write_outputs(result, settings.data_dir)
    counts = Counter(record.status for record in result.records)
    try:
        stored = store_scan(result, settings)
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="Database not reachable") from None
    return {
        "files": len(result.records),
        "by_status": {status: counts.get(status, 0) for status in STATUSES},
        "embedded": stored["embedded"],
        "unchanged": stored["unchanged"],
        "removed": stored["removed"],
    }


@app.post("/ask")
async def ask(body: AskRequest) -> dict[str, Any]:
    settings = _settings()
    try:
        result = await answer_async(body.question, settings)
    except ValueError as exc:  # question length rules in app.answer
        raise HTTPException(status_code=400, detail=str(exc)) from None
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail="Database not reachable") from None
    except UnexpectedModelBehavior:  # the model kept breaking the output rules after retries
        raise HTTPException(status_code=502, detail="The answer model returned an invalid answer") from None
    return asdict(result)
