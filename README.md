# Multi-Agent AI Research Assistant for Scientific Paper Analysis

Reading research papers takes a lot of time, and general chatbots sometimes make up facts about them. This project is our attempt at a research assistant that **only answers from the paper (or the paper library) and shows exactly where each answer came from**.

It has two parts:

1. **A multi-agent paper analyser** (Streamlit). Upload a PDF and a few small agents summarise it, break down its method and results, and answer questions with page citations.
2. **OwnRAG**, a retrieval engine we built from scratch on our own dataset of 117 AI papers. It runs BM25, LSA and dense search, merges the results, and answers across the whole library with numbered citations.

**Live demo:** https://ownrag-research.vercel.app (web version of OwnRAG)

---

## What it can do

- Upload a paper and get an executive summary, a 6-point research breakdown (problem, method, datasets, results, limitations, future work) and a section-by-section view.
- Ask questions about the paper. Every answer cites the page and section, for example `(Page 5, Section Experiments & Results)`.
- If the answer isn't in the paper, it says `Not found in the provided paper` instead of guessing.
- Ask questions across a library of 117 landmark AI papers, with `[1]`, `[2]` style citations that link to the exact passage.
- See *why* a passage was retrieved (which retriever ranked it, and which words mattered for BM25).
- OwnRAG works without an API key. Answers then come straight from the retrieved passages instead of an LLM.

## How OwnRAG works

```text
                 ┌─► BM25  (our own inverted index, Okapi BM25)      ──┐
 question ──────►├─► LSA   (our own TF-IDF + randomized SVD)           ├─► Reciprocal Rank Fusion ─► per-paper cap
                 └─► Dense (bge-small embeddings, our own index)    ──┘            │
                                                                                  ▼
            answer with [n] citations ◄── LLM or extractive fallback ◄── grounded prompt ◄── MMR (diversity)
```

We wrote the retrieval parts ourselves (numpy only, no LangChain, LlamaIndex or vector database). The only pre-trained model is the open `BAAI/bge-small-en-v1.5` encoder for dense search, and everything still works without it.

| File | What it does |
|---|---|
| `ownrag/text.py` | Cleans PDF text, splits it into sections and chunks, keeps page numbers |
| `ownrag/bm25.py` | BM25 search index |
| `ownrag/lsa.py` | TF-IDF and randomized SVD for meaning-based search |
| `ownrag/dense.py` | Exact vector search over sentence embeddings |
| `ownrag/pipeline.py` | Combines the retrievers, removes near-duplicates, builds the cited answer |

**Two chunkers:** the Streamlit analyser cuts uploaded papers into 900-character chunks with 150 overlap (`research_assistant.py`). OwnRAG uses sentence-aware chunks of about 170 words with about 35 words overlap (`ownrag/text.py`). They are two separate pieces of code, so changing one does not change the other.

## Results

We built two tests on our own dataset (117 papers, 6,541 chunks). Fusing BM25 and LSA worked best on both.

| Test | What it measures | BM25 + LSA fusion |
|---|---|---|
| 80 questions we wrote by hand | Does the right paper show up first? | Hit@1 **0.988**, MRR **0.992** |
| 400 "masked passage" queries (the source sentence is hidden) | Can it recognise a paper from its other passages? | Hit@5 **0.860**, Recall@10 **0.905** |

For answers, a citation guard checks that every answer cites real evidence. On 15 off-topic questions the full system refused all of them, and 90% of cited sentences in the LLM answers were supported by the passage they cited. These checks use word overlap, so they are a rough measure, not proof that every answer is correct. Full tables are in [`eval/RESULTS.md`](eval/RESULTS.md) and [`eval/GENERATION_RESULTS.md`](eval/GENERATION_RESULTS.md).

![Evaluation chart](eval/results_chart.png)

## Run it

You need Python 3.10 or newer.

```bash
git clone https://github.com/Shaaan2005/Multi-Agent-AI-Research-Assistant-for-Scientific-Paper-Analysis.git
cd Multi-Agent-AI-Research-Assistant-for-Scientific-Paper-Analysis
pip install -r requirements.txt
python research_assistant.py        # opens http://localhost:8501
```

In the sidebar, pick an LLM provider (Groq, OpenAI, NVIDIA NIM or a local Ollama) and enter a key, or just try the built-in demo paper (LoRA) with no key.

**React web app (the "Living Library"):**

```bash
pip install -r requirements-api.txt
uvicorn api.server:app --port 8000        # API
cd web && npm install && npm run dev      # site on http://localhost:5173
```

To get generated answers instead of extracted ones, set `LLM_API_KEY` (and optionally `LLM_BASE_URL`, `LLM_MODEL`) as environment variables. Never put keys in the code.

**Rebuild the dataset and indexes (optional, already included):**

```bash
python scripts/build_dataset.py   # download and clean the papers
python scripts/build_index.py     # build BM25 + LSA + dense indexes
python scripts/evaluate.py        # rerun the retrieval evaluation
```

**Tests:**

```bash
python test_ownrag.py     # unit tests for BM25 and SVD (no API key needed)
python test_pipeline.py   # end-to-end check on the demo paper (no API key needed)
python test_app.py        # runs every Streamlit page headlessly
```

## Project layout

| Path | What is in it |
|---|---|
| `research_assistant.py` | The Streamlit app and all the agents |
| `pages/` | Research Library and RAG Lab pages |
| `ownrag/` | Our retrieval engine |
| `api/server.py` | FastAPI backend for the web app |
| `web/` | React front end |
| `data/` | The paper corpus and built indexes |
| `eval/` | Evaluation questions, results and chart |
| `scripts/` | Dataset, index and evaluation scripts |
| `DATASET.md` | How the dataset was collected, with statistics |
| `PROJECT_DETAILS.md` | The longer original write-up (agents, demo walkthrough, midterm and end-term scope) |
| `report.tex`, `main.tex`, `references.bib` | IEEE-style project report |

## Limitations

- The dataset has 117 papers in 8 AI topics, so it is not meant to cover all of science.
- Citation checking uses word overlap, so it cannot judge paraphrases or reasoning.
- The Streamlit analyser uses TF-IDF search, not the full OwnRAG pipeline.
- On the live demo, uploads are limited to 4 MB.

## Team

Built as a group project. Everyone who contributed is listed on the repository's Contributors page.
