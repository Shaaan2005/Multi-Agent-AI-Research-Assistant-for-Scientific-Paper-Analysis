"""Research Library: ask questions across our own curated corpus, answered by OwnRAG."""
import os
import re
import sys

import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import research_assistant as ra  # noqa: E402
from ownrag import get_shared  # noqa: E402

st.set_page_config(page_title="Research Library · OwnRAG", page_icon="📚", layout="wide")
ra.apply_theme(st)


@st.cache_resource(show_spinner="Loading OwnRAG indexes (BM25 + LSA + dense)…")
def load_rag():
    return get_shared()


def configure_llm():
    """Use the LLM chosen on the main page; otherwise the hosted Groq key; otherwise extractive mode."""
    cfg = st.session_state.get("llm_cfg")
    if cfg and cfg.get("api_key"):
        ra.CFG.update(cfg)
        return cfg["model"]
    key = os.environ.get("LLM_API_KEY", "")
    try:
        key = st.secrets.get("LLM_API_KEY", key)
    except Exception:
        pass
    if key:
        ra.CFG.update(base_url="https://api.groq.com/openai/v1", api_key=key, model="llama-3.3-70b-versatile")
        return "llama-3.3-70b-versatile (hosted)"
    ra.CFG.update(api_key="")
    return None


def highlight(text, query):
    """Bold every word in `text` that starts like a query word, in ONE pass (no nested ** markers)."""
    stems = sorted({w[:max(4, len(w) - 3)].lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9]{3,}", query)
                    if w.lower() not in STOP_HL}, key=len, reverse=True)[:12]
    if not stems:
        return text
    pattern = re.compile(r"(?i)\b((?:" + "|".join(map(re.escape, stems)) + r")[A-Za-z0-9]*)")
    return pattern.sub(r"**\1**", text)


STOP_HL = {"what", "which", "does", "with", "from", "that", "this", "have", "between", "about", "there", "their"}


rag = load_rag()
S = rag.stats
st.markdown("""
<div class="hero-container">
  <div class="hero-badge">📚 OWN DATASET • OWN RAG ENGINE</div>
  <h1 class="hero-title">Research Library</h1>
  <p class="hero-subtitle">Ask anything across our curated corpus of landmark AI research papers. OwnRAG retrieves evidence
  with our own BM25 and LSA indexes (dense vectors optional), fuses the rankings, removes redundancy, and answers with page-level citations.</p>
</div>""", unsafe_allow_html=True)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Papers", S.get("n_papers", len(rag.papers)))
c2.metric("Chunks indexed", f"{S.get('n_chunks', len(rag.chunks)):,}")
c3.metric("Pages processed", f"{S.get('n_pages', 0):,}")
c4.metric("Words", f"{S.get('n_words', 0) / 1e6:.2f} M")

model = configure_llm()
with st.sidebar:
    st.header("🔎 Retrieval settings")
    mode_labels = {"bm25+lsa": "⭐ BM25 + LSA (best in our evaluation)", "hybrid": "BM25 + LSA + Dense",
                   "bm25": "BM25 only", "lsa": "LSA only", "dense": "Dense only", "bm25+dense": "BM25 + Dense"}
    label_to_mode = {mode_labels[m]: m for m in rag.available_modes}
    mode = label_to_mode[st.selectbox("Retriever", list(label_to_mode),
                                      help="BM25 + LSA scored best on both of our benchmarks; see the RAG Lab page.")]
    top_k = st.slider("Evidence chunks (k)", 3, 10, 6)
    per_paper = st.slider("Max chunks per paper", 1, 4, 2)
    topics = sorted({p["topic"] for p in rag.papers.values()})
    topic_sel = st.multiselect("Restrict to topics", topics)
    st.divider()
    if model:
        st.success(f"Generator: {model}")
    else:
        st.info("No API key: answers are extractive (sentences copied from the evidence). "
                "Set a key on the main page for generated answers.")

SAMPLES = [
    "How does LoRA compare with adapters and prefix tuning?",
    "What are the main ways to reduce hallucination in retrieval-augmented generation?",
    "Why does BM25 remain a strong baseline against dense retrievers?",
    "How do agents like ReAct and Reflexion use feedback from the environment?",
    "What makes FlashAttention faster than standard attention?",
    "How is RLHF different from Direct Preference Optimization?",
]
st.markdown("##### Try a question")
cols = st.columns(3)
for i, q in enumerate(SAMPLES):
    if cols[i % 3].button(q, key=f"s{i}", width="stretch"):
        st.session_state["lib_q"] = q

question = st.text_input("Your question", key="lib_q",
                         placeholder="e.g. Which retrieval methods avoid needing labelled training data?")

