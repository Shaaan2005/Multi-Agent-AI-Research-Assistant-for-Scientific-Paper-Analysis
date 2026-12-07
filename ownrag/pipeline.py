"""OwnRAG pipeline: hybrid retrieval (BM25 + LSA + dense) -> Reciprocal Rank Fusion -> MMR
diversification -> grounded prompt with numbered citations.

    query ──► BM25 (lexical) ──┐
          ├─► LSA (concepts) ──┼─► RRF fusion ─► per-paper cap ─► MMR ─► top-k chunks ─► LLM / extractive
          └─► Dense (neural) ──┘
"""
import json
import os
import re
import time

import numpy as np

from .bm25 import BM25Index
from .lsa import LSAIndex
from .text import tokenize, split_sentences
from . import dense as dense_mod

DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
# DEFAULT_MODE: best configuration on BOTH of our benchmarks (see eval/RESULTS.md)
DEFAULT_MODE = "bm25+lsa"
MODES = ("bm25+lsa", "hybrid", "bm25", "lsa", "dense", "bm25+dense")


def rrf(ranked_lists, weights=None, k: int = 60):
    """Reciprocal Rank Fusion (Cormack et al., 2009): score(d) = sum_i w_i / (k + rank_i(d))."""
    weights = weights or [1.0] * len(ranked_lists)
    fused = {}
    for w, lst in zip(weights, ranked_lists):
        for rank, (doc, _) in enumerate(lst):
            fused[doc] = fused.get(doc, 0.0) + w / (k + rank + 1)
    return sorted(fused.items(), key=lambda kv: -kv[1])


def mmr(candidates, vectors, query_vec, k: int, lam: float = 0.75):
    """Maximal Marginal Relevance: trade relevance against redundancy with already-picked chunks."""
    if not candidates:
        return []
    ids = [c for c, _ in candidates]
    V = vectors[ids]
    rel = V @ query_vec
    rel = (rel - rel.min()) / (rel.max() - rel.min() + 1e-9)
    prior = np.asarray([s for _, s in candidates], dtype=np.float32)
    prior = (prior - prior.min()) / (prior.max() - prior.min() + 1e-9)
    rel = 0.5 * rel + 0.5 * prior                    # blend fused rank with semantic relevance
    chosen, remaining = [], list(range(len(ids)))
    while remaining and len(chosen) < k:
        if chosen:
            red = (V[remaining] @ V[chosen].T).max(axis=1)
        else:
            red = np.zeros(len(remaining))
        score = lam * rel[remaining] - (1 - lam) * red
        best = remaining[int(np.argmax(score))]
        chosen.append(best); remaining.remove(best)
    return [(ids[i], float(candidates[i][1])) for i in chosen]


