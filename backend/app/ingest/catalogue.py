"""Write the scan results: a CSV catalogue plus the redacted text of each indexed file."""

from __future__ import annotations

import csv
import shutil
from dataclasses import fields
from pathlib import Path

from app.ingest.scan import FileRecord, ScanResult

COLUMNS = [f.name for f in fields(FileRecord)]


def write_outputs(result: ScanResult, data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)

    with (data_dir / "catalogue.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for record in result.records:
            writer.writerow({name: getattr(record, name) for name in COLUMNS})

    # Rebuild the extracted folder each run so old files never linger.
    extracted = data_dir / "extracted"
    if extracted.exists():
        shutil.rmtree(extracted)
    extracted.mkdir(parents=True)
    for rel_path, text in result.texts.items():
        target = extracted / (rel_path.replace("/", "__") + ".txt")
        target.write_text(text, encoding="utf-8")
