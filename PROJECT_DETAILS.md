# Multi-Agent AI Research Assistant for Scientific Paper Analysis

> **Abstract:** Scientific literature review is a time-consuming process that requires searching, reading, comparing, and summarizing large volumes of research papers. Existing tools often provide limited search or summarization capabilities without intelligent collaboration between specialized AI components. This project proposes a **Multi-Agent AI Research Assistant** that employs multiple autonomous agents to perform scientific paper retrieval, semantic analysis, summarization, comparison, citation generation, and research gap identification. The system leverages Retrieval-Augmented Generation (RAG), Large Language Models (LLMs), vector databases, and Natural Language Processing (NLP) to provide accurate, context-aware responses and generate comprehensive literature reviews. The proposed web application will assist researchers, students, and academicians in accelerating scientific research while improving the quality and efficiency of literature analysis.

---

## 1. Problem Statement
Scientific literature is growing at an unprecedented exponential rate, with hundreds of thousands of papers published annually across arXiv, IEEE, ACM, and PubMed. Researchers, students, and engineers face severe challenges:
1. **Information Overload**: Reading 20-30 page papers end-to-end to assess methodology or benchmark datasets is time-prohibitive.
2. **Dense Technical Jargon**: Identifying core mathematical formulations, assumptions, and limitations requires cross-referencing multiple disparate sections.
3. **Chatbot Hallucinations**: Standard LLMs often invent facts, misquote ablation numbers, or attribute findings to the wrong authors when not strictly grounded in paper excerpts.

---

## 2. Objectives
This system implements a specialized multi-agent pipeline to:
- **Automate Document Parsing**: Extract text from academic PDFs, clean mathematical symbols, detect paper section hierarchies, and track exact page numbers.
- **Coordinate Specialized AI Agents**: Separate complex comprehension into focused agent roles (Parsing, Summarization, Methodological Analysis, Vector Retrieval, and Grounded Q&A).
- **Enforce Anti-Hallucination Grounding**: Cite exact source pages and sections for all assertions, explicitly responding `"Not found in the provided paper"` when evidence is absent.
- **Provide Live Explainability**: Expose inter-agent communication logs directly in the user interface.

---

## 3. System Architecture

```mermaid
graph TD
    User([User / Evaluator]) -->|Upload PDF or Demo Paper| UI[Streamlit UI Dashboard]
    UI -->|Trigger Analysis| Orch[Research Orchestrator]
    
    subgraph Multi-Agent Processing Pipeline
        Orch -->|1. Raw Document Stream| DocAgent[Document Processing Agent]
        DocAgent -->|Text + Page/Section Metadata| VStore[(Vector Store / TF-IDF & ChromaDB)]
        
        Orch -->|2. Task Analysis| SumAgent[Summarization Agent]
        Orch -->|3. Task Technical Breakdown| AnaAgent[Research Analysis Agent]
        
        SumAgent <-->|Context Queries| RetAgent[Retrieval Agent]
        AnaAgent <-->|Targeted Feature Queries| RetAgent
        RetAgent <-->|Semantic Search & Ranking| VStore
    end

    subgraph Interactive Grounded Multi Agent AI Research PPr MID Q&A
        User -->|Ask Question| UI
        UI -->|Query| Orch
        Orch -->|Classify Intent| Router{Intent Router}
        Router -->|METHODOLOGY / DATASET / RESULTS / etc.| RetAgent
        RetAgent -->|Top Ranked Chunks + Page Citations| AnsAgent[Grounded Answer Agent]
        AnsAgent -->|Answer with Page Citations| UI
    end
```

---

## 4. Specialized Agents

