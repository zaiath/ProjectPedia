from pathlib import Path

from app.config import Settings
from app.ingest.scan import scan
from app.ingest.parsers import extract_text


def _settings(**overrides) -> Settings:
    # _env_file=None: tests must not depend on the developer's .env
    return Settings(_env_file=None, **overrides)


def _statuses(result):
    return {r.rel_path: (r.status, r.reason) for r in result.records}


def test_each_rule_gives_the_expected_status(tmp_path: Path):
    (tmp_path / "~$handover.docx").write_bytes(b"lock")
    (tmp_path / "empty.txt").write_bytes(b"")
    (tmp_path / "hr_leave_plan.txt").write_text("Leave dates", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("Refund worker runs every minute.", encoding="utf-8")
    (tmp_path / "copy_of_notes.txt").write_text("Refund worker runs every minute.", encoding="utf-8")
    (tmp_path / "archive.zip").write_bytes(b"PK\x03\x04 not really")
    (tmp_path / "broken.pdf").write_bytes(b"NOTAPDF garbage")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "guide.md").write_text("# Guide\nPort 8080.", encoding="utf-8")

    result = scan(tmp_path, _settings(source_path=tmp_path))
    got = _statuses(result)

    assert got["~$handover.docx"][0] == "skipped"
    assert got["empty.txt"] == ("skipped", "empty file")
    assert got["hr_leave_plan.txt"] == ("excluded", "sensitive file name")
    # "copy_of_notes.txt" sorts before "notes.txt", so it is the copy that is kept
    assert got["copy_of_notes.txt"][0] == "indexed"
    assert got["notes.txt"][0] == "duplicate"
    assert got["archive.zip"][0] == "unsupported"
    assert got["broken.pdf"][0] == "failed"
    assert got["sub/guide.md"][0] == "indexed"
    assert set(result.texts) == {"copy_of_notes.txt", "sub/guide.md"}


def test_sensitive_files_are_not_read(tmp_path: Path, monkeypatch):
    (tmp_path / "salary_2026.txt").write_text("CTC 1.8 million", encoding="utf-8")
    called = []

    def spy(path):
        called.append(path)
        return "should not be read"

    monkeypatch.setattr("app.ingest.scan.extract_text", spy)
    scan(tmp_path, _settings(source_path=tmp_path))
    assert called == []


def test_size_limit_skips_large_files(tmp_path: Path):
    (tmp_path / "big.txt").write_bytes(b"x" * 2048)
    result = scan(tmp_path, _settings(source_path=tmp_path, max_file_size_mb=0))
    assert _statuses(result)["big.txt"] == ("skipped", "larger than 0 MB")


def test_blank_source_path_means_not_set(monkeypatch):
    monkeypatch.setenv("SOURCE_PATH", "")
    assert _settings().source_path is None


def test_extract_text_reads_markdown_and_csv(tmp_path: Path):
    md = tmp_path / "a.md"
    md.write_text("# Title", encoding="utf-8")
    csv_file = tmp_path / "b.csv"
    csv_file.write_text("name,role\nPriya,Lead\n", encoding="utf-8")
    assert extract_text(md) == "# Title"
    assert extract_text(csv_file) == "name | role\nPriya | Lead"