class OwnRAG:
    # Relative trust in each retriever when fusing. Fixed a priori (dense > BM25 > LSA, reflecting
    # published BEIR-style findings), NOT tuned on our evaluation questions, to avoid test-set leakage.
    FUSION_WEIGHTS = {"bm25": 1.0, "lsa": 0.6, "dense": 1.2}

    def __init__(self, data_dir: str = DEFAULT_DATA_DIR):
        self.data_dir = data_dir
        idx = os.path.join(data_dir, "index")
        self.papers = {}
        with open(os.path.join(data_dir, "corpus", "papers.jsonl"), encoding="utf-8") as f:
            for line in f:
                p = json.loads(line); self.papers[p["id"]] = p
        self.chunks = []
        with open(os.path.join(data_dir, "corpus", "chunks.jsonl"), encoding="utf-8") as f:
            for line in f:
                self.chunks.append(json.loads(line))
        self.bm25 = BM25Index.load(os.path.join(idx, "bm25"))
        self.lsa = LSAIndex.load(os.path.join(idx, "lsa"))
        self.dense = None
        dpath = os.path.join(idx, "dense.npy")
        if os.path.exists(dpath) and dense_mod.encoder_available():
            try:
                self.dense = dense_mod.DenseIndex.load(dpath)
                dense_mod.get_encoder()             # warm up / download model once
            except Exception:
                self.dense = None
        stats_path = os.path.join(idx, "stats.json")
        self.stats = json.load(open(stats_path, encoding="utf-8")) if os.path.exists(stats_path) else {}

    # ---------------------------------------------------------------- retrieval
    @property
    def available_modes(self):
        return [m for m in MODES if "dense" not in m or self.dense is not None]

    def retrieve(self, query: str, k: int = 6, mode: str = DEFAULT_MODE, max_per_paper: int = 2,
                 paper_filter=None, use_mmr: bool = True, exclude=None):
        """Return (hits, trace). Each hit is a chunk dict plus 'score', 'rank', 'sources'."""
        t0 = time.perf_counter()
        pool = max(200, k * 8)   # wide pool so the per-paper cap still leaves k distinct papers
        trace = {"query": query, "mode": mode, "query_terms": tokenize(query), "stages": {}}
        # mode: 'bm25' | 'lsa' | 'dense' | 'hybrid' (all available) | a combination like 'bm25+dense'
        comps = {"bm25", "lsa", "dense"} if mode == "hybrid" else set(mode.split("+"))
        if "dense" in comps and self.dense is None:
            if mode != "hybrid":
                raise RuntimeError("Dense encoder not available; use bm25, lsa or hybrid.")
            comps.discard("dense")
        lists = {}
        if "bm25" in comps:
            lists["bm25"] = self.bm25.search(query, pool)
        if "lsa" in comps:
            lists["lsa"] = self.lsa.search(query, pool)
        qv = None
        if "dense" in comps:
            qv = dense_mod.embed_query(query)
            lists["dense"] = self.dense.search_vec(qv, pool)
        if exclude:                                  # hidden chunks (used by the masked-passage benchmark)
            lists = {n: [(i, s) for i, s in lst if i not in exclude] for n, lst in lists.items()}
        for name, lst in lists.items():
            trace["stages"][name] = [(i, round(s, 4)) for i, s in lst[:10]]

        if len(lists) > 1:
            names = list(lists)
            fused = rrf([lists[n] for n in names], [self.FUSION_WEIGHTS[n] for n in names])
        else:
            fused = next(iter(lists.values()))

        if paper_filter:
            fused = [(i, s) for i, s in fused if self.chunks[i]["paper_id"] in paper_filter]

        # cap chunks per paper so one long paper cannot flood the context
        capped, per_paper = [], {}
        for i, s in fused:
            pid = self.chunks[i]["paper_id"]
            if per_paper.get(pid, 0) < max_per_paper:
                capped.append((i, s)); per_paper[pid] = per_paper.get(pid, 0) + 1
            if len(capped) >= k * 3:
                break

        if use_mmr and len(lists) > 1:
            vecs, qvec = (self.dense.vectors, qv) if qv is not None else (self.lsa.doc_vecs, self.lsa.embed_query(query))
            final = mmr(capped, vecs, qvec, k)
        else:
            final = capped[:k]

        rank_of = {name: {d: r + 1 for r, (d, _) in enumerate(lst)} for name, lst in lists.items()}
        hits = []
        for rank, (i, s) in enumerate(final, 1):
            c = dict(self.chunks[i])
            c.update(chunk_index=i, score=round(s, 5), rank=rank,
                     sources={n: rank_of[n].get(i) for n in lists},
                     paper=self.papers.get(c["paper_id"], {}))
            hits.append(c)
        trace["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        return hits, trace

    def rank_papers(self, query: str, mode: str = DEFAULT_MODE, depth: int = 100, exclude=None):
        """Paper-level ranking (best chunk per paper), used by the evaluation."""
        hits, _ = self.retrieve(query, k=depth, mode=mode, max_per_paper=1, use_mmr=False, exclude=exclude)
        return [h["paper_id"] for h in hits]

    # ---------------------------------------------------------------- answerability gate
    # Calibrated on our 80 in-domain questions + 10 *calibration* off-topic questions only;
    # the 15 *test* off-topic questions in eval/offtopic_questions.jsonl were never used to choose them.
    GATE_MIN_DF = 10          # a query word "belongs" to our corpus if it occurs in >= 10 chunks
    GATE_HARD_COVERAGE = 0.5  # below this share of corpus words: refuse
    GATE_SOFT_COVERAGE = 0.7  # below this AND weak semantic match: refuse
    GATE_MIN_LSA = 0.6

    def answerability(self, query: str) -> dict:
        """Decide, before calling any LLM, whether our library can plausibly answer `query`.

        coverage = share of the query's content words that occur in >= GATE_MIN_DF chunks
        lsa_top  = best cosine similarity between the query and any chunk in LSA concept space
        """
        toks = [t for t in dict.fromkeys(tokenize(query)) if not t.isdigit()]
        known = [t for t in toks if t in self.bm25.postings and len(self.bm25.postings[t][0]) >= self.GATE_MIN_DF]
        coverage = len(known) / len(toks) if toks else 0.0
        lsa_top = float((self.lsa.doc_vecs @ self.lsa.embed_query(query)).max()) if toks else 0.0
        if coverage < self.GATE_HARD_COVERAGE:
            ok, reason = False, "most query words never appear in our corpus"
        elif coverage < self.GATE_SOFT_COVERAGE and lsa_top < self.GATE_MIN_LSA:
            ok, reason = False, "few corpus words and no strong semantic match"
        else:
            ok, reason = True, "in scope"
        return {"answerable": ok, "coverage": round(coverage, 3), "lsa_top": round(lsa_top, 3), "reason": reason,
                "unknown_terms": [t for t in toks if t not in known]}

    # ---------------------------------------------------------------- generation
    @staticmethod
    def cite_label(hit) -> str:
        p = hit["paper"]
        first = (p.get("authors") or ["Unknown"])[0].split()[-1]
        pages = f"p. {hit['page_start']}" if hit["page_start"] == hit["page_end"] else f"pp. {hit['page_start']}-{hit['page_end']}"
        return f"{first} et al., {p.get('year', '')} — {p.get('title', '')[:70]}, {pages}"

    def build_prompt(self, question: str, hits):
        ctx = "\n\n".join(f"[{h['rank']}] ({self.cite_label(h)}; section: {h['section']})\n{h['text']}" for h in hits)
        system = ("You are the Library Answer Agent of a research assistant. Answer ONLY from the numbered "
                  "excerpts, which come from our curated corpus of research papers. Cite every claim with its "
                  "excerpt number in square brackets, e.g. [2] or [1][3]. Never use outside knowledge. "
                  "If and only if NONE of the excerpts is relevant to the question, reply with exactly this one "
                  "line and nothing else: 'Not found in the library.' Otherwise never write that phrase. "
                  "Be precise, technical and concise (max ~200 words). When excerpts come from different "
                  "papers, compare them.")
        user = f"Question: {question}\n\nExcerpts:\n{ctx}\n\nAnswer with citations:"
        return system, user

    NOT_FOUND = "Not found in the library."

    @classmethod
    def finalize_answer(cls, answer: str, hits):
        """Citation guard applied to every generated answer before it is shown.

        - a stray 'Not found in the library.' next to real cited content is removed;
        - an answer with no valid [n] citation is NOT shown as fact: it becomes NOT_FOUND.
        Returns (answer, status) with status in {'grounded', 'refused', 'blocked_uncited'}.
        """
        text = (answer or "").strip()
        valid = [n for n in cls.used_citations(text) if 1 <= n <= len(hits)]
        if not valid:
            refused = text.lower().startswith(cls.NOT_FOUND.lower()[:-1])
            return cls.NOT_FOUND, ("refused" if refused else "blocked_uncited")
        cleaned = re.sub(r"\s*\(?not found in the library\.?\)?\s*$", "", text, flags=re.I).strip()
        cleaned = re.sub(r"^\s*not found in the library\.?\s*", "", cleaned, flags=re.I).strip()
        return cleaned, "grounded"

    @staticmethod
    def extractive_answer(question: str, hits, n_sentences: int = 4) -> str:
        """No-LLM fallback: pick the sentences with highest query-term overlap, keep citations."""
        q = set(tokenize(question))
        scored = []
        for h in hits:
            for s in split_sentences(h["text"]):
                s = re.sub(r"\s*\[\d+(?:[,–-]\s*\d+)*\]", "", s)   # drop the paper's own "[12]" refs
                toks = tokenize(s)
                if len(toks) < 5:
                    continue
                overlap = len(q & set(toks)) / (len(q) ** 0.5 + 1e-9)
                scored.append((overlap - 0.02 * h["rank"], s, h["rank"]))
        scored.sort(key=lambda x: -x[0])
        picked, seen = [], set()
        for sc, s, r in scored:
            key = s[:60]
            if sc <= 0 or key in seen:
                continue
            seen.add(key); picked.append(f"{s} [{r}]")
            if len(picked) >= n_sentences:
                break
        return " ".join(picked) if picked else "Not found in the library."

    @staticmethod
    def used_citations(answer: str):
        return sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer)})