| Agent Name                    | Input                                    | Output                                  | Core Responsibility                                                                                                                                                                                             |
| :---------------------------- | :--------------------------------------- | :-------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Research Orchestrator**     | User actions & questions                 | Task delegation & coordination          | Acts as the supervisor managing pipeline stages, tracking runtime state, classifying query intents, and maintaining activity logs.                                                                              |
| **Document Processing Agent** | Uploaded PDF stream                      | Cleaned pages, section map, chunk index | Extracts raw PDF text page-by-page, filters unencodable artifacts, recognizes section boundaries (Abstract, Intro, Methods, Results, Conclusion), and segments text into overlapping chunks with page metadata. |
| **Retrieval Agent**           | Search query, top-$k$ parameter          | Ranked chunks with section & page tags  | Queries the vector store, ranks candidate text segments, formats citation blocks `[Page X, Section Y]`, and handles semantic deduplication.                                                                     |
| **Summarization Agent**       | Abstract & Introductory excerpts         | Structured multi-tier summaries         | Generates an Executive Summary, Section-by-Section Overview, Key Scientific Contributions, and Notable Findings.                                                                                                |
| **Research Analysis Agent**   | Methodological and experimental excerpts | Structured technical breakdown          | Extracts the exact Research Problem, Architecture & Methodology, Datasets & Benchmarks, Quantitative Results, and Limitations.                                                                                  |
| **Grounded Answer Agent**     | User query + retrieved chunks + intent   | Citation-backed response                | Synthesizes an evidence-based answer strictly from provided excerpts with exact page citations, enforcing strict anti-hallucination guardrails.                                                                 |

---

## 5. End-to-End Workflow

```text
1. PDF Ingestion
   └── pypdf extracts text stream page by page with font and whitespace normalization.

2. Structural Segmentation & Indexing
   └── Section headers detected; text segmented into 900-character chunks with 150-char overlap.
   └── Chunks indexed into VectorStore with metadata: {page, section, id, text}.

3. Multi-Agent Synthesis
   └── Orchestrator triggers Summarization and Analysis agents in sequence.
   └── Agents query targeted sections to produce structured research cards.

4. User Interaction & Grounded RAG
   └── User submits query -> Orchestrator classifies intent (e.g., DATASET, METHODOLOGY).
   └── Retrieval Agent fetches top-k chunks with page numbers.
   └── Answer Agent delivers answer with citations: "(Page 4, Section Methodology)".
```

---

## 6. Technologies Used
- **Core Language**: Python 3.10+
- **Frontend / Dashboard**: Streamlit
- **PDF Engine**: PyPDF (`pypdf`)
- **Embeddings & Vector Search**: scikit-learn (`TfidfVectorizer`, Cosine Similarity) with optional `ChromaDB` integration
- **LLM Integrations**: OpenAI-compatible client supporting:
  - **Groq** (`llama-3.3-70b-versatile`) — Recommended (ultra-fast, free tier)
  - **NVIDIA NIM** (`nvidia/nemotron-3.5-super-vl-120b-a12b`)
  - **OpenAI** (`gpt-4o-mini`)
  - **Ollama** (`llama3.1`) — 100% local offline execution
- **Academic API Preview**: arXiv Atom XML API & Requests

---

## 7. Installation & Setup

### Prerequisites
- Python 3.10 or higher
- Internet connection (for initial pip dependencies & LLM API calls)

### Setup Instructions
1. Clone the repository and enter it:
   ```bash
   git clone https://github.com/Shaaan2005/Multi-Agent-AI-Research-Assistant-for-Scientific-Paper-Analysis.git
   cd Multi-Agent-AI-Research-Assistant-for-Scientific-Paper-Analysis
   ```
2. (Optional) Create and activate a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## 8. Running the Application

Launch the application with a single command:
```powershell
python research_assistant.py
```
*(Or alternatively: `streamlit run research_assistant.py`)*

The system will start the web application at:
👉 **http://localhost:8501**

---

### Running the Tests
`test_pipeline.py` checks the pipeline end to end on the built-in LoRA paper: PDF ingestion, indexing and retrieval, intent routing, citation formatting, the empty-PDF and empty-query guards, and the response parser. It doesn't need an LLM API key.
```bash
python test_pipeline.py
```

---

## 9. Demo Walkthrough

This is the flow used for the midterm project evaluation, and it's a good way to try the app:

1. **Step 1: Set Up LLM Key**
   - In the left sidebar under **LLM Provider**, select **Groq (Recommended Free/Fast)** or **OpenAI**.
   - Enter your API Key.
