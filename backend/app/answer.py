"""Turn search hits into a short, cited answer without an LLM (extractive mode).

How it works:
1. Keep the top hits whose vector score clears ANSWER_MIN_SCORE. If none do, the answer is "not found".
2. In each kept chunk, pick the sentence that shares the most words with the question.
3. Return those sentences as a list, each marked with the number of its source: [1], [2], ...

Guardrails in this file:
- Input: the question must be 3 to 500 characters after trimming.
- Output: every sentence passes through the identifier redaction again before it leaves the app.

A later milestone can replace step 2 with an LLM, behind the same Answer shape.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.config import Settings
from app.ingest.redact import redact
from app.search import Hit, search

MIN_QUESTION_CHARS = 3
MAX_QUESTION_CHARS = 500
NOT_FOUND_TEXT = "I could not find this in the indexed documents."

_STOPWORDS = {
    "the", "and", "for", "are", "was", "were", "what", "which", "who", "whom", "how", "when",
    "where", "why", "does", "did", "that", "this", "with", "from", "into", "about", "can", "you",
    "our", "your", "their", "its", "has", "have", "had", "not", "any", "all", "use", "get",
}
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_WORD = re.compile(r"[a-z0-9]+")
_MARKDOWN_PREFIX = re.compile(r"^\s*(?:#{1,6}\s+|[-*+]\s+)")


@dataclass
class Citation:
    number: int
    source_path: str
    section: str
    snippet: str
    vector_score: float


@dataclass
class Answer:
    question: str
    found: bool
    text: str
    citations: list[Citation] = field(default_factory=list)


def validate_question(question: str) -> str:
    cleaned = (question or "").strip()
    if len(cleaned) < MIN_QUESTION_CHARS:
        raise ValueError(f"question must be at least {MIN_QUESTION_CHARS} characters")
    if len(cleaned) > MAX_QUESTION_CHARS:
        raise ValueError(f"question must be at most {MAX_QUESTION_CHARS} characters")
    return cleaned


def _terms(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) > 2 and w not in _STOPWORDS}


def best_sentence(question: str, content: str) -> str:
    sentences = [_MARKDOWN_PREFIX.sub("", s).strip() for s in _SENTENCE_SPLIT.split(content)]
    sentences = [s for s in sentences if s]
    if not sentences:
        return ""
    wanted = _terms(question)
    # Most shared words wins; on a tie, the earlier sentence wins (max keeps the first maximum).
    return max(sentences, key=lambda s: len(wanted & _terms(s)))


def build_answer(question: str, hits: list[Hit], min_score: float) -> Answer:
    question = validate_question(question)
    kept = [h for h in hits if h.vector_score >= min_score]
    if not kept:
        return Answer(question=question, found=False, text=NOT_FOUND_TEXT)

    citations: list[Citation] = []
    seen: set[str] = set()
    for hit in kept:
        snippet, _ = redact(best_sentence(question, hit.content))
        if not snippet or snippet in seen:
            continue
        seen.add(snippet)
        citations.append(
            Citation(
                number=len(citations) + 1,
                source_path=hit.source_path,
                section=hit.section,
                snippet=snippet,
                vector_score=round(hit.vector_score, 3),
            )
        )

    if not citations:
        return Answer(question=question, found=False, text=NOT_FOUND_TEXT)

    text = "\n".join(f"- {c.snippet} [{c.number}]" for c in citations)
    return Answer(question=question, found=True, text=text, citations=citations)


def answer(question: str, settings: Settings) -> Answer:
    question = validate_question(question)
    hits = search(question, k=settings.answer_top_k, settings=settings)
    return build_answer(question, hits, settings.answer_min_score)
