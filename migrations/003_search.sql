-- Built after the first big load: that's much faster than growing it with each paper.
CREATE INDEX pieces_near ON pieces USING hnsw (embedding halfvec_cosine_ops);
CREATE INDEX pieces_words ON pieces USING gin (words);
