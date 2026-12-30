# 4. No index for the vectors

Status: accepted, 17 January 2028

**Why we had to decide.** Everybody builds an HNSW index for vectors. We did, too, and then questions didn't find papers
any more that had been in first place before.

**What we measured** (`scripts/try_index.py`). With all 49,562 vectors: exactly, in 18 milliseconds. With one
index, in 4, but only 60 percent of the right pieces are found. With one index for each language, in 2, and 85 percent.
An answer takes 40 seconds.

**What we chose.** No index. PostgreSQL compares the question with each of our 50,000 pieces, every time.

**What we didn't choose.** One index for all languages. An Arabic question starts among the Arabic papers. The English ones are
far away in the index, and it gives up before it has seen the best of them. One index for each language is better, but it still
loses some.

**What we pay for it.** It takes ten times as long if we have ten times as many papers. With half a million pieces, that's
a fifth of a second. Then we'll look at this page again.
