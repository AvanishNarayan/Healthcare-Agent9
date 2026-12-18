-- Documents: one row per document version (from document_register.csv)
CREATE TABLE IF NOT EXISTS documents (
    id             SERIAL PRIMARY KEY,
    document_id    TEXT NOT NULL,
    title          TEXT NOT NULL,
    owner          TEXT NOT NULL,
    version        TEXT NOT NULL,
    effective_date DATE NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('current', 'superseded', 'draft')),
    allowed_roles  TEXT[] NOT NULL,
    source_file    TEXT NOT NULL,
    UNIQUE (document_id, version)
);

-- Chunks: section-sized pieces of each document, searchable by meaning and by keyword
CREATE TABLE IF NOT EXISTS chunks (
    id            SERIAL PRIMARY KEY,
    document_pk   INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    section_title TEXT NOT NULL,
    content       TEXT NOT NULL,
    embedding     vector(768),
    tsv           tsvector GENERATED ALWAYS AS (
                      to_tsvector('english', coalesce(section_title, '') || ' ' || content)
                  ) STORED
);

CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);

-- Audit log: one row per question asked
CREATE TABLE IF NOT EXISTS audit_log (
    id                  SERIAL PRIMARY KEY,
    asked_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    user_id             TEXT NOT NULL,
    user_role           TEXT NOT NULL,
    question            TEXT NOT NULL,
    retrieved_chunk_ids INTEGER[] NOT NULL DEFAULT '{}',
    answer_type         TEXT NOT NULL,
    cited_chunk_ids     INTEGER[] NOT NULL DEFAULT '{}',
    model_name          TEXT,
    prompt_version      TEXT
);