-- How many pieces have this word? A rare word says much more about a question than a common one.
-- Only words from public papers are counted, or the numbers would tell something about the rooms.
CREATE TABLE word_counts (
    language text NOT NULL,
    word text NOT NULL,
    pieces int NOT NULL,
    PRIMARY KEY (language, word)
);
GRANT SELECT ON word_counts TO helper;
GRANT SELECT, INSERT, DELETE ON word_counts TO night;
