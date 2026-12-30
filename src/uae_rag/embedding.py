"""Turns text into vectors with multilingual-e5-small, on the processor."""

from pathlib import Path

import numpy as np
import numpy.typing as npt
import onnxruntime as ort
from tokenizers import Tokenizer, Truncation

from uae_rag.download import fetch
from uae_rag.models import ROOT

Vectors = npt.NDArray[np.float32]

MODEL = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
WEIGHTS = "model_qint8_avx512_vnni.onnx"  # 8-bit version; it also runs without AVX-512
FILES = {
    WEIGHTS: "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
FOLDER = ROOT / "models" / "multilingual-e5-small"
MAX_TOKENS = 512
THREADS = 4


def download_model(folder: Path = FOLDER) -> None:
    """Fetch the model files that are missing or damaged."""
    for name, sha256 in FILES.items():
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/onnx/{name}"
        fetch(url, folder / name, sha256)


class E5Embedder:
    """Vectors of length 1, so that a dot product is the cosine similarity."""

    def __init__(self, folder: Path = FOLDER) -> None:
        for name in FILES:
            if not (folder / name).exists():
                raise FileNotFoundError(
                    f"{folder / name} is missing. Run: uv run python -m uae_rag.index"
                )
        options = ort.SessionOptions()
        options.intra_op_num_threads = THREADS
        options.inter_op_num_threads = 1
        self._session = ort.InferenceSession(
            str(folder / WEIGHTS), options, providers=["CPUExecutionProvider"]
        )
        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json")).compile()

    def _embed(self, text: str) -> Vectors:
        # One text at a time: the 8-bit model scales its numbers over the whole batch, so the
        # vector of a text would otherwise depend on the texts next to it.
        # encode_special_tokens: "</s>" typed in a question is plain text, not a control mark.
        encoding = self._tokenizer.encode(
            text, truncation=Truncation(MAX_TOKENS), encode_special_tokens=True
        )
        ids = np.array([encoding.ids], dtype=np.int64)
        inputs = {
            "input_ids": ids,
            "attention_mask": np.ones_like(ids),
            "token_type_ids": np.zeros_like(ids),
        }
        tokens = self._session.run(None, inputs)[0][0]
        mean = tokens.mean(axis=0)
        vector: Vectors = (mean / np.linalg.norm(mean)).astype(np.float32)
        return vector

    # The model was trained with these two prefixes; see its model card.
    def passages(self, texts: list[str]) -> Vectors:
        return np.stack([self._embed(f"passage: {text}") for text in texts])

    def question(self, text: str) -> Vectors:
        return self._embed(f"query: {text}")