2. **Step 2: Load Paper**
   - Option A: Upload any scientific research paper in PDF format.
   - Option B: Click **"📥 Load Built-in Demo Paper (LoRA)"** in the sidebar. This loads the landmark *LoRA: Low-Rank Adaptation of Large Language Models* paper included directly in the repo.
3. **Step 3: Process & Analyze**
   - Click the primary **"🚀 Process & Analyze Paper"** button.
   - Expand the **"🕵️ View Real-Time Multi-Agent Activity Log"** to show the evaluator the live inter-agent coordination:
     ```text
     [Orchestrator] Initiating multi-agent ingestion workflow.
     [Document Processing Agent] Extracted 26 pages...
     [Retrieval Agent] Searching vector index...
     [Analysis Agent] Investigating methodology, datasets, and limitations...
     ```
4. **Step 4: Review Analysis Cards**
   - Navigate through:
     - **📋 Executive Summary**: Show Executive Summary & Key Scientific Contributions.
     - **🔬 Research Analysis**: Show the 6 structured cards (Problem, Method, Datasets, Results, Limitations, Future Work).
     - **🧩 Section Breakdown**: Show the structural breakdown and indexed chunks.
5. **Step 5: Test Grounded Q&A**
   - Switch to **💬 Ask the Paper**.
   - Click the preset test buttons or type:
     - *"What datasets were evaluated?"*
     - *"Explain the methodology and rank decomposition."*
     - *"What are the limitations?"*
   - Point out to the evaluator:
     - The **Agent Intent badge** (e.g., `Agent Intent: DATASET`).
     - The **Exact Page Citations** (e.g., `(Page 5, Section Experiments & Results)`).
     - Click **"🔍 View Retrieved Source Chunks"** to verify that the chunks are authentic text from the PDF.
6. **Step 6: Test Anti-Hallucination Guardrail**
   - Ask an unanswerable question: *"What is the recipe for chocolate cake?"*
   - The agent strictly responds: `"Not found in the provided paper."`

---

## 10. End-Term: OwnRAG, Our Own RAG Engine on Our Own Dataset

For the end-term phase we replaced off-the-shelf retrieval with **OwnRAG**, a retrieval-augmented
generation engine implemented from scratch (numpy only, no LangChain, LlamaIndex or vector-database
library), running over a dataset we built ourselves.

### 10.1 Our dataset: the AI Research Library
A curated corpus of landmark papers in 8 areas (foundation models, parameter-efficient fine-tuning,
retrieval & RAG, reasoning & agents, alignment, hallucination & evaluation, efficiency, scientific-document
understanding). Every paper is verified against the arXiv API, downloaded, cleaned, split into
sections and chunked with page provenance. Full details and statistics: **[DATASET.md](DATASET.md)**.

```bash
python scripts/build_dataset.py   # verify ids -> download PDFs -> extract -> clean -> chunk -> data/corpus/
python scripts/build_index.py     # build BM25 + LSA + dense indexes            -> data/index/
python scripts/evaluate.py        # retrieval evaluation                         -> eval/RESULTS.md
```

### 10.2 Architecture
```text
                 ┌─► BM25  (own inverted index, Okapi BM25)        ──┐
 question ──────►├─► LSA   (own TF-IDF + randomized SVD, 192-d)      ├─► Reciprocal Rank Fusion ─► per-paper cap
                 └─► Dense (bge-small embeddings, own exact index)  ──┘            │
                                                                                   ▼
             answer with [n] citations ◄── LLM / extractive fallback ◄── grounded prompt ◄── MMR diversity
```

| Module | Implemented by us |
|---|---|
| `ownrag/text.py` | PDF text cleaning, tokenizer + stop-words + light stemmer, section-heading detection (incl. small-caps), sentence-aware chunking with overlap and page provenance, reference stripping |
| `ownrag/bm25.py` | Okapi BM25 inverted index with compressed on-disk postings and per-term score explanations |
| `ownrag/lsa.py` | TF-IDF weighting and **randomized truncated SVD** (Halko et al.) for latent-semantic retrieval |
| `ownrag/dense.py` | Exact cosine-similarity vector index over sentence embeddings |
| `ownrag/pipeline.py` | Weighted Reciprocal Rank Fusion, per-paper capping, Maximal Marginal Relevance, grounded prompt with numbered citations, extractive no-LLM answers |

