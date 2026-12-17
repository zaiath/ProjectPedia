-- projectPedia schema (M2). Safe to run more than once.
CREATE EXTENSION IF NOT EXISTS vector;

-- One row per file in the source folder, whatever its status.
CREATE TABLE IF NOT EXISTS documents (
    id           bigserial PRIMARY KEY,
    source_path  text        NOT NULL UNIQUE,      -- path relative to SOURCE_PATH, with forward slashes
    status       text        NOT NULL,             -- indexed | duplicate | failed | unsupported | excluded | skipped | removed
    reason       text        NOT NULL DEFAULT '',
    sha256       text        NOT NULL DEFAULT '',
    size_bytes   bigint      NOT NULL DEFAULT 0,
    modified_at  timestamptz,
    chars        integer     NOT NULL DEFAULT 0,
    redactions   integer     NOT NULL DEFAULT 0,
    indexed_at   timestamptz NOT NULL DEFAULT now()
);

-- Searchable pieces of indexed documents. Text is already redacted.
CREATE TABLE IF NOT EXISTS chunks (
    id           bigserial PRIMARY KEY,
    document_id  bigint      NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index  integer     NOT NULL,
    section      text        NOT NULL DEFAULT '',  -- nearest markdown heading, if any
    content      text        NOT NULL,
    embedding    vector(1024) NOT NULL,
    UNIQUE (document_id, chunk_index)
);

-- Keyword search (M2 keyword blend). Generated from content, so existing rows get it automatically.
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS tsv tsvector
    GENERATED ALWAYS AS (to_tsvector('english', content)) STORED;
CREATE INDEX IF NOT EXISTS chunks_tsv_gin ON chunks USING gin (tsv);

CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks (document_id);
CREATE INDEX IF NOT EXISTS documents_status_idx ON documents (status);
