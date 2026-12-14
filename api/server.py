"""OwnRAG web API — serves the React "Living Library" frontend.

Endpoints
  GET  /api/health                 liveness + which generator is active
  GET  /api/overview               corpus stats, topics, sample questions, evaluation headline numbers
  GET  /api/papers                 the 117 papers of our dataset
  POST /api/ask                    ask the library: gate -> hybrid retrieval -> grounded answer + evidence
  POST /api/compare                same query through every retriever (live ablation)
  GET  /api/eval                   full retrieval + answer-quality evaluation results
  POST /api/analyze                upload a PDF (or use the demo paper) -> multi-agent analysis
  POST /api/paper/ask              grounded Q&A over the analysed paper

LLM (server-side only, never sent to the browser):
  LLM_API_KEY   e.g. a Groq key (gsk_...). Empty -> extractive answers (no LLM).
  LLM_BASE_URL  default https://api.groq.com/openai/v1   (Ollama: http://localhost:11434/v1)
  LLM_MODEL     default llama-3.3-70b-versatile          (Ollama: llama3)

Run:  uvicorn api.server:app --port 8000      (from the repository root)
"""
import json
import os
import sys
import threading
import time
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("RA_CHILD", "1")          # never let research_assistant self-launch Streamlit

import research_assistant as ra  # noqa: E402
from ownrag import get_shared, DEFAULT_MODE  # noqa: E402
from ownrag.bm25 import BM25Index  # noqa: E402
from ownrag.text import chunk_document, clean_text, split_sentences, tokenize  # noqa: E402

# ----------------------------------------------------------------------------- LLM config
LLM = {
    "api_key": os.environ.get("LLM_API_KEY", ""),
    "base_url": os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
    "model": os.environ.get("LLM_MODEL", "llama-3.3-70b-versatile"),
}
ra.CFG.update(LLM)
_llm_lock = threading.Lock()      # ra.CFG is a module global shared by the original agents


def generator_info():
    if not LLM["api_key"]:
        return {"kind": "extractive", "label": "Extractive (no LLM key on server)"}
    host = "Ollama (local)" if "11434" in LLM["base_url"] else LLM["base_url"].split("//")[-1].split("/")[0]
    return {"kind": "llm", "label": f"{LLM['model']} · {host}"}


def call_llm(system, user):
    with _llm_lock:
        ra.CFG.update(LLM)
        return ra.chat(system, user, temperature=0.1)


# ----------------------------------------------------------------------------- app
app = FastAPI(title="OwnRAG API", version="2.0")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])
rag = get_shared()
EVAL = os.path.join(ROOT, "eval")

SAMPLES = [
    "How does LoRA compare with adapters and prefix tuning?",
    "What are the main ways to reduce hallucination in retrieval-augmented generation?",
    "Why does BM25 remain a strong baseline against dense retrievers?",
    "How do agents like ReAct and Reflexion use feedback from the environment?",
    "What makes FlashAttention faster than standard attention?",
    "How is RLHF different from Direct Preference Optimization?",
]


def paper_brief(p):
    return {"id": p["id"], "title": p["title"], "year": p["year"], "topic": p["topic"], "url": p["url"],
            "authors": p["authors"][:3] + (["et al."] if len(p["authors"]) > 3 else [])}


def load_json(name):
    path = os.path.join(EVAL, name)
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


@app.get("/api/health")
def health():
    return {"ok": True, "generator": generator_info(), "papers": len(rag.papers)}


@app.get("/api/overview")
def overview():
    R = load_json("results.json") or {}
    G = load_json("generation_results.json") or {}
    mpa = (R.get("mpa") or {}).get("results", {})
    llm = (G.get("results") or {}).get("llm", {})
    return {
        "stats": rag.stats,
        "generator": generator_info(),
        "samples": SAMPLES,
        "modes": rag.available_modes,
        "default_mode": DEFAULT_MODE,
        "headline": {
            "best_hit1": mpa.get("bm25+lsa", {}).get("hit@1"),
            "dense_hit1": mpa.get("dense", {}).get("hit@1"),
            "bm25_hit1": mpa.get("bm25", {}).get("hit@1"),
            "citation_support": (llm.get("in_domain") or {}).get("citation_support"),
            "offtopic_raw": (llm.get("off_topic_test_raw_generator") or {}).get("refusal_rate"),
            "offtopic_full": (llm.get("off_topic_test_full_system") or {}).get("refusal_rate"),
        },
    }


@app.get("/api/papers")
def papers():
    return [dict(paper_brief(p), n_pages=p["n_pages"], n_chunks=p["n_chunks"], abstract=p["abstract"][:420])
            for p in sorted(rag.papers.values(), key=lambda p: (p["topic"], p["year"]))]