The only pre-trained component is the open `BAAI/bge-small-en-v1.5` sentence encoder (run locally through
ONNX). Everything works without it, with BM25 + LSA.

### 10.3 Evaluation
Two benchmarks built on our dataset: **(A)** 80 questions written by us, each labelled with the paper(s) that answer
it, and **(B)** 400 Masked Passage Attribution queries (Inverse-Cloze-style; the source passage is hidden). We report
paper-level Hit@k, Recall@10, MRR and nDCG@10 for each retriever and for the fused combinations (an ablation study):

#### A. Hand-written questions (80)

Natural-language questions written by us, each labelled with the paper(s) that answer it.

| Retriever | Hit@1 | Hit@5 | Recall@10 | MRR | nDCG@10 | ms / query |
|---|---|---|---|---|---|---|
| BM25 (lexical) | 0.975 | **1.000** | **1.000** | 0.985 | 0.988 | 0.9 |
| LSA (latent semantic) | 0.963 | **1.000** | **1.000** | 0.979 | 0.982 | 6.3 |
| Dense (bge-small) | 0.887 | 0.988 | 0.988 | 0.935 | 0.944 | 6.8 |
| OwnRAG default: BM25 + LSA (RRF) | **0.988** | **1.000** | **1.000** | **0.992** | **0.993** | 11.6 |
| BM25 + Dense (RRF) | **0.988** | **1.000** | **1.000** | **0.992** | **0.993** | 13.0 |
| BM25 + LSA + Dense (RRF) | 0.975 | **1.000** | **1.000** | 0.988 | 0.991 | 22.3 |

#### B. Masked Passage Attribution (400 queries, seed 42)

A sentence sampled from deep inside a paper (never the abstract); every chunk containing it is hidden,
so the retriever must recognise the paper from its *other* passages (Inverse-Cloze-style).

| Retriever | Hit@1 | Hit@5 | Recall@10 | MRR | nDCG@10 | ms / query |
|---|---|---|---|---|---|---|
| BM25 (lexical) | 0.675 | 0.845 | 0.902 | 0.752 | 0.785 | 1.9 |
| LSA (latent semantic) | 0.652 | **0.860** | 0.890 | 0.744 | 0.776 | 9.2 |
| Dense (bge-small) | 0.507 | 0.735 | 0.812 | 0.614 | 0.656 | 13.0 |
| OwnRAG default: BM25 + LSA (RRF) | **0.693** | **0.860** | **0.905** | **0.772** | **0.801** | 11.8 |
| BM25 + Dense (RRF) | 0.610 | 0.820 | 0.877 | 0.704 | 0.741 | 15.9 |
| BM25 + LSA + Dense (RRF) | 0.640 | 0.853 | 0.900 | 0.731 | 0.769 | 25.1 |

Hit@k: share of queries with a correct paper in the top k. Recall@10: share of all correct papers in
the top 10. MRR: mean of 1/rank of the first correct paper. nDCG@10: rank-discounted gain.
Fusion weights were fixed in advance, not tuned on these queries.

**Key finding:** fusing our own BM25 + LSA indexes is the best configuration on both benchmarks. On the hard benchmark our LSA, trained only on our corpus, clearly beats the general pretrained neural encoder (bge-small), and adding the neural encoder to the fusion lowers accuracy. Domain-specific retrieval wins on specialised research text, so the app uses BM25 + LSA by default (all configurations stay selectable).

![OwnRAG evaluation](eval/results_chart.png)

Full table: [eval/RESULTS.md](eval/RESULTS.md) · chart: [eval/results_chart.png](eval/results_chart.png) ·
per-question ranks: `eval/results.json`. Unit tests check our BM25 against the reference formula and our SVD
against numpy: `python test_ownrag.py`. Every app page is exercised headlessly (real buttons, no browser): `python test_app.py`.

