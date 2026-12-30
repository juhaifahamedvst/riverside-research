-- The papers, and the pieces in which we search. A piece without an embedding is still to do.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE papers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number text NOT NULL UNIQUE,      -- DOAJ's number, or upload:<fingerprint of the file>
    title text NOT NULL,
    authors text[] NOT NULL DEFAULT '{}',
    journal text NOT NULL DEFAULT '',
    year int NOT NULL DEFAULT 0,
    link text NOT NULL DEFAULT '',
    language text NOT NULL CHECK (language IN ('en', 'ar')),
    room text,                        -- NULL: for everybody. Otherwise only for this reading room
    fingerprint text NOT NULL,        -- changes when the text changes
    state text NOT NULL DEFAULT 'ready',
    added timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE pieces (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    paper bigint NOT NULL REFERENCES papers ON DELETE CASCADE,
    part int NOT NULL,
    page int,                         -- only for uploaded files
    room text,                        -- copied from the paper, so the rule below needs no join
    language text NOT NULL,
    body text NOT NULL,
    words tsvector NOT NULL GENERATED ALWAYS AS (
        CASE WHEN language = 'ar' THEN to_tsvector('arabic', body)
             ELSE to_tsvector('english', body) END) STORED,
    embedding halfvec(384),           -- 776 bytes instead of 1,544, and just as good here
    UNIQUE (paper, part)
);
CREATE INDEX pieces_todo ON pieces (id) WHERE embedding IS NULL;  -- tiny, and gone when done

CREATE TABLE facts (name text PRIMARY KEY, value text NOT NULL);  -- which model made the vectors
