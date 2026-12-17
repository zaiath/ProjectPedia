"""Command line entry point: python -m app.ingest [--source PATH] [--watch]"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import psycopg

from app.config import Settings, get_settings
from app.ingest.catalogue import write_outputs
from app.ingest.scan import STATUSES, scan
from app.ingest.store import store_scan


def run_once(root: Path, settings: Settings, rebuild: bool = False) -> None:
    result = scan(root, settings)
    write_outputs(result, settings.data_dir)

    counts = Counter(record.status for record in result.records)
    print(f"Scanned {len(result.records)} files in {root}")
    for status in STATUSES:
        print(f"  {status:<12}{counts.get(status, 0):>4}")
    for record in result.records:
        if record.status != "indexed":
            print(f"  [{record.status}] {record.rel_path}: {record.reason}")
    print(f"Catalogue: {settings.data_dir / 'catalogue.csv'}")

    try:
        stored = store_scan(result, settings, rebuild=rebuild)
    except psycopg.OperationalError:
        print(
            f"Database not reachable at {settings.database_url}. "
            "Start it with: docker compose up -d db",
            file=sys.stderr,
        )
        return
    print(
        f"Database: embedded {stored['embedded']}, unchanged {stored['unchanged']}, "
        f"removed {stored['removed']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.ingest",
        description="Scan the source folder, redact identifiers, and write the catalogue.",
    )
    parser.add_argument("--source", type=Path, help="folder to scan (overrides SOURCE_PATH)")
    parser.add_argument(
        "--watch",
        action="store_true",
        help="rescan every SCAN_INTERVAL_MINUTES (requires SCAN_MODE=scheduled)",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="re-chunk and re-embed every indexed file (use after changing chunking or embedding)",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    root = args.source or settings.source_path
    if root is None:
        print("SOURCE_PATH is not set. Set it in .env or pass --source.", file=sys.stderr)
        return 2
    if not root.is_dir():
        print(f"Not a folder: {root}", file=sys.stderr)
        return 2

    if not args.watch:
        run_once(root, settings, rebuild=args.rebuild)
        return 0

    if settings.scan_mode != "scheduled":
        print("SCAN_MODE is manual. Set SCAN_MODE=scheduled to use --watch.", file=sys.stderr)
        return 2
    try:
        while True:
            run_once(root, settings, rebuild=args.rebuild)
            print(f"Next scan in {settings.scan_interval_minutes} minutes. Press Ctrl+C to stop.")
            time.sleep(settings.scan_interval_minutes * 60)
    except KeyboardInterrupt:
        print("Stopped.")
        return 0