### 10.4 Answer quality and safety
Retrieval is only half of RAG, so we also test the answers. Two safety layers wrap the generator:

1. **Answerability gate** (before any LLM call): refuses questions whose words mostly never occur in our corpus
   and that have no strong semantic match. Thresholds were set on 80 in-domain + 10 *calibration* off-topic
   questions; it is tested on 15 *different* off-topic questions.
2. **Citation guard** (after generation): an answer without a valid `[n]` citation is never shown as fact.

`python scripts/evaluate_generation.py` (local `llama3` via Ollama by default; any OpenAI-compatible API works):

| Metric | LLM answers | Extractive answers |
|---|---|---|
| Citation coverage (sentences with a citation) | 65% | 100% |
| Citation support (cited sentence backed by its chunk) | 90% | 100% |
| ↳ control: same answers, citations pointed at wrong chunks | 7% | 9% |
| Invalid citations (number points to no evidence) | 0% | 0% |
| Cites a correct paper (questions with known answer) | 96% | 100% |
| False refusals on in-domain questions | 3% | 0% |
| Off-topic refused: generator alone (no safety layers) | 87% | 0% |
| Off-topic refused: generator + citation guard | 100% | 0% |
| Off-topic refused: full system (gate + generator + guard) | 100% | 67% |
| Avg. LLM generation time per answer (local GPU) | 12.8 s | n/a (no LLM) |

Answerability gate alone refuses 67% of off-topic test questions and 0% of all 80 in-domain questions.

**What this shows:** the LLM on its own answered 2 of 15 off-topic questions from general knowledge, which is a hallucination risk. The citation guard blocks both, so the full system refuses 100% of unseen off-topic questions while wrongly refusing only 1 of 30 in-domain ones. 90% of cited LLM sentences are backed by the chunk they cite; when the same citations are pointed at wrong chunks, support drops to 7%, which shows the check is meaningful. Citation support is a lexical-overlap proxy (it cannot judge paraphrase or reasoning), so treat it as a lower bound. Details: [eval/GENERATION_RESULTS.md](eval/GENERATION_RESULTS.md).

### 10.5 In the app
- **📚 Research Library** (sidebar page): ask questions across the whole corpus; answers cite `[n]` evidence
  chunks with paper, page and section; shows a retrieval trace (per-retriever ranks, BM25 term contributions).
- **🧪 RAG Lab** (sidebar page): architecture diagram, dataset card, evaluation results and a live side-by-side
  comparison of BM25 / LSA / Dense / Hybrid.
- **Literature Discovery tab**: for an uploaded paper, OwnRAG finds the most related papers in our library.

### 10.6 The web app: "The Living Library" (React + FastAPI)
A second, fully animated front end for the same engine, in `web/` (React + Vite, GSAP ScrollTrigger, Lenis,
Motion, React Bits) talking to `api/server.py` (FastAPI). It has a scroll-driven story of the pipeline
(read, chunk, index, fuse, answer) built from real retrieval output; Ask the Library with clickable citations
and refusal stamps; the evaluation with live retriever comparison; "Bring your own paper" (multi-agent analysis
plus a per-paper OwnRAG index with a page-cited brief and Q&A); and a browsable shelf of all 117 papers.
Phones get static layouts, and `prefers-reduced-motion` turns the animation off.

Run locally (two terminals, from the repository root):
```bash
pip install -r requirements-api.txt
uvicorn api.server:app --port 8000          # API on :8000
cd web && npm install && npm run dev        # site on http://localhost:5173 (proxies /api to :8000)
```
Optional LLM (server-side only, never sent to the browser): set `LLM_API_KEY` (e.g. a Groq key), and
optionally `LLM_BASE_URL` / `LLM_MODEL`. Without a key, answers are extractive and still cited.

Single-container deploy (e.g. a Hugging Face Space with SDK "Docker"): the `Dockerfile` builds the site and
serves it together with the API on port 7860. Add `LLM_API_KEY` as a secret in the Space settings
(Hugging Face now requires a PRO plan for Docker Spaces).

