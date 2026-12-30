"""Turn texts into 384 numbers each, with a small model that lives inside our own program.

No server and no graphics card: onnxruntime runs it on the processor. It knows about 100
languages, and texts with the same meaning lie close together, also across languages.
"""

from functools import lru_cache
from itertools import batched

import numpy as np
import onnxruntime
from huggingface_hub import hf_hub_download
from numpy.typing import NDArray
from tokenizers import Tokenizer

from research.settings import settings

MODEL = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
FILE = "onnx/model_qint8_avx512_vnni.onnx"  # small numbers (int8): 118 MB instead of 470
NAME = f"{MODEL}@{REVISION[:7]} int8"  # is written into the database, next to the vectors
SIZE = 384  # numbers for each text
LONGEST = 512  # tokens. The model doesn't see anything after that, and it doesn't complain


class Embedder:
    def __init__(self) -> None:
        file = hf_hub_download(MODEL, "tokenizer.json", revision=REVISION)
        self.tokenizer = Tokenizer.from_file(file).compile()
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = settings().embed_threads
        self.model = onnxruntime.InferenceSession(
            hf_hub_download(MODEL, FILE, revision=REVISION),
            options,
            providers=["CPUExecutionProvider"],
        )
        self.inputs = {one.name for one in self.model.get_inputs()}

    def length(self, text: str) -> int:
        return len(self.tokenizer.encode("passage: " + text).ids)

    def passages(self, texts: list[str]) -> NDArray[np.float32]:
        """Eight at a time, and texts of the same length together: short ones needn't wait."""
        result = np.zeros((len(texts), SIZE), np.float32)
        for some in batched(
            sorted(range(len(texts)), key=lambda i: len(texts[i])), 8, strict=False
        ):
            result[list(some)] = self._run(["passage: " + texts[i] for i in some])  # e5 wants it
        return result

    def question(self, text: str) -> NDArray[np.float32]:
        return np.asarray(self._run(["query: " + text])[0])

    def _run(self, texts: list[str]) -> NDArray[np.float32]:
        rows = [one.ids[:LONGEST] for one in self.tokenizer.encode_batch(texts)]
        ids = np.ones((len(rows), max(map(len, rows))), np.int64)  # 1 means "nothing here"
        real = np.zeros_like(ids)
        for number, row in enumerate(rows):
            ids[number, : len(row)], real[number, : len(row)] = row, 1
        feed = {"input_ids": ids, "attention_mask": real, "token_type_ids": np.zeros_like(ids)}
        words = self.model.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
        middle = (words * real[..., None]).sum(axis=1) / real.sum(axis=1, keepdims=True)
        length_one = middle / np.linalg.norm(middle, axis=1, keepdims=True)
        return np.asarray(length_one, np.float32)


@lru_cache
def embedder() -> Embedder:
    """One for each process: loading takes a second or two."""
    return Embedder()
