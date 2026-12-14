"""Dense neural retrieval: our own exact vector index over pre-computed sentence embeddings.

The encoder is the open BAAI/bge-small-en-v1.5 model (run locally through ONNX via `fastembed`);
the index, normalisation, storage and top-k search are ours. If the encoder package is not
installed the pipeline still works with BM25 + LSA.
"""
import numpy as np

ENCODER_NAME = "BAAI/bge-small-en-v1.5"
_encoder = None


def get_encoder():
    global _encoder
    if _encoder is None:
        from fastembed import TextEmbedding
        _encoder = TextEmbedding(model_name=ENCODER_NAME)
    return _encoder


def encoder_available() -> bool:
    try:
        import fastembed  # noqa: F401
        return True
    except Exception:
        return False


def embed_passages(texts, batch_size: int = 64) -> np.ndarray:
    vecs = np.asarray(list(get_encoder().passage_embed(list(texts), batch_size=batch_size)), dtype=np.float32)
    return vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-9)


def embed_query(text: str) -> np.ndarray:
    v = np.asarray(next(iter(get_encoder().query_embed([text]))), dtype=np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


class DenseIndex:
    """Exact (brute-force) cosine-similarity index. With ~10^4 chunks a matrix-vector
    product is faster than any approximate structure and has perfect recall."""

    def __init__(self, vectors: np.ndarray):
        self.vectors = vectors.astype(np.float32)

    def search_vec(self, qv: np.ndarray, k: int = 10):
        s = self.vectors @ qv
        k = min(k, len(s))
        top = np.argpartition(-s, k - 1)[:k]
        top = top[np.argsort(-s[top])]
        return [(int(i), float(s[i])) for i in top]

    def search(self, query: str, k: int = 10):
        return self.search_vec(embed_query(query), k)

    def save(self, path: str):
        np.save(path, self.vectors.astype(np.float16))

    @classmethod
    def load(cls, path: str):
        return cls(np.load(path).astype(np.float32))