class AskIn(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    mode: str = DEFAULT_MODE
    k: int = Field(6, ge=3, le=10)
    per_paper: int = Field(2, ge=1, le=4)
    topics: list[str] = []


@app.post("/api/ask")
def ask(body: AskIn):
    if body.mode not in rag.available_modes:
        raise HTTPException(400, f"mode must be one of {rag.available_modes}")
    t0 = time.perf_counter()
    gate = rag.answerability(body.question)
    paper_filter = {pid for pid, p in rag.papers.items() if p["topic"] in body.topics} if body.topics else None
    hits, trace = rag.retrieve(body.question, k=body.k, mode=body.mode, max_per_paper=body.per_paper,
                               paper_filter=paper_filter)
    evidence = [{"rank": h["rank"], "page_start": h["page_start"], "page_end": h["page_end"],
                 "section": h["section"], "heading": h["heading"], "text": h["text"],
                 "sources": h["sources"], "score": h["score"], "paper": paper_brief(h["paper"])} for h in hits]
    stages = {name: [{"title": rag.papers[rag.chunks[i]["paper_id"]]["title"],
                      "page": rag.chunks[i]["page_start"], "score": s} for i, s in lst[:5]]
              for name, lst in trace["stages"].items()}
    out = {"question": body.question, "mode": body.mode, "gate": gate, "evidence": evidence,
           "trace": {"query_terms": trace["query_terms"], "stages": stages, "retrieval_ms": trace["latency_ms"]}}

    if not gate["answerable"] or not hits:
        out.update(status="refused", answer=rag.NOT_FOUND, answer_kind="gate", cited=[])
    else:
        answer, kind, status = None, "extractive", "answered"
        if LLM["api_key"]:
            system, user = rag.build_prompt(body.question, hits)
            raw = call_llm(system, user)
            if raw and not raw.startswith(("[AUTH_ERROR", "[LLM_ERROR")):
                answer, st = rag.finalize_answer(raw, hits)
                kind = "llm"
                status = {"grounded": "answered", "refused": "refused", "blocked_uncited": "blocked"}[st]
            else:
                out["llm_error"] = raw[:160]
        if answer is None:
            answer = rag.extractive_answer(body.question, hits)
            if answer == rag.NOT_FOUND:
                status = "refused"
        out.update(status=status, answer=answer, answer_kind=kind, cited=rag.used_citations(answer))
    out["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return out


class CompareIn(BaseModel):
    query: str = Field(..., min_length=2, max_length=300)


@app.post("/api/compare")
def compare(body: CompareIn):
    out = {}
    if not tokenize(body.query):                    # only stop-words / punctuation: nothing to search for
        return {m: {"ms": 0.0, "results": []} for m in ("bm25", "lsa", "dense", "bm25+lsa") if m in rag.available_modes}
    for m in [m for m in ("bm25", "lsa", "dense", "bm25+lsa") if m in rag.available_modes]:
        hits, tr = rag.retrieve(body.query, k=5, mode=m, max_per_paper=1, use_mmr=False)
        out[m] = {"ms": tr["latency_ms"], "results": [{"title": h["paper"]["title"], "page": h["page_start"],
                                                       "id": h["paper_id"]} for h in hits]}
    return out


@app.get("/api/eval")
def evaluation():
    R = load_json("results.json") or {}
    G = load_json("generation_results.json") or {}
    R.pop("per_question_first_rank", None)
    (R.get("mpa") or {}).pop("per_query_first_rank", None)
    G.pop("samples", None)
    return {"retrieval": R, "generation": G}


# ----------------------------------------------------------------------------- single-paper agents
SESSIONS = {}                       # session id -> {"orch", "index", "t"}
SESSION_TTL, MAX_SESSIONS = 3600, 50


def _gc_sessions():
    now = time.time()
    for sid in [s for s, v in SESSIONS.items() if now - v["t"] > SESSION_TTL]:
        SESSIONS.pop(sid, None)
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.pop(min(SESSIONS, key=lambda s: SESSIONS[s]["t"]))


def _fix_text(t):
    """pypdf sometimes leaves ligatures as lone surrogates (e.g. '\ufffd\udc81' for 'fi')."""
    t = str(t or "")
    t = t.replace("\ufffd\udc81", "fi").replace("\ufffd\udc82", "fl")
    t = t.encode("utf-8", "ignore").decode("utf-8", "ignore")
    return clean_text(t)


class PaperIndex:
    """OwnRAG applied to one uploaded paper: our chunker + our BM25, with page provenance."""

    def __init__(self, data: bytes, title: str, chunks=None):
        if chunks is None:
            from pypdf import PdfReader
            import io
            reader = PdfReader(io.BytesIO(data))
            pages = [_fix_text(p.extract_text() or "") for p in reader.pages]
            chunks = chunk_document(pages)
            self.n_pages = len(pages)
        else:                                   # rebuilt from passages the browser kept (serverless hosts)
            self.n_pages = max((c["page_end"] for c in chunks), default=0)
        self.chunks = chunks
        if not self.chunks:
            raise ValueError("no extractable text (scanned PDF?)")
        self.bm25 = BM25Index().fit([f"{c['heading']} {c['text']}" for c in self.chunks])
        self.paper = {"title": title, "authors": ["This paper"], "year": ""}

    def search(self, query, k=5):
        return [dict(self.chunks[i], text=_prose(self.chunks[i]["text"]), rank=r + 1, score=round(sc, 3), paper=self.paper)
                for r, (i, sc) in enumerate(self.bm25.search(query, k))]


def _tabular(sent):
    """Sentences that are really flattened tables: mostly numbers/symbols, or absurdly long."""
    toks = sent.split()
    if len(toks) > 70:
        return True
    numeric = sum(1 for t in toks if any(ch.isdigit() for ch in t) or len(t) <= 2)
    return len(toks) >= 8 and numeric / len(toks) > 0.45


def _prose(text):
    return " ".join(s for s in split_sentences(text) if not _tabular(s)) or text


BRIEF = [
    ("problem", "Research problem", "problem challenge motivation existing approaches limitation costly infeasible"),
    ("method", "Method", "we propose our method approach architecture introduce design"),
    ("data", "Datasets & benchmarks", "datasets benchmarks evaluate experiments tasks baselines"),
    ("results", "Key results", "results outperforms improvement accuracy performance compared baselines"),
    ("limits", "Limitations & future work", "limitations future work open problems drawback leave"),
]


def _cited(text, hits):
    """Turn '[n]' markers into structured citations so the UI can show page numbers."""
    by_rank = {h["rank"]: h for h in hits}
    cites = [{"n": n, "page": by_rank[n]["page_start"], "section": by_rank[n]["heading"] or by_rank[n]["section"]}
             for n in rag.used_citations(text) if n in by_rank]
    return {"text": text, "cites": cites}


def extractive_brief(index):
    out = []
    for key, label, q in BRIEF:
        hits = index.search(q, 3)
        ans = rag.extractive_answer(q, hits, n_sentences=2) if hits else rag.NOT_FOUND
        out.append(dict(_cited(ans, hits), key=key, label=label))
    return out


@app.post("/api/analyze")
async def analyze(file: UploadFile | None = File(None), demo: bool = Form(False)):
    if not demo and file is None:
        raise HTTPException(400, "upload a PDF or set demo=true")
    if demo:
        name = "sample_lora_paper.pdf"
        data = open(os.path.join(ROOT, name), "rb").read()
    else:
        data = await file.read()
        if len(data) > 25 * 1024 * 1024:
            raise HTTPException(413, "PDF larger than 25 MB")
        if not data.startswith(b"%PDF"):
            raise HTTPException(400, "that file is not a PDF")
        name = file.filename or "paper.pdf"
    import io
    orch = ra.ResearchOrchestrator()
    orch.save_cache = lambda *a, **k: None          # per-session only: never write a shared cache file
    logs = []
    t0 = time.perf_counter()
    try:
        with _llm_lock:
            ra.CFG.update(LLM)
            res = orch.process_and_index_paper(io.BytesIO(data), filename=name, logger_callback=logs.append)
        meta = dict(res["doc_data"]["metadata"])
        meta["title"] = _fix_text(meta.get("title", "")) or name
        meta["abstract"] = _fix_text(meta.get("abstract", ""))
        index = PaperIndex(data, meta["title"])
    except Exception as ex:
        raise HTTPException(422, f"could not process this PDF: {type(ex).__name__}: {ex}")
    stamp = time.strftime("%H:%M:%S")
    logs.append(f"[{stamp}] [OwnRAG] Re-chunked into {len(index.chunks)} sentence-aware passages and built a BM25 index for this paper.")
    brief = None
    if not LLM["api_key"]:
        brief = extractive_brief(index)
        logs.append(f"[{stamp}] [OwnRAG] No LLM key on the server: built a cited extractive brief instead of generated summaries.")
    _gc_sessions()
    sid = uuid.uuid4().hex
    SESSIONS[sid] = {"orch": orch, "index": index, "t": time.time()}
    related, _ = rag.retrieve(" ".join(filter(None, [meta["title"], meta["abstract"][:600]])),
                              k=5, max_per_paper=1, use_mmr=False)
    sections = sorted({c["section"] for c in index.chunks})
    return {"session_id": sid, "metadata": meta, "summary": res["summary"], "analysis": res["analysis"],
            "brief": brief, "logs": logs, "seconds": round(time.perf_counter() - t0, 1),
            "generator": generator_info(), "sections": sections, "n_passages": len(index.chunks),
            "related": [dict(paper_brief(h["paper"]), page=h["page_start"]) for h in related],
            # the browser keeps these so a follow-up question still works if this server instance is gone
            "passages": [{k: c[k] for k in ("text", "page_start", "page_end", "section", "heading")} for c in index.chunks]}


class Passage(BaseModel):
    text: str = Field(..., max_length=20000)
    page_start: int
    page_end: int
    section: str | None = Field("", max_length=1000)
    heading: str | None = Field("", max_length=1000)


class PaperAskIn(BaseModel):
    session_id: str
    question: str = Field(..., min_length=3, max_length=500)
    title: str = Field("", max_length=500)
    passages: list[Passage] | None = Field(None, max_length=3000)


@app.post("/api/paper/ask")
def paper_ask(body: PaperAskIn):
    item = SESSIONS.get(body.session_id)
    if not item and body.passages:
        index = PaperIndex(b"", body.title or "This paper", chunks=[p.model_dump() for p in body.passages])
        item = {"orch": ra.ResearchOrchestrator(), "index": index, "t": time.time()}
        _gc_sessions()
        SESSIONS[body.session_id] = item
    if not item:
        raise HTTPException(404, "session expired: analyse the paper again")
    item["t"] = time.time()
    orch, index = item["orch"], item["index"]
    stamp = time.strftime("%H:%M:%S")
    intent = orch.route_query_intent(body.question)
    logs = [f"[{stamp}] [Orchestrator] Routed question to intent {intent}."]
    # intent-aware query expansion: the routed intent adds the vocabulary that section usually uses
    expand = dict(DATASET="data", METHODOLOGY="method", RESULTS="results", LIMITATIONS="limits",
                  FUTURE_WORK="limits", CONTRIBUTIONS="method").get(intent)
    extra = next((q for k, _, q in BRIEF if k == expand), "")
    hits = index.search(f"{body.question} {extra}".strip(), 5)
    logs.append(f"[{stamp}] [OwnRAG] BM25 over {len(index.chunks)} passages -> pages {sorted({h['page_start'] for h in hits})}.")
    answer, kind = None, "extractive"
    if hits and LLM["api_key"]:
        ctx = "\n\n".join(f"[{h['rank']}] (p. {h['page_start']}; section: {h['heading'] or h['section']})\n{h['text']}" for h in hits)
        system = ("You answer questions about ONE research paper using ONLY the numbered excerpts from it. "
                  "Cite every claim with its excerpt number, e.g. [2]. If the excerpts do not contain the answer, "
                  f"reply exactly: '{rag.NOT_FOUND}'")
        raw = call_llm(system, f"Excerpts:\n{ctx}\n\nQuestion: {body.question}\nAnswer:")
        if raw and not raw.startswith(("[AUTH_ERROR", "[LLM_ERROR")):
            answer, _ = rag.finalize_answer(raw, hits)
            kind = "llm"
            logs.append(f"[{stamp}] [Answer Agent] {LLM['model']} wrote a cited answer; citation guard applied.")
    if answer is None:
        answer = rag.extractive_answer(body.question, hits) if hits else rag.NOT_FOUND
        logs.append(f"[{stamp}] [Answer Agent] Extractive answer: highest-overlap sentences, each with its citation.")
    refused = answer == rag.NOT_FOUND
    c = _cited("Not found in this paper." if refused else answer, hits)
    return dict(answer=c["text"], cites=c["cites"], intent=intent, answer_kind=kind, logs=logs,
                status="refused" if refused else "answered",
                chunks=[{"n": h["rank"], "page": h["page_start"], "section": h["heading"] or h["section"],
                         "text": h["text"][:700]} for h in hits])


# ----------------------------------------------------------------------------- serve the built frontend
DIST = os.path.join(ROOT, "web", "dist")
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    DIST_REAL = os.path.realpath(DIST)

    @app.get("/{path:path}")
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        f = os.path.realpath(os.path.join(DIST_REAL, path))
        inside = f.startswith(DIST_REAL + os.sep)          # never serve anything outside web/dist
        return FileResponse(f if path and inside and os.path.isfile(f) else os.path.join(DIST_REAL, "index.html"))
