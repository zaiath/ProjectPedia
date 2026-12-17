"""PostgreSQL connection and schema setup.

Run once after starting the database:  python -m app.db init
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg

from app.config import get_settings

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def connect(database_url: str) -> psycopg.Connection:
    """Open a connection. Used as a context manager: it commits on success and rolls back on error."""
    return psycopg.connect(database_url)


def ensure_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


def init_database() -> None:
    settings = get_settings()
    with connect(settings.database_url) as conn:
        ensure_schema(conn)
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            )
        ]
    print(f"Schema ready. Tables: {', '.join(tables)}")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] != ["init"]:
        print("usage: python -m app.db init", file=sys.stderr)
        return 2
    init_database()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
