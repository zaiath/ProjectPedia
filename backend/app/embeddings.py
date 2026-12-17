"""Turn text into fixed-length vectors.

LocalHashEmbedder is a feature-hashing embedder: it needs no model and no cloud account.
Each word and each pair of neighbouring words is hashed to one of 1024 buckets, with a
+1 or -1 sign. The vector is then scaled to length 1, so cosine similarity is a dot product.

It is much weaker than a learned model (it knows nothing about synonyms), which is why
the embedder sits behind get_embedder(): AWS Titan can replace it later without changing
the store or the search code.
"""

from __future__ import annotations

import hashlib
import math
import re

from app.config import Settings

EMBEDDING_DIM = 1024  # must match vector(1024) in app/schema.sql

_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a an and are as at be by do for from has have how i in is it its of on or "
    "that the their this to was what when where which who why will with you your".split()
)


class LocalHashEmbedder:
    name = "local-hash-1024"
    dim = EMBEDDING_DIM

    def embed(self, text: str) -> list[float]:
        tokens = [t for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]
        features = tokens + [f"{a} {b}" for a, b in zip(tokens, tokens[1:])]

        vector = [0.0] * self.dim
        for feature in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0.0:
            return vector  # no usable words: an all-zero vector
        return [v / norm for v in vector]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(text) for text in texts]


def get_embedder(settings: Settings) -> LocalHashEmbedder:
    if settings.embedding_provider == "local":
        return LocalHashEmbedder()
    raise NotImplementedError(
        "EMBEDDING_PROVIDER=bedrock is not built yet. Use 'local' for now."
    )


def to_pgvector(vector: list[float]) -> str:
    """Text form pgvector accepts, e.g. '[0.1,-0.2,...]'. Used with ::vector in SQL."""
    return "[" + ",".join(repr(float(v)) for v in vector) + "]"
