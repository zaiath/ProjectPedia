-- Runs once, when the database volume is first created.
-- pgvector stores the document chunk embeddings (M2).
CREATE EXTENSION IF NOT EXISTS vector;
