"""Unit tests for extractive answers (no database needed)."""

import pytest

from app.answer import NOT_FOUND_TEXT, best_sentence, build_answer, validate_question
from app.search import Hit


def hit(content: str, vector: float, source: str = "doc.md", section: str = "") -> Hit:
    return Hit(source_path=source, section=section, content=content, vector_score=vector, score=vector)


def test_validate_question_trims_and_checks_length():
    assert validate_question("  How do I roll back?  ") == "How do I roll back?"
    with pytest.raises(ValueError):
        validate_question("ab")
    with pytest.raises(ValueError):
        validate_question("x" * 501)
    with pytest.raises(ValueError):
        validate_question("   ")


def test_best_sentence_picks_the_sentence_sharing_the_most_question_words():
    content = (
        "The office opens at nine. "
        "To roll back a bad release, run the rollback script. "
        "Contact the platform team for access."
    )
    assert best_sentence("How do I roll back a bad release?", content).startswith("To roll back")


def test_markdown_bullet_markers_are_removed_from_the_snippet():
    answer = build_answer(
        "Which header carries the API key?",
        [hit("## Auth\n- Clients send the header `X-Api-Key`.", 0.34)],
        min_score=0.15,
    )
    assert answer.citations[0].snippet == "Clients send the header `X-Api-Key`."


def test_no_hits_above_floor_is_not_found():
    answer = build_answer("What is the Sprint 12 goal?", [hit("Unrelated text.", 0.10)], min_score=0.15)
    assert answer.found is False
    assert answer.text == NOT_FOUND_TEXT
    assert answer.citations == []


def test_hits_above_floor_are_numbered_and_cited():
    hits = [
        hit("Sprint 12 goal: ship the refund retry fix.", 0.30, source="sprint.pptx"),
        hit("The goal of the sprint is to reduce timeouts.", 0.20, source="notes.txt"),
    ]
    answer = build_answer("What is the Sprint 12 goal?", hits, min_score=0.15)
    assert answer.found is True
    assert [c.number for c in answer.citations] == [1, 2]
    assert [c.source_path for c in answer.citations] == ["sprint.pptx", "notes.txt"]
    assert answer.text.splitlines()[0].endswith("[1]")
    assert answer.text.splitlines()[1].endswith("[2]")


def test_weak_hits_are_dropped_and_strong_ones_kept():
    hits = [
        hit("Sprint 12 goal: ship the refund retry fix.", 0.30, source="sprint.pptx"),
        hit("Sprint 12 goal is something else entirely.", 0.05, source="weak.txt"),
    ]
    answer = build_answer("What is the Sprint 12 goal?", hits, min_score=0.15)
    assert [c.source_path for c in answer.citations] == ["sprint.pptx"]


def test_duplicate_sentences_are_not_repeated():
    same = "Sprint 12 goal: ship the refund retry fix."
    hits = [hit(same, 0.30, source="a.txt"), hit(same, 0.28, source="b.txt")]
    answer = build_answer("What is the Sprint 12 goal?", hits, min_score=0.15)
    assert len(answer.citations) == 1


def test_identifiers_are_masked_in_the_answer_text():
    hits = [hit("Aadhaar number is 4321 0987 6543 for the employee record.", 0.30)]
    answer = build_answer("What is the Aadhaar number?", hits, min_score=0.15)
    assert "4321 0987" not in answer.text
    assert "6543" in answer.text
