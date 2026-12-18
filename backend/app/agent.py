"""Grounded answers with PydanticAI (M3, step 2).

The agent receives the question and numbered sources, and must return a GroundedAnswer:
  found          True if the sources answer the question
  text           the answer, with [n] after each claim
  cited_numbers  the numbers of the sources it used

Two guardrails:
- An output validator rejects citations to sources that do not exist. PydanticAI sends the
  error back to the model and asks again (ModelRetry). If it still fails, the call raises.
- If no chunk clears the score floor, the model is never called.

Model: until an LLM is chosen, a stand-in model runs offline. It picks the best sentence from
each source, the same rule as app/answer.py. Only the model= argument changes when a real LLM
arrives; the agent, the validator and the answer shape stay the same.

Async: the database search is blocking, so it runs in a worker thread (asyncio.to_thread).
That keeps the event loop free while other requests wait.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.answer import NOT_FOUND_TEXT, Answer, Citation, best_sentence, validate_question
from app.config import Settings
from app.ingest.redact import redact
from app.search import Hit, search


class GroundedAnswer(BaseModel):
    found: bool = Field(description="False if the sources do not answer the question.")
    text: str = Field(description="The answer. Put [n] after each claim, where n is the source number.")
    cited_numbers: list[int] = Field(description="Numbers of the sources the answer uses.")


@dataclass
class Source:
    number: int
    source_path: str
    section: str
    content: str
    vector_score: float


@dataclass
class Deps:
    question: str
    sources: list[Source]


agent = Agent(output_type=GroundedAnswer, deps_type=Deps)


@agent.instructions
def _ground_in_sources(ctx: RunContext[Deps]) -> str:
    lines = [
        "Answer only from the numbered sources below. If they do not answer the question, "
        "set found to false and leave cited_numbers empty.",
        "",
    ]
    for s in ctx.deps.sources:
        heading = f" > {s.section}" if s.section else ""
        lines.append(f"[{s.number}] {s.source_path}{heading}")
        lines.append(s.content)
        lines.append("")
    return "\n".join(lines)


@agent.output_validator
def _citations_must_exist(ctx: RunContext[Deps], output: GroundedAnswer) -> GroundedAnswer:
    valid = {s.number for s in ctx.deps.sources}
    unknown = [n for n in output.cited_numbers if n not in valid]
    if unknown:
        raise ModelRetry(f"Sources {unknown} do not exist. Cite only numbers from 1 to {len(valid)}.")
    if output.found and not output.cited_numbers:
        raise ModelRetry("found is true but no source is cited. Cite at least one source.")
    return output


def make_stand_in_model(question: str, sources: list[Source]) -> FunctionModel:
    """Offline stand-in: cite the best sentence from each source, as the extractive answer does."""

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        lines = []
        for s in sources:
            sentence = best_sentence(question, s.content)
            if sentence:
                lines.append(f"- {sentence} [{s.number}]")
        args = {
            "found": bool(lines),
            "text": "\n".join(lines),
            "cited_numbers": [s.number for s in sources if best_sentence(question, s.content)],
        }
        return ModelResponse(parts=[ToolCallPart(tool_name=info.output_tools[0].name, args=args)])

    return FunctionModel(respond)


async def answer_from_hits(
    question: str,
    hits: list[Hit],
    min_score: float,
    model: Model | None = None,
) -> Answer:
    """Answer from search hits. No database access here, so tests can call it directly."""
    question = validate_question(question)
    kept = [h for h in hits if h.vector_score >= min_score]
    if not kept:
        return Answer(question=question, found=False, text=NOT_FOUND_TEXT)

    sources = [
        Source(
            number=i,
            source_path=h.source_path,
            section=h.section,
            content=h.content,
            vector_score=round(h.vector_score, 3),
        )
        for i, h in enumerate(kept, start=1)
    ]
    result = await agent.run(
        question,
        deps=Deps(question=question, sources=sources),
        model=model or make_stand_in_model(question, sources),
    )
    out: GroundedAnswer = result.output
    if not out.found:
        return Answer(question=question, found=False, text=NOT_FOUND_TEXT)

    by_number = {s.number: s for s in sources}
    citations = []
    for number in dict.fromkeys(out.cited_numbers):  # keep order, drop repeats
        source = by_number[number]
        snippet, _ = redact(best_sentence(question, source.content))
        citations.append(
            Citation(
                number=number,
                source_path=source.source_path,
                section=source.section,
                snippet=snippet,
                vector_score=source.vector_score,
            )
        )
    text, _ = redact(out.text)
    return Answer(question=question, found=True, text=text, citations=citations)


async def answer_async(question: str, settings: Settings, model: Model | None = None) -> Answer:
    question = validate_question(question)
    hits = await asyncio.to_thread(search, question, settings.answer_top_k, settings)
    return await answer_from_hits(question, hits, settings.answer_min_score, model=model)
