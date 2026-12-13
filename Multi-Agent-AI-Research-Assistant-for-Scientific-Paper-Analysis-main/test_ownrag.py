"""Unit tests for OwnRAG components, checked against reference formulas / libraries.

Run:  python test_ownrag.py        (or: python -m pytest test_ownrag.py)
"""
import math
import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles default to cp1252

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ownrag.text import tokenize, stem, chunk_document, detect_heading, canonical_section, clean_text  # noqa: E402
from ownrag.bm25 import BM25Index  # noqa: E402
from ownrag.lsa import LSAIndex, randomized_svd  # noqa: E402
from ownrag.pipeline import rrf, mmr  # noqa: E402

DOCS = [
    "Low-rank adaptation freezes the pretrained weights and trains small rank decomposition matrices.",
    "Dense passage retrieval trains a dual encoder for questions and passages with in-batch negatives.",
    "BM25 is a strong lexical baseline for retrieval across many heterogeneous benchmarks.",
    "Chain of thought prompting elicits step by step reasoning in large language models.",
    "Adapters insert small bottleneck layers between transformer layers for parameter efficient tuning.",
]


def test_tokenizer_and_stemmer():
    assert stem("retrieval") == stem("retrieving") == stem("retrieved")
    assert stem("models") == "model"
    toks = tokenize("The fine-tuning of Models")
    assert "the" not in toks and "model" in toks and "finetun" in toks and "fine" in toks
    assert clean_text("eﬃcient re-\ntrieval") == "efficient retrieval"


def test_heading_detection():
    assert detect_heading("1 I NTRODUCTION") == "INTRODUCTION"
    assert detect_heading("3.2 Low-Rank Adaptation") == "Low-Rank Adaptation"
    assert detect_heading("Abstract") == "Abstract"
    assert detect_heading("We propose a new method for this task.") is None
    assert canonical_section("Experimental Setup") == "Experiments"
    assert canonical_section("Related Work") == "Related Work"


def test_chunker_keeps_provenance_and_drops_references():
    page1 = "Abstract\n" + "We study retrieval. " * 30 + "\n1 Introduction\n" + "Retrieval helps models. " * 60
    page2 = "2 Method\n" + "Our method uses BM25 scoring. " * 50 + "\nReferences\n[1] Some cited paper. " * 3
    chunks = chunk_document([page1, page2])
    assert chunks, "chunker produced nothing"
    assert {c["section"] for c in chunks} >= {"Abstract", "Introduction", "Method"}
    assert all("cited paper" not in c["text"] for c in chunks), "references were not stripped"
    assert any(c["page_start"] == 2 for c in chunks)
    assert all(len(c["text"].split()) <= 300 for c in chunks)


def test_bm25_matches_reference_formula():
    bm = BM25Index(k1=1.5, b=0.75).fit(DOCS)
    q = "lexical retrieval baseline"
    scores = bm.scores(q)
    # recompute by hand for every document
    toks = [tokenize(d) for d in DOCS]
    N, avgdl = len(DOCS), sum(map(len, toks)) / len(DOCS)
    for d, dt in enumerate(toks):
        ref = 0.0
        for t in set(tokenize(q)):
            df = sum(t in x for x in toks)
            if not df:
                continue
            idf = math.log(1 + (N - df + 0.5) / (df + 0.5))
            tf = dt.count(t)
            ref += idf * tf * 2.5 / (tf + 1.5 * (1 - 0.75 + 0.75 * len(dt) / avgdl))
        assert abs(scores[d] - ref) < 1e-4, (d, scores[d], ref)
    assert bm.search(q, 1)[0][0] == 2


def test_bm25_save_load_roundtrip(tmp="_bm25_test"):
    bm = BM25Index().fit(DOCS)
    bm.save(tmp)
    try:
        bm2 = BM25Index.load(tmp)
        assert np.allclose(bm.scores("dual encoder passages"), bm2.scores("dual encoder passages"))
    finally:
        for ext in (".npz", ".json"):
            os.remove(tmp + ext)


def test_randomized_svd_matches_numpy():
    rng = np.random.default_rng(0)
    A = rng.standard_normal((60, 8)) @ rng.standard_normal((8, 40))      # rank-8 matrix
    U, S, Vt = randomized_svd(A.astype(np.float32), k=8)
    S_ref = np.linalg.svd(A, compute_uv=False)[:8]
    assert np.allclose(S, S_ref, rtol=1e-3), (S, S_ref)
    assert np.allclose((U * S) @ Vt, A, atol=1e-3)


def test_lsa_finds_semantic_neighbour():
    lsa = LSAIndex(n_components=3, min_df=1, max_df=1.0).fit(DOCS * 3)
    top = lsa.search("bottleneck adapters tuning", 1)[0][0]
    assert top % len(DOCS) == 4


def test_rrf_and_mmr():
    fused = rrf([[(1, 9.0), (2, 8.0), (3, 7.0)], [(3, 0.9), (1, 0.8)]])
    assert fused[0][0] == 1                      # ranked high by both lists
    V = np.eye(4, dtype=np.float32); V[1] = V[0]  # docs 0 and 1 are duplicates
    picked = mmr([(0, 1.0), (1, 0.99), (2, 0.5)], V, np.array([1, 0, 0.3, 0], dtype=np.float32), k=2, lam=0.5)
    assert [p[0] for p in picked] == [0, 2], picked


def test_full_pipeline_if_index_built():
    root = os.path.dirname(os.path.abspath(__file__))
    if not os.path.exists(os.path.join(root, "data", "index", "bm25.json")):
        print("   (index not built; skipping pipeline test)")
        return
    from ownrag import OwnRAG
    rag = OwnRAG()
    hits, trace = rag.retrieve("low-rank adaptation of attention weights", k=5, mode="bm25+lsa")
    assert hits and hits[0]["paper"]["title"]
    assert any(h["paper_id"] == "2106.09685" for h in hits), [h["paper"]["title"] for h in hits]
    assert len({h["paper_id"] for h in hits}) >= 3          # per-paper cap gives diverse evidence
    system, user = rag.build_prompt("What is LoRA?", hits)
    assert "[1]" in user and "Not found in the library" in system
    assert rag.used_citations("LoRA freezes weights [1] and adds matrices [3].") == [1, 3]


def test_citation_guard():
    from ownrag.pipeline import OwnRAG
    hits = [{"text": "a"}, {"text": "b"}]
    ans, st = OwnRAG.finalize_answer("LoRA freezes weights [1].\n\nNot found in the library.", hits)
    assert st == "grounded" and ans == "LoRA freezes weights [1]."          # stray refusal line removed
    assert OwnRAG.finalize_answer("Vaccines train immunity.", hits) == (OwnRAG.NOT_FOUND, "blocked_uncited")
    assert OwnRAG.finalize_answer("It is shown in [7].", hits)[1] == "blocked_uncited"   # citation out of range
    assert OwnRAG.finalize_answer("Not found in the library.", hits) == (OwnRAG.NOT_FOUND, "refused")


def test_answerability_gate_if_index_built():
    root = os.path.dirname(os.path.abspath(__file__))
    if not os.path.exists(os.path.join(root, "data", "index", "bm25.json")):
        return
    from ownrag import get_shared
    rag = get_shared()
    for q in ("What is the recipe for chocolate cake?", "How do I knit a scarf for beginners?"):
        assert not rag.answerability(q)["answerable"], q
    for q in ("hallucination", "flash attention", "LoRA rank", "How does BM25 rank documents?"):
        assert rag.answerability(q)["answerable"], q


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"\nAll {len(tests)} OwnRAG tests passed.")
