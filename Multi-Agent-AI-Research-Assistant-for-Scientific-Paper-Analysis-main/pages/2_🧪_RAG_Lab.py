"""RAG Lab: architecture, dataset card, evaluation results and a live retriever comparison."""
import json
import os
import sys

import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import research_assistant as ra  # noqa: E402
from ownrag import get_shared  # noqa: E402

st.set_page_config(page_title="RAG Lab · OwnRAG", page_icon="🧪", layout="wide")
ra.apply_theme(st)


@st.cache_resource(show_spinner="Loading OwnRAG indexes (BM25 + LSA + dense)…")
def load_rag():
    return get_shared()


rag = load_rag()
S = rag.stats
st.markdown("""
<div class="hero-container">
  <div class="hero-badge">🧪 HOW OUR RAG WORKS • HOW WELL IT WORKS</div>
  <h1 class="hero-title">RAG Lab</h1>
  <p class="hero-subtitle">The architecture of OwnRAG, the dataset it is built on, its measured retrieval quality,
  and a live side-by-side comparison of every retriever.</p>
</div>""", unsafe_allow_html=True)

tab_arch, tab_data, tab_eval, tab_live = st.tabs(
    ["🏗️ Architecture", "🗂️ Dataset card", "📊 Evaluation", "⚔️ Live retriever comparison"])

with tab_arch:
    st.graphviz_chart("""
digraph G {
  rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" fontname="Helvetica" fontsize=11
  color="#6366f1" fillcolor="#1e1b4b" fontcolor="#e0e7ff"]; edge [color="#94a3b8"];
  subgraph cluster_off { label="Offline: build our dataset + indexes"; fontcolor="#cbd5e1"; color="#334155";
    arxiv [label="117 curated\\narXiv papers"]; pdf [label="PDF text extraction\\n+ cleaning"];
    chunk [label="Section detection\\n+ sentence chunking\\n(page provenance)"];
    bm [label="BM25\\ninverted index"]; lsa [label="LSA\\nTF-IDF + own SVD"]; den [label="Dense vectors\\n(bge-small)"];
    arxiv -> pdf -> chunk; chunk -> bm; chunk -> lsa; chunk -> den; }
  subgraph cluster_on { label="Online: answer a question"; fontcolor="#cbd5e1"; color="#334155";
    q [label="Question" fillcolor="#312e81"]; rrf [label="Reciprocal\\nRank Fusion"]; cap [label="Per-paper cap\\n+ MMR diversity"];
    prompt [label="Grounded prompt\\nwith numbered evidence"]; llm [label="LLM (Groq/NVIDIA/OpenAI)\\nor extractive fallback"];
    ans [label="Answer with\\n[n] citations" fillcolor="#312e81"];
    q -> rrf [style=invis]; rrf -> cap -> prompt -> llm -> ans; }
  bm -> rrf; lsa -> rrf; den -> rrf; q -> bm [style=dashed]; q -> lsa [style=dashed]; q -> den [style=dashed];
}""", width="stretch")
    st.markdown("""
| Component | What we implemented | Why |
|---|---|---|
| **Chunker** | Section-heading detection (incl. small-caps), sentence-aware ~170-word chunks with ~35-word overlap, references stripped, page numbers kept | Chunks have one clear section and an exact page to cite |
| **BM25** | Okapi BM25 inverted index (k1 = 1.5, b = 0.75) with our tokenizer, stop-words and light stemmer | Exact technical terms, acronyms, dataset names |
| **LSA** | TF-IDF + randomized truncated SVD (Halko et al.) written in numpy, 192 concept dimensions | Matches synonyms without any neural model |
| **Dense** | Exact cosine index over bge-small-en-v1.5 embeddings | Paraphrased, natural-language questions |
| **Fusion** | Weighted Reciprocal Rank Fusion: score = Σ wᵢ / (60 + rankᵢ) | Combines retrievers without score calibration |
| **Diversity** | Max chunks per paper + Maximal Marginal Relevance (λ = 0.75) | Evidence from several papers, no near-duplicates |
| **Generation** | Numbered-evidence prompt, mandatory [n] citations, "Not found in the library" rule; extractive fallback with no API key | Grounded, verifiable answers |
| **Contextual headers** | Each chunk is indexed as *paper title + heading + text* | A chunk saying "our method" is still findable by name |
""")

