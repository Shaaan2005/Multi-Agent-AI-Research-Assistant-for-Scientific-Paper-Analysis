"""Latent Semantic Analysis: TF-IDF + our own randomized truncated SVD (Halko et al., 2011).

Gives every chunk a dense k-dimensional "concept" vector so that a query can match a chunk
that uses different words for the same idea (e.g. 'fine-tuning cost' vs 'trainable parameters').
Only numpy + scipy.sparse matrix storage are used; the SVD algorithm itself is written here.
"""
import json
from collections import Counter

import numpy as np
from scipy import sparse

from .text import tokenize


def randomized_svd(X, k: int, oversample: int = 20, n_iter: int = 4, seed: int = 42):
    """Truncated SVD of a (sparse) matrix X ~= U diag(S) Vt via random projection + power iteration."""
    rng = np.random.default_rng(seed)
    n_cols = X.shape[1]
    omega = rng.standard_normal((n_cols, k + oversample)).astype(np.float32)
    Y = X @ omega                                   # sample the range of X
    Q, _ = np.linalg.qr(Y)
    for _ in range(n_iter):                         # power iterations sharpen the spectrum
        Z, _ = np.linalg.qr(X.T @ Q)
        Q, _ = np.linalg.qr(X @ Z)
    B = (X.T @ Q).T                                 # small (k+p) x n_cols matrix
    Ub, S, Vt = np.linalg.svd(B, full_matrices=False)
    U = Q @ Ub
    return U[:, :k], S[:k], Vt[:k]


class LSAIndex:
    def __init__(self, n_components: int = 192, max_vocab: int = 20000, min_df: int = 2, max_df: float = 0.4):
        self.k, self.max_vocab, self.min_df, self.max_df = n_components, max_vocab, min_df, max_df
        self.vocab, self.idf, self.components, self.doc_vecs = {}, None, None, None

    def _tfidf(self, token_lists):
        rows, cols, vals = [], [], []
        for r, toks in enumerate(token_lists):
            for t, c in Counter(toks).items():
                j = self.vocab.get(t)
                if j is not None:
                    rows.append(r); cols.append(j); vals.append(1.0 + np.log(c))   # sublinear tf
        X = sparse.csr_matrix((np.asarray(vals, dtype=np.float32), (rows, cols)),
                              shape=(len(token_lists), len(self.vocab)))
        X = X.multiply(self.idf[None, :]).tocsr()
        norms = np.sqrt(np.asarray(X.multiply(X).sum(axis=1)).ravel()) + 1e-9
        return sparse.diags(1.0 / norms) @ X

    def fit(self, texts):
        token_lists = [tokenize(t) for t in texts]
        n = len(token_lists)
        df = Counter()
        for toks in token_lists:
            df.update(set(toks))
        keep = [(t, c) for t, c in df.items() if c >= self.min_df and c / n <= self.max_df]
        keep.sort(key=lambda tc: -tc[1])
        keep = keep[: self.max_vocab]
        self.vocab = {t: i for i, (t, _) in enumerate(keep)}
        self.idf = np.asarray([np.log((1 + n) / (1 + c)) + 1 for _, c in keep], dtype=np.float32)
        X = self._tfidf(token_lists)
        U, S, Vt = randomized_svd(X, self.k)
        self.components = Vt.astype(np.float32)                    # k x V  (concept directions)
        self.doc_vecs = self._normalise(U * S)                     # n x k
        self.explained = float((S ** 2).sum() / X.multiply(X).sum())
        return self

    @staticmethod
    def _normalise(M):
        return (M / (np.linalg.norm(M, axis=1, keepdims=True) + 1e-9)).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        q = self._tfidf([tokenize(query)])
        v = np.asarray(q @ self.components.T).ravel()
        return v / (np.linalg.norm(v) + 1e-9)

    def search(self, query: str, k: int = 10):
        s = self.doc_vecs @ self.embed_query(query)
        top = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in top]

    def save(self, path_prefix: str):
        np.savez_compressed(path_prefix + ".npz", components=self.components.astype(np.float16),
                            doc_vecs=self.doc_vecs.astype(np.float16), idf=self.idf)
        with open(path_prefix + ".json", "w", encoding="utf-8") as f:
            json.dump({"k": self.k, "vocab": sorted(self.vocab, key=self.vocab.get),
                       "explained": getattr(self, "explained", None)}, f)

    @classmethod
    def load(cls, path_prefix: str):
        with open(path_prefix + ".json", encoding="utf-8") as f:
            meta = json.load(f)
        arr = np.load(path_prefix + ".npz")
        self = cls(meta["k"])
        self.vocab = {t: i for i, t in enumerate(meta["vocab"])}
        self.idf = arr["idf"].astype(np.float32)
        self.components = arr["components"].astype(np.float32)
        self.doc_vecs = arr["doc_vecs"].astype(np.float32)
        self.explained = meta.get("explained")
        return self
