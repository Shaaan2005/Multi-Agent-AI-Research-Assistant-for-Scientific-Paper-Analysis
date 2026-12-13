"""Okapi BM25 over an inverted index — implemented from scratch with numpy.

score(q, d) = sum_{t in q} idf(t) * tf(t,d) * (k1 + 1) / (tf(t,d) + k1 * (1 - b + b * |d| / avgdl))
idf(t)      = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
"""
import json
from collections import Counter, defaultdict

import numpy as np

from .text import tokenize


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.postings = {}      # term -> (doc_ids int32[], tfs float32[])
        self.idf = {}
        self.doc_len = None
        self.avgdl = 0.0
        self.n_docs = 0

    # ------------------------------------------------------------------ build
    def fit(self, texts):
        tmp = defaultdict(lambda: ([], []))
        lens = []
        for doc_id, text in enumerate(texts):
            toks = tokenize(text)
            lens.append(len(toks))
            for term, tf in Counter(toks).items():
                ids, tfs = tmp[term]
                ids.append(doc_id); tfs.append(tf)
        self.n_docs = len(lens)
        self.doc_len = np.asarray(lens, dtype=np.float32)
        self.avgdl = float(self.doc_len.mean()) if self.n_docs else 0.0
        for term, (ids, tfs) in tmp.items():
            df = len(ids)
            self.idf[term] = float(np.log(1 + (self.n_docs - df + 0.5) / (df + 0.5)))
            self.postings[term] = (np.asarray(ids, dtype=np.int32), np.asarray(tfs, dtype=np.float32))
        return self

    # ------------------------------------------------------------------ query
    def scores(self, query: str) -> np.ndarray:
        """Dense score vector over all documents (0 for docs sharing no term)."""
        out = np.zeros(self.n_docs, dtype=np.float32)
        norm = self.k1 * (1 - self.b + self.b * self.doc_len / max(self.avgdl, 1e-9))
        for term, qtf in Counter(tokenize(query)).items():
            if term not in self.postings:
                continue
            ids, tfs = self.postings[term]
            out[ids] += qtf * self.idf[term] * tfs * (self.k1 + 1) / (tfs + norm[ids])
        return out

    def search(self, query: str, k: int = 10):
        s = self.scores(query)
        k = min(k, self.n_docs)
        top = np.argpartition(-s, k - 1)[:k] if k else []
        top = top[np.argsort(-s[top])]
        return [(int(i), float(s[i])) for i in top if s[i] > 0]

    def explain(self, query: str, doc_id: int) -> dict:
        """Per-term contribution to one document's score (for the UI's retrieval trace)."""
        norm = self.k1 * (1 - self.b + self.b * self.doc_len[doc_id] / max(self.avgdl, 1e-9))
        contrib = {}
        for term in set(tokenize(query)):
            if term not in self.postings:
                continue
            ids, tfs = self.postings[term]
            pos = np.searchsorted(ids, doc_id)
            if pos < len(ids) and ids[pos] == doc_id:
                tf = tfs[pos]
                contrib[term] = round(float(self.idf[term] * tf * (self.k1 + 1) / (tf + norm)), 3)
        return dict(sorted(contrib.items(), key=lambda kv: -kv[1]))

    # ------------------------------------------------------------------ persistence
    def save(self, path_prefix: str):
        terms = sorted(self.postings)
        offsets, all_ids, all_tfs = [0], [], []
        for t in terms:
            ids, tfs = self.postings[t]
            all_ids.append(ids); all_tfs.append(tfs); offsets.append(offsets[-1] + len(ids))
        np.savez_compressed(path_prefix + ".npz",
                            ids=np.concatenate(all_ids), tfs=np.concatenate(all_tfs).astype(np.uint16),
                            offsets=np.asarray(offsets, dtype=np.int64), doc_len=self.doc_len)
        with open(path_prefix + ".json", "w", encoding="utf-8") as f:
            json.dump({"k1": self.k1, "b": self.b, "terms": terms,
                       "idf": [self.idf[t] for t in terms]}, f)

    @classmethod
    def load(cls, path_prefix: str):
        with open(path_prefix + ".json", encoding="utf-8") as f:
            meta = json.load(f)
        arr = np.load(path_prefix + ".npz")
        self = cls(meta["k1"], meta["b"])
        ids, tfs, off = arr["ids"], arr["tfs"].astype(np.float32), arr["offsets"]
        for i, t in enumerate(meta["terms"]):
            self.postings[t] = (ids[off[i]:off[i + 1]], tfs[off[i]:off[i + 1]])
            self.idf[t] = meta["idf"][i]
        self.doc_len = arr["doc_len"]
        self.n_docs = len(self.doc_len)
        self.avgdl = float(self.doc_len.mean())
        return self
