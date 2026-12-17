"""Split text into overlapping chunks that respect paragraphs where possible.

Rules:
- Paragraphs (separated by blank lines) are kept together when they fit.
- A paragraph longer than the limit is split by lines, then, if a single line is still too long, by characters.
- Consecutive chunks share about `overlap` characters, so an answer that straddles a boundary can still be found.
- Markdown headings (# ...) set the "section" label for the text that follows them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$")


@dataclass
class Chunk:
    index: int
    section: str
    text: str


def chunk_text(text: str, size: int = 800, overlap: int = 120) -> list[Chunk]:
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and smaller than size")

    # Pieces are capped so that (tail of previous chunk + space + piece) always fits in `size`.
    # The tail is at most `overlap` characters, so the piece gets size - overlap - 1.
    limit = size if overlap == 0 else size - overlap - 1
    if limit < 1:
        raise ValueError("overlap is too large for this chunk size")

    units = _units(text, limit)
    chunks: list[Chunk] = []
    buf = ""
    buf_section = ""

    for section, unit in units:
        if not buf:
            buf, buf_section = unit, section
        elif len(buf) + 1 + len(unit) <= size:
            buf = f"{buf}\n{unit}"
        else:
            chunks.append(Chunk(len(chunks), buf_section, buf))
            tail = _tail(buf, overlap)
            if tail and len(tail) + 1 + len(unit) <= size:
                buf = f"{tail} {unit}"
            else:
                buf = unit
            buf_section = section

    if buf.strip():
        chunks.append(Chunk(len(chunks), buf_section, buf))
    return chunks


def _units(text: str, size: int) -> list[tuple[str, str]]:
    """Return (section, piece) pairs, where every piece is at most `size` characters."""
    section = ""
    units: list[tuple[str, str]] = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        for line in paragraph.splitlines():
            match = _HEADING.match(line.strip())
            if match:
                section = match.group(1)
        for piece in _pieces(paragraph, size):
            units.append((section, piece))
    return units


def _pieces(paragraph: str, size: int) -> list[str]:
    if len(paragraph) <= size:
        return [paragraph]
    pieces: list[str] = []
    current = ""
    for line in paragraph.splitlines():
        while len(line) > size:  # a single very long line: cut it by characters
            if current:
                pieces.append(current)
                current = ""
            pieces.append(line[:size])
            line = line[size:]
        if not current:
            current = line
        elif len(current) + 1 + len(line) <= size:
            current = f"{current}\n{line}"
        else:
            pieces.append(current)
            current = line
    if current:
        pieces.append(current)
    return pieces


def _tail(text: str, overlap: int) -> str:
    """The last `overlap` characters, starting at a word boundary."""
    if overlap == 0 or len(text) <= overlap:
        return "" if overlap == 0 else text
    tail = text[-overlap:]
    space = tail.find(" ")
    return tail[space + 1 :] if space != -1 else tail