with tab_data:
    st.subheader("AI Research Library: our own dataset")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Papers", S.get("n_papers")); c2.metric("Chunks", f"{S.get('n_chunks', 0):,}")
    c3.metric("Pages", f"{S.get('n_pages', 0):,}"); c4.metric("Avg chunk", f"{S.get('avg_chunk_words')} words")
    c5.metric("Years", f"{S.get('years', ['?', '?'])[0]}–{S.get('years', ['?', '?'])[1]}")
    a, b = st.columns(2)
    with a:
        st.markdown("**Papers per topic**")
        st.bar_chart(pd.Series(S.get("topics", {})).sort_values(), horizontal=True, color="#6366f1")
    with b:
        st.markdown("**Chunks per detected section**")
        st.bar_chart(pd.Series(S.get("sections", {})).sort_values(), horizontal=True, color="#38bdf8")
    years = pd.Series([p["year"] for p in rag.papers.values()]).value_counts().sort_index()
    st.markdown("**Papers per year**"); st.bar_chart(years, color="#a78bfa")
    st.markdown(f"""
**Index sizes:** BM25 vocabulary {S.get('bm25_terms', 0):,} terms · LSA vocabulary {S.get('lsa_vocab', 0):,} terms ×
{S.get('lsa_components')} components (captures {S.get('lsa_explained_variance', 0):.1%} of TF-IDF variance) ·
dense {(S.get('dense') or {}).get('dim', '–')}-d vectors.
See `DATASET.md` in the repository for the full dataset card (collection method, cleaning, licence, limitations).""")

with tab_eval:
    path = os.path.join(ROOT, "eval", "results.json")
    if not os.path.exists(path):
        st.info("Run `python scripts/evaluate.py` to produce evaluation results.")
    else:
        R = json.load(open(path, encoding="utf-8"))
        metric_cols = ["Hit@1", "Hit@5", "Recall@10", "MRR", "nDCG@10"]

        def results_table(res):
            df = pd.DataFrame([{"Retriever": r["label"], "Hit@1": r["hit@1"], "Hit@5": r["hit@5"],
                                "Recall@10": r["recall@10"], "MRR": r["mrr"], "nDCG@10": r["ndcg@10"],
                                "ms / query": r["latency_ms"]} for r in res.values()])
            st.dataframe(df.style.highlight_max(subset=metric_cols, color="#312e81").format(precision=3),
                         width="stretch", hide_index=True)

        st.success("**Key finding:** fusing our own **BM25 + LSA** indexes is the best configuration on both benchmarks. "
                   "On the hard benchmark, our corpus-trained LSA beats the general-purpose pretrained neural encoder "
                   "(bge-small) by a wide margin. Domain-specific retrieval wins on specialised research text, so "
                   "BM25 + LSA is the app's default.")
        st.subheader(f"A. Hand-written questions ({R['n_questions']})")
        st.caption("Questions written by us, each labelled with the paper(s) that answer it. They describe a paper's "
                   "main idea, so all retrievers score high: the paper's abstract usually matches closely.")
        results_table(R["results"])
        if "mpa" in R:
            st.subheader(f"B. Masked Passage Attribution ({R['mpa']['n_queries']} queries)")
            st.caption("Inverse-Cloze-style: a sentence is sampled from deep inside a paper (never the abstract) and "
                       "every chunk containing it is hidden; the retriever must identify the paper from its other "
                       "passages. Word overlap alone cannot solve it, so the retrievers separate clearly.")
            results_table(R["mpa"]["results"])
        chart = os.path.join(ROOT, "eval", "results_chart.png")
        if os.path.exists(chart):
            st.image(chart, width="stretch")
        gen_md = os.path.join(ROOT, "eval", "GENERATION_RESULTS.md")
        if os.path.exists(gen_md):
            st.subheader("C. Answer quality: does the generator stick to the evidence?")
            st.caption("Retrieval is only half of RAG. Here every answer is checked: is each cited sentence backed by "
                       "the chunk it cites, and are off-topic questions refused? Each safety layer is measured separately.")
            st.markdown(open(gen_md, encoding="utf-8").read().split("\n", 2)[2])
        with st.expander("Per-question results (rank of the first correct paper; 'miss' = not in top 100)"):
            pq = R["per_question_first_rank"]
            qs = {json.loads(l)["qid"]: json.loads(l)
                  for l in open(os.path.join(ROOT, "eval", "questions.jsonl"), encoding="utf-8")}
            rows = [{"Question": qs[q]["question"], **{m: (v if v else "miss") for m, v in ranks.items()}}
                    for q, ranks in pq.items() if q in qs]
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

with tab_live:
    q = st.text_input("Type a query to compare retrievers side by side",
                      value="training a retriever without labelled data")
    if q:
        modes = [m for m in ("bm25", "lsa", "dense", "bm25+lsa") if m in rag.available_modes]
        cols = st.columns(len(modes))
        for col, m in zip(cols, modes):
            hits, trace = rag.retrieve(q, k=5, mode=m, max_per_paper=1, use_mmr=False)
            col.markdown(f"**{m.upper()}** · {trace['latency_ms']} ms")
            for h in hits:
                col.markdown(f"{h['rank']}. {h['paper']['title'][:60]} *(p. {h['page_start']})*")