if question and len(question.strip()) >= 2:
    paper_filter = {pid for pid, p in rag.papers.items() if p["topic"] in topic_sel} if topic_sel else None
    with st.spinner("Retrieving evidence…"):
        gate = rag.answerability(question)
        hits, trace = rag.retrieve(question, k=top_k, mode=mode, max_per_paper=per_paper, paper_filter=paper_filter)

    if not hits:
        st.warning("No evidence found in the library for this question.")
        st.stop()

    # Safety layer 1: answerability gate (no LLM call for questions our library cannot answer)
    if not gate["answerable"]:
        st.markdown("### 🧠 Answer")
        with st.container(border=True):
            st.markdown(f"**{rag.NOT_FOUND}**")
        st.caption(f"🛡️ Answerability gate: {gate['reason']} (corpus-word coverage {gate['coverage']:.0%}, "
                   f"best semantic match {gate['lsa_top']:.2f}; words outside our corpus: "
                   f"{', '.join(gate['unknown_terms']) or 'none'}). Our library covers AI / NLP research papers.")
        with st.expander("Closest passages anyway (for transparency)"):
            for h in hits[:3]:
                st.caption(f"[{h['rank']}] {h['paper']['title']} — p. {h['page_start']}")
        st.stop()

    with st.spinner("Writing a grounded answer…" if model else "Extracting answer sentences…"):
        answer, status = None, "extractive"
        if model:
            system, user = rag.build_prompt(question, hits)
            out = ra.chat(system, user, temperature=0.1)
            if out and not out.startswith(("[AUTH_ERROR", "[LLM_ERROR")):
                # Safety layer 2: citation guard (uncited answers are never shown as fact)
                answer, status = rag.finalize_answer(out, hits)
                if status == "blocked_uncited":
                    st.caption("🛡️ Citation guard: the generator answered without citing any evidence, "
                               "so the answer was withheld.")
            else:
                st.caption(f"LLM unavailable ({out[:80]}): showing extractive answer.")
        if answer is None:
            answer = rag.extractive_answer(question, hits)

    st.markdown("### 🧠 Answer")
    with st.container(border=True):
        st.markdown(answer)
    cited = rag.used_citations(answer)
    n_papers = len({h['paper_id'] for h in hits})
    st.caption(f"{len(hits)} evidence chunks from {n_papers} papers · cited: "
               f"{', '.join(f'[{c}]' for c in cited) or 'none'} · retrieval {trace['latency_ms']} ms · mode: {mode}")

    st.markdown("### 📎 Evidence")
    for h in hits:
        p = h["paper"]
        tag = "✅ cited" if h["rank"] in cited else "context"
        with st.expander(f"[{h['rank']}] {p['title']} ({p['year']}) — p. {h['page_start']}, {h['section']}  ·  {tag}",
                         expanded=h["rank"] in cited[:2]):
            st.markdown(highlight(h["text"], question))
            src = " · ".join(f"{k}: #{v}" if v else f"{k}: –" for k, v in h["sources"].items())
            authors = ", ".join(p["authors"][:4]) + (" et al." if len(p["authors"]) > 4 else "")
            st.caption(f"{authors} · {p['topic']} · retriever ranks → {src} · fused score {h['score']}")
            st.markdown(f"[Open paper at page {h['page_start']} ↗](https://arxiv.org/pdf/{p['id']}#page={h['page_start']})")

    with st.expander("🔬 Retrieval trace (how OwnRAG found this)"):
        st.write("**Query terms after tokenisation + stemming:**", ", ".join(trace["query_terms"]))
        cols = st.columns(len(trace["stages"]))
        for col, (name, lst) in zip(cols, trace["stages"].items()):
            col.markdown(f"**{name.upper()} top-5**")
            for r, (ci, sc) in enumerate(lst[:5], 1):
                c = rag.chunks[ci]
                col.caption(f"{r}. {rag.papers[c['paper_id']]['title'][:48]}… p.{c['page_start']} ({sc})")
        if "bm25" in trace["stages"]:
            st.write("**BM25 term contributions for the top evidence chunk:**",
                     rag.bm25.explain(question, hits[0]["chunk_index"]))

st.divider()
with st.expander(f"🗂️ Browse the library ({len(rag.papers)} papers)"):
    import pandas as pd
    df = pd.DataFrame([{"Title": p["title"], "Year": p["year"], "Topic": p["topic"], "Pages": p["n_pages"],
                        "Chunks": p["n_chunks"], "arXiv": p["url"]} for p in rag.papers.values()])
    if topic_sel:
        df = df[df.Topic.isin(topic_sel)]
    st.dataframe(df.sort_values(["Topic", "Year"]), width="stretch", hide_index=True,
                 column_config={"arXiv": st.column_config.LinkColumn("arXiv", display_text="open")})