**Live deployment (Vercel, Mumbai region): https://ownrag-research.vercel.app**. Redeploy with
`python scripts/deploy_vercel.py` (needs Node and a logged-in Vercel CLI). It stages a clean copy with the lean
`deploy/vercel/requirements.txt` and `deploy/vercel/vercel.json` (static site + FastAPI as a Python function).
On Vercel, uploads are capped at 4 MB (request-body limit), dense retrieval is off (the `fastembed` encoder
exceeds the function size limit; BM25 + LSA is the default anyway), and "Ask this paper" stays stateless-safe:
the browser keeps the paper's passages and resends them if the serverless instance no longer has the session.
Add `LLM_API_KEY` under Project → Settings → Environment Variables, never in the repo.

---

## 11. Scope Breakdown: Midterm vs. End-Term

### ✅ Completed for Midterm Evaluation
- [x] Single-file and PDF upload ingestion pipeline (`pypdf`)
- [x] Document Processing Agent with unicode sanitation and section detection
- [x] Vector Indexing with TF-IDF fallback and chunk-level page metadata
- [x] Multi-Agent Orchestrator with intent routing
- [x] Research Analysis Agent (Structured 6-point evaluation)
- [x] Summarization Agent (Executive summary & contributions)
- [x] Grounded Q&A Agent with exact page citations and anti-hallucination guardrail
- [x] Live visible agent activity logs in the UI
- [x] Built-in benchmark paper (`sample_lora_paper.pdf`) for reproducible testing

### ✅ Completed for End-Term Evaluation
- [x] Own dataset: curated, verified and chunked AI Research Library (see `DATASET.md`)
- [x] OwnRAG engine built from scratch: BM25, LSA (own SVD), dense index, RRF fusion, MMR
- [x] Cross-paper question answering with numbered page-level citations (Research Library page)
- [x] Hand-labelled retrieval evaluation set and ablation study (`eval/`)
- [x] Library-based literature discovery for uploaded papers
- [x] Unit tests for all retrieval components (`test_ownrag.py`)

### 🔮 Future Work
- [ ] Multi-paper cross-comparison and synthesis matrix
- [ ] Cross-paper contradiction detection and research gap graph
- [ ] Citation graph construction and citation verification audits
- [ ] Multimodal extraction of figures, plots, and LaTeX equations
- [ ] Fully autonomous arXiv / Semantic Scholar literature discovery agent
- [ ] Export to formatted LaTeX and IEEE/ACM Word documents

---

## 12. Repository Contents

| Path | What it is |
| :--- | :--- |
| `research_assistant.py` | The Streamlit app and all agents (run this) |
| `pages/` | Research Library and RAG Lab pages |
| `api/server.py` | FastAPI backend for the web app (ask, compare, eval, analyse, paper Q&A) |
| `web/` | The animated React web app ("The Living Library") |
| `Dockerfile`, `requirements-api.txt` | One-container deploy of the web app + API |
| `ownrag/` | Our own RAG engine (see section 10) |
| `scripts/` | Dataset builder, index builder, evaluation, dataset-card generator |
| `data/corpus/`, `data/index/` | Our dataset (papers + chunks) and the built indexes |
| `eval/` | Evaluation questions, results table, chart |
| `DATASET.md` | Dataset card |
| `test_pipeline.py`, `test_ownrag.py`, `test_app.py` | Pipeline checks; OwnRAG unit tests; headless tests of every app page (Streamlit AppTest) |
| `requirements.txt` | Python dependencies |
| `sample_lora_paper.pdf` | Built-in demo paper (LoRA) |
| `report.tex`, `main.tex`, `references.bib`, `IEEEtran.cls`, `report_overleaf.zip` | Project report in IEEE format (LaTeX) |
| `Multi Agent AI Research PPr MID*.pptx` | Midterm presentation slides |
| `update_presentation.py`, `polish_all_slides.py`, `verify_presentation.py`, `fix_and_debug_presentation.py`, `check_overlaps.py`, `slides_detailed.json`, `test_tikz_syntax.py` | Scripts used to build and check the slides and report |
