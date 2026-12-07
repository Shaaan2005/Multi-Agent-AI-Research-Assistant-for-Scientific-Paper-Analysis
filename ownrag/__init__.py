"""OwnRAG — the project's own Retrieval-Augmented Generation engine.

Modules
  text      cleaning, tokenisation, stemming, section detection, chunking
  bm25      Okapi BM25 inverted index (lexical retrieval)
  lsa       TF-IDF + randomized SVD (latent semantic retrieval)
  dense     exact cosine index over bge-small sentence embeddings (neural retrieval)
  pipeline  hybrid retrieval with RRF fusion, MMR diversification and grounded prompting
"""
from .pipeline import OwnRAG, rrf, mmr, MODES, DEFAULT_MODE  # noqa: F401

import threading as _threading

_shared = None
_lock = _threading.Lock()


def get_shared() -> "OwnRAG":
    """Process-wide singleton so every Streamlit page and session shares one loaded index."""
    global _shared
    with _lock:
        if _shared is None:
            _shared = OwnRAG()
    return _shared
