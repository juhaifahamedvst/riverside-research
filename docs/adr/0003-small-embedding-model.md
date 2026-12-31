# 3. A small embedding model, inside our own program

Status: accepted, 13 January 2028

**Why we had to decide.** 49,562 pieces need a vector, and later each question, too. We have no graphics card.

**What we chose.** multilingual-e5-small, made smaller once more (int8, 118 MB), with onnxruntime. On our laptop, 6.4 pieces a second, so 2.2
hours for everything.

**What we didn't choose.** Qwen3-Embedding 0.6B. It's **better**: among 300 papers, the right one was in first place for all
18 practice questions, and with the small model for 16. But it needs 36 hours for one night shift. Each idea that changes the
pieces would cost another day and a half. With a graphics card, we'd decide the other way round.

**What we pay for it.** A new embedding model means a new night shift for everything. The program checks that the vectors in the
table and the model in the box belong together, and refuses to start if they don't.
