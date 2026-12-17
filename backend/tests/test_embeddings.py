import math

import pytest

from app.config import Settings
from app.embeddings import EMBEDDING_DIM, LocalHashEmbedder, get_embedder, to_pgvector


def _cosine(a, b):
    return sum(x * y for x, y in zip(a, b))  # both vectors are already unit length


def test_vector_has_fixed_dimension_and_unit_length():
    vector = LocalHashEmbedder().embed("Refund worker runs every minute.")
    assert len(vector) == EMBEDDING_DIM == 1024
    assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0, rel_tol=1e-9)


def test_same_text_gives_same_vector_across_runs():
    # Python's built-in hash() changes per process; we use blake2b so this holds.
    first = LocalHashEmbedder().embed("escalation matrix for payments")
    second = LocalHashEmbedder().embed("escalation matrix for payments")
    assert first == second


def test_related_text_scores_higher_than_unrelated_text():
    e = LocalHashEmbedder()
    question = e.embed("How often does the refund worker run?")
    related = e.embed("Refunds are processed by the refund worker every 1 minute.")
    unrelated = e.embed("Office parking is on the third floor, near the lift lobby.")
    assert _cosine(question, related) > _cosine(question, unrelated)


def test_text_without_words_gives_zero_vector():
    vector = LocalHashEmbedder().embed("the and of to")  # all stopwords
    assert all(v == 0.0 for v in vector)


def test_to_pgvector_format():
    text = to_pgvector([0.5, -0.25])
    assert text == "[0.5,-0.25]"


def test_bedrock_is_not_built_yet():
    with pytest.raises(NotImplementedError):
        get_embedder(Settings(_env_file=None, embedding_provider="bedrock"))
