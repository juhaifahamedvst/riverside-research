-- Who may read what. Three roles, and none of the programs is the owner of the tables.
CREATE TABLE readers (
    card text PRIMARY KEY,
    pin text NOT NULL,                -- an Argon2 fingerprint, never the PIN itself
    rooms text[] NOT NULL DEFAULT '{}',
    librarian boolean NOT NULL DEFAULT false
);

CREATE TABLE questions (
    ticket text PRIMARY KEY,
    reader text NOT NULL,             -- a pseudonym, not the card
    rooms text[] NOT NULL,            -- what this person could read when they asked
    question text NOT NULL,
    state text NOT NULL DEFAULT 'waiting',
    answer jsonb,
    asked timestamptz NOT NULL DEFAULT now(),
    done timestamptz
);
CREATE INDEX questions_asked ON questions (asked);

GRANT SELECT ON readers TO door;
GRANT SELECT, INSERT ON questions TO door;
GRANT SELECT, INSERT ON papers TO door;
GRANT SELECT, UPDATE, DELETE ON questions TO helper;
GRANT SELECT ON papers, pieces, facts TO helper;
GRANT SELECT, INSERT, UPDATE, DELETE ON papers, pieces, facts TO night;

ALTER TABLE pieces ENABLE ROW LEVEL SECURITY;
CREATE POLICY everybody_and_my_rooms ON pieces FOR SELECT TO helper USING (
    room IS NULL OR room = ANY (string_to_array(current_setting('app.rooms', true), ','))
);
CREATE POLICY night_shift ON pieces TO night USING (true) WITH CHECK (true);
