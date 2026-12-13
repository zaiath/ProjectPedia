"""Walk the source folder and decide what happens to each file.

Order of checks (cheapest first, and sensitive files are never opened):
1. Office lock file (~$...)            -> skipped
2. empty file                          -> skipped
3. sensitive file name                 -> excluded (not read at all)
4. larger than MAX_FILE_SIZE_MB        -> skipped
5. format not in v1                    -> unsupported
6. same SHA-256 seen before            -> duplicate
7. parse failed                        -> failed
8. no text after parsing               -> failed
9. otherwise                           -> indexed (redacted text kept)
"""

from __future__ import annotations

import fnmatch
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.ingest.parsers import SUPPORTED_EXTENSIONS, extract_text
from app.ingest.redact import redact

STATUSES = ("indexed", "duplicate", "failed", "unsupported", "excluded", "skipped")


@dataclass
class FileRecord:
    rel_path: str
    status: str = ""
    reason: str = ""
    size_bytes: int = 0
    sha256: str = ""
    modified: str = ""
    chars: int = 0
    redactions: int = 0


@dataclass
class ScanResult:
    records: list[FileRecord] = field(default_factory=list)
    texts: dict[str, str] = field(default_factory=dict)  # rel_path -> redacted text (indexed files only)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan(root: Path, settings: Settings) -> ScanResult:
    result = ScanResult()
    first_seen: dict[str, str] = {}  # sha256 -> rel_path of the first copy
    sensitive = settings.sensitive_patterns

    # Sorting makes the result deterministic: the first copy in alphabetical order is the one kept.
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        stat = path.stat()
        rec = FileRecord(
            rel_path=path.relative_to(root).as_posix(),
            size_bytes=stat.st_size,
            modified=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds"),
        )
        result.records.append(rec)
        name = path.name

        if name.startswith("~$"):
            rec.status, rec.reason = "skipped", "Office lock file"
            continue
        if stat.st_size == 0:
            rec.status, rec.reason = "skipped", "empty file"
            continue
        if any(fnmatch.fnmatch(name.lower(), pattern) for pattern in sensitive):
            rec.status, rec.reason = "excluded", "sensitive file name"
            continue
        if stat.st_size > settings.max_file_size_bytes:
            rec.status, rec.reason = "skipped", f"larger than {settings.max_file_size_mb} MB"
            continue
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            rec.status = "unsupported"
            rec.reason = f"format {path.suffix or '(none)'} is not in v1"
            continue

        rec.sha256 = _sha256(path)
        if rec.sha256 in first_seen:
            rec.status, rec.reason = "duplicate", f"same content as {first_seen[rec.sha256]}"
            continue
        first_seen[rec.sha256] = rec.rel_path

        try:
            raw = extract_text(path)
        except Exception as exc:  # unreadable or damaged file: record it and keep going
            rec.status, rec.reason = "failed", f"could not read ({type(exc).__name__})"
            continue

        text, redactions = redact(raw)
        if not text.strip():
            rec.status, rec.reason = "failed", "no extractable text (scanned PDF or blank content)"
            continue

        rec.status = "indexed"
        rec.chars = len(text)
        rec.redactions = redactions
        result.texts[rec.rel_path] = text

    return result
