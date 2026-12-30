# 3. A small embedding model, inside our own program

Status: accepted, 13 January 2028

**Why we had to decide.** 49,562 pieces need a vector, and later each question, too. We have no graphics card.

**What we chose.** multilingual-e5-small, made smaller once more (int8, 118 MB), with onnxruntime. About six pieces a second.

**What we didn't choose.** Qwen3-Embedding 0.6B. It needs more than a day on our laptop, and this one needs an evening.

**What we pay for it.** A new embedding model means a new night shift for everything. The program checks that the vectors in the
table and the model in the box belong together, and refuses to start if they don't.
