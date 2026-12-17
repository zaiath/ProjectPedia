import pytest

from app.ingest.chunk import chunk_text


def test_short_text_is_one_chunk():
    chunks = chunk_text("Refund worker runs every minute.", size=800, overlap=120)
    assert len(chunks) == 1
    assert chunks[0].index == 0
    assert chunks[0].text == "Refund worker runs every minute."


def test_long_text_is_split_within_the_limit():
    paragraphs = [f"Paragraph {i}. " + "The refund worker retries failed bank calls. " * 4 for i in range(40)]
    chunks = chunk_text("\n\n".join(paragraphs), size=400, overlap=60)
    assert len(chunks) > 5
    assert all(len(c.text) <= 400 for c in chunks)
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_consecutive_chunks_overlap():
    text = " ".join(f"word{i}" for i in range(400))
    chunks = chunk_text(text, size=200, overlap=40)
    assert len(chunks) > 2
    for before, after in zip(chunks, chunks[1:]):
        last_words = before.text.split()[-5:]
        first_words = after.text.split()[:20]
        assert set(last_words) & set(first_words), "neighbouring chunks should share words"


def test_very_long_single_line_is_cut():
    chunks = chunk_text("x" * 2500, size=800, overlap=0)
    assert all(len(c.text) <= 800 for c in chunks)
    assert sum(len(c.text) for c in chunks) == 2500


def test_markdown_heading_sets_the_section():
    # A chunk takes the heading in effect where it starts. Small size forces a split here.
    text = "# Routing\n- Port 8080 is used.\n\n## Auth\nSend the X-Api-Key header."
    chunks = chunk_text(text, size=40, overlap=0)
    assert [c.section for c in chunks] == ["Routing", "Auth"]


def test_blank_text_gives_no_chunks():
    assert chunk_text("   \n\n  ", size=800, overlap=120) == []


@pytest.mark.parametrize("size, overlap", [(0, 0), (100, 100), (100, -1)])
def test_bad_parameters_are_rejected(size, overlap):
    with pytest.raises(ValueError):
        chunk_text("text", size=size, overlap=overlap)
