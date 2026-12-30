# 1. The vectors live in PostgreSQL, next to the papers

Status: accepted, 11 January 2028

**Why we had to decide.** The search needs vectors, words, the year, and the rights of each reading room, all in one question.

**What we chose.** One PostgreSQL 19 with pgvector 1.0. The rights are a rule in the database (row-level security).

**What we didn't choose.** A database only for vectors, such as Qdrant. It's quicker with a hundred million pieces. We've got
50,000. We'd have to keep two stores equal, and to check the rights in two places.

**What we pay for it.** The search reads all pieces, each time (see 4). If we ever pass a few hundred thousand, we'll look at this page again.
