"""
Shared embedding shim for IP-Sakti.
Imported by both ingest.py and retriever.py.

fastembed >= 0.6 changed multilingual-e5-large to mean pooling without
normalization (norm ~30). This shim L2-normalizes every vector so cosine
space works correctly.
"""
from __future__ import annotations
import os
import numpy as np
from fastembed import TextEmbedding


def _providers() -> list[str]:
    """EMBEDDING_DEVICE=auto (default) uses CUDA when onnxruntime-gpu is installed,
    otherwise CPU. GPU and CPU produce the same vectors (same ONNX model)."""
    device = os.getenv("EMBEDDING_DEVICE", "auto").lower()
    if device != "cpu":
        try:
            import onnxruntime as ort
            if "CUDAExecutionProvider" in ort.get_available_providers():
                if hasattr(ort, "preload_dlls"):
                    ort.preload_dlls()  # load CUDA/cuDNN from the nvidia-* pip packages
                return ["CUDAExecutionProvider", "CPUExecutionProvider"]
        except Exception:
            pass
    return ["CPUExecutionProvider"]


class FastEmbedEmbeddings:
    def __init__(self, model_name: str):
        self._model_name = model_name
        self._m = TextEmbedding(model_name, providers=_providers())
        self._assert_normalized()

    @staticmethod
    def _normalize(vecs: list) -> list:
        arr = np.array(vecs, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return (arr / norms).tolist()

    def _assert_normalized(self) -> None:
        test_vec = self.embed_query("query: normalization self-test")
        norm = float(np.linalg.norm(test_vec))
        if abs(norm - 1.0) > 1e-3:
            raise RuntimeError(
                f"[embeddings] Normalization assertion failed: norm={norm:.6f} "
                f"(expected 1.0 +/- 0.001). Model: {self._model_name}"
            )

    def embed_documents(self, texts: list) -> list:
        prefixed = [f"passage: {t}" for t in texts]
        raw = [
            v.tolist() if hasattr(v, "tolist") else list(v)
            for v in self._m.embed(prefixed, batch_size=32)
        ]
        return self._normalize(raw)

    def embed_query(self, text: str) -> list:
        prefixed = f"query: {text}"
        vec = next(iter(self._m.embed([prefixed])))
        raw = vec.tolist() if hasattr(vec, "tolist") else list(vec)
        return self._normalize([raw])[0]
