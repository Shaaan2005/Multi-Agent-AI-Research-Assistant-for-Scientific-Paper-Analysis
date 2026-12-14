"""Build OwnRAG's three indexes from data/corpus/chunks.jsonl.

  data/index/bm25.{npz,json}  inverted index for Okapi BM25
  data/index/lsa.{npz,json}   TF-IDF vocabulary + SVD concept space + chunk vectors
  data/index/dense.npy        bge-small sentence embeddings of every chunk (float16)
  data/index/stats.json       corpus statistics shown in the app and the report

Run:  python scripts/build_index.py
"""
import json
import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles default to cp1252
import time
from collections import Counter

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ownrag.bm25 import BM25Index  # noqa: E402
from ownrag.lsa import LSAIndex  # noqa: E402
from ownrag import dense  # noqa: E402

CORPUS = os.path.join(ROOT, "data", "corpus")
INDEX = os.path.join(ROOT, "data", "index")


def main():
    os.makedirs(INDEX, exist_ok=True)
    papers = [json.loads(l) for l in open(os.path.join(CORPUS, "papers.jsonl"), encoding="utf-8")]
    chunks = [json.loads(l) for l in open(os.path.join(CORPUS, "chunks.jsonl"), encoding="utf-8")]
    # Index the text together with its paper title + section heading ("contextual chunk headers"):
    # a chunk that says "our method" becomes findable by the method's name.
    title = {p["id"]: p["title"] for p in papers}
    texts = [f"{title[c['paper_id']]}. {c['heading']}. {c['text']}" for c in chunks]
    print(f"{len(papers)} papers, {len(chunks)} chunks")

    t = time.time(); bm = BM25Index().fit(texts); bm.save(os.path.join(INDEX, "bm25"))
    print(f"BM25  : {len(bm.postings):,} terms, avg chunk length {bm.avgdl:.1f} tokens  ({time.time()-t:.1f}s)")

    t = time.time(); lsa = LSAIndex().fit(texts); lsa.save(os.path.join(INDEX, "lsa"))
    print(f"LSA   : vocab {len(lsa.vocab):,}, {lsa.k} components, explained variance {lsa.explained:.1%}  ({time.time()-t:.1f}s)")

    dense_info = None
    if dense.encoder_available():
        t = time.time()
        vecs = dense.embed_passages(texts)
        dense.DenseIndex(vecs).save(os.path.join(INDEX, "dense.npy"))
        dense_info = {"model": dense.ENCODER_NAME, "dim": int(vecs.shape[1])}
        print(f"Dense : {vecs.shape[0]:,} x {vecs.shape[1]} embeddings  ({time.time()-t:.1f}s)")
    else:
        print("Dense : fastembed not installed -> skipped")

    words = [len(c["text"].split()) for c in chunks]
    stats = {
        "n_papers": len(papers), "n_chunks": len(chunks),
        "n_pages": int(sum(p["n_pages"] for p in papers)),
        "n_words": int(sum(words)), "avg_chunk_words": round(float(np.mean(words)), 1),
        "years": [min(p["year"] for p in papers), max(p["year"] for p in papers)],
        "topics": dict(Counter(p["topic"] for p in papers)),
        "sections": dict(Counter(c["section"] for c in chunks)),
        "bm25_terms": len(bm.postings), "lsa_vocab": len(lsa.vocab), "lsa_components": lsa.k,
        "lsa_explained_variance": round(lsa.explained, 4), "dense": dense_info,
        "built": time.strftime("%Y-%m-%d"),
    }
    json.dump(stats, open(os.path.join(INDEX, "stats.json"), "w", encoding="utf-8"), indent=2)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
