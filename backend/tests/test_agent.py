"""Tests for the PydanticAI answer path. No database and no network: the model is a fake."""

import asyncio

import pytest
from pydantic_ai import ModelResponse, ToolCallPart
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models.function import FunctionModel

from app.agent import answer_from_hits
from app.search import Hit


def hit(content: str, vector: float, source: str = "doc.md", section: str = "") -> Hit:
    return Hit(source_path=source, section=section, content=content, vector_score=vector, score=vector)


def fake_answer(args: dict) -> FunctionModel:
    """A fake model that always returns the given structured answer."""

    def respond(messages, info):
        return ModelResponse(parts=[ToolCallPart(tool_name=info.output_tools[0].name, args=args)])

    return FunctionModel(respond)


def test_stand_in_model_gives_a_cited_answer_offline():
    hits = [
        hit("Sprint 12 goal: ship the refund retry fix.", 0.30, source="sprint.pptx"),
        hit("Lunch is at noon on Fridays.", 0.20, source="lunch.txt"),
    ]
    answer = asyncio.run(answer_from_hits("What is the Sprint 12 goal?", hits, min_score=0.15))
    assert answer.found is True
    assert answer.citations[0].source_path == "sprint.pptx"
    assert "[1]" in answer.text


def test_no_hits_above_the_floor_never_calls_the_model():
    def must_not_run(messages, info):
        raise AssertionError("the model should not be called when nothing clears the floor")

    answer = asyncio.run(
        answer_from_hits(
            "What is the Sprint 12 goal?",
            [hit("Unrelated text.", 0.05)],
            min_score=0.15,
            model=FunctionModel(must_not_run),
        )
    )
    assert answer.found is False


def test_citation_to_a_missing_source_is_rejected_after_retries():
    hits = [hit("Sprint goal text.", 0.30)]
    bad = fake_answer({"found": True, "text": "The goal is X [9].", "cited_numbers": [9]})
    with pytest.raises(UnexpectedModelBehavior):
        asyncio.run(answer_from_hits("What is the Sprint goal?", hits, min_score=0.15, model=bad))


def test_model_can_answer_not_found_when_sources_do_not_help():
    hits = [hit("Lunch is at noon on Fridays.", 0.30)]
    says_no = fake_answer({"found": False, "text": "", "cited_numbers": []})
    answer = asyncio.run(
        answer_from_hits("What is the Sprint 12 goal?", hits, min_score=0.15, model=says_no)
    )
    assert answer.found is False
    assert answer.citations == []


def test_found_without_any_citation_is_rejected():
    hits = [hit("Sprint 12 goal: ship the refund retry fix.", 0.30)]
    no_cite = fake_answer({"found": True, "text": "Ship the refund fix.", "cited_numbers": []})
    with pytest.raises(UnexpectedModelBehavior):
        asyncio.run(answer_from_hits("What is the Sprint 12 goal?", hits, min_score=0.15, model=no_cite))


def test_repeated_citation_numbers_are_listed_once():
    hits = [hit("Sprint 12 goal: ship the refund retry fix.", 0.30, source="sprint.pptx")]
    repeat = fake_answer({"found": True, "text": "Ship it [1]. Really [1].", "cited_numbers": [1, 1]})
    answer = asyncio.run(answer_from_hits("What is the Sprint 12 goal?", hits, min_score=0.15, model=repeat))
    assert [c.number for c in answer.citations] == [1]
