"""Build the project's own dataset: the "AI Research Library" corpus.

Steps
  1. Curated seed list of landmark papers (topic, arXiv id, expected title) — below.
  2. Verify every id against the arXiv API (title must match); fix wrong ids by title search.
  3. Download each PDF (cached in data/raw_pdfs/, which is git-ignored), politely rate-limited.
  4. Extract text page by page with pypdf, clean it, drop everything after 'References'.
  5. Sentence-aware chunking with page + section provenance -> data/corpus/chunks.jsonl
  6. Paper metadata (title, authors, year, abstract, topic, categories) -> data/corpus/papers.jsonl

Run:  python scripts/build_dataset.py
"""
import io
import json
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles default to cp1252
import time
import xml.etree.ElementTree as ET

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ownrag.text import clean_text, chunk_document  # noqa: E402

RAW = os.path.join(ROOT, "data", "raw_pdfs")
OUT = os.path.join(ROOT, "data", "corpus")
API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
HEADERS = {"User-Agent": "OwnRAG-student-project/1.0 (academic minor project)"}
MAX_PAGES = 40
DELAY = 3.2   # arXiv asks for at most one request every 3 seconds

SEED = {
    "Foundation Models & Scaling": [
        ("1706.03762", "Attention Is All You Need"),
        ("1810.04805", "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding"),
        ("1907.11692", "RoBERTa: A Robustly Optimized BERT Pretraining Approach"),
        ("1910.10683", "Exploring the Limits of Transfer Learning with a Unified Text-to-Text Transformer"),
        ("1910.13461", "BART: Denoising Sequence-to-Sequence Pre-training for Natural Language Generation, Translation, and Comprehension"),
        ("2003.10555", "ELECTRA: Pre-training Text Encoders as Discriminators Rather Than Generators"),
        ("2005.14165", "Language Models are Few-Shot Learners"),
        ("2001.08361", "Scaling Laws for Neural Language Models"),
        ("2203.15556", "Training Compute-Optimal Large Language Models"),
        ("2204.02311", "PaLM: Scaling Language Modeling with Pathways"),
        ("2302.13971", "LLaMA: Open and Efficient Foundation Language Models"),
        ("2307.09288", "Llama 2: Open Foundation and Fine-Tuned Chat Models"),
        ("2310.06825", "Mistral 7B"),
        ("2401.04088", "Mixtral of Experts"),
        ("2303.08774", "GPT-4 Technical Report"),
        ("2206.07682", "Emergent Abilities of Large Language Models"),
        ("1701.06538", "Outrageously Large Neural Networks: The Sparsely-Gated Mixture-of-Experts Layer"),
        ("2101.03961", "Switch Transformers: Scaling to Trillion Parameter Models with Simple and Efficient Sparsity"),
        ("2104.09864", "RoFormer: Enhanced Transformer with Rotary Position Embedding"),
        ("2108.12409", "Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation"),
        ("2312.00752", "Mamba: Linear-Time Sequence Modeling with Selective State Spaces"),
        ("2004.05150", "Longformer: The Long-Document Transformer"),
        ("2007.14062", "Big Bird: Transformers for Longer Sequences"),
    ],
    "Parameter-Efficient Fine-Tuning": [
        ("2106.09685", "LoRA: Low-Rank Adaptation of Large Language Models"),
        ("2305.14314", "QLoRA: Efficient Finetuning of Quantized LLMs"),
        ("2101.00190", "Prefix-Tuning: Optimizing Continuous Prompts for Generation"),
        ("2104.08691", "The Power of Scale for Parameter-Efficient Prompt Tuning"),
        ("1902.00751", "Parameter-Efficient Transfer Learning for NLP"),
        ("2110.07602", "P-Tuning v2: Prompt Tuning Can Be Comparable to Fine-tuning Universally Across Scales and Tasks"),
        ("2106.10199", "BitFit: Simple Parameter-efficient Fine-tuning for Transformer-based Masked Language-models"),
        ("2402.09353", "DoRA: Weight-Decomposed Low-Rank Adaptation"),
        ("2303.10512", "AdaLoRA: Adaptive Budget Allocation for Parameter-Efficient Fine-Tuning"),
        ("2205.05638", "Few-Shot Parameter-Efficient Fine-Tuning is Better and Cheaper than In-Context Learning"),
    ],
    "Retrieval & RAG": [
        ("2005.11401", "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"),
        ("2004.04906", "Dense Passage Retrieval for Open-Domain Question Answering"),
        ("2002.08909", "REALM: Retrieval-Augmented Language Model Pre-Training"),
        ("2112.04426", "Improving language models by retrieving from trillions of tokens"),
        ("2007.01282", "Leveraging Passage Retrieval with Generative Models for Open Domain Question Answering"),
        ("2004.12832", "ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT"),
        ("2112.01488", "ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction"),
        ("2310.11511", "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection"),
        ("2208.03299", "Atlas: Few-shot Learning with Retrieval Augmented Language Models"),
        ("2212.10496", "Precise Zero-Shot Dense Retrieval without Relevance Labels"),
        ("2112.09118", "Unsupervised Dense Information Retrieval with Contrastive Learning"),
        ("1908.10084", "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks"),
        ("2104.08663", "BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models"),
        ("2307.03172", "Lost in the Middle: How Language Models Use Long Contexts"),
        ("2401.18059", "RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval"),
        ("2401.15884", "Corrective Retrieval Augmented Generation"),
        ("2302.00083", "In-Context Retrieval-Augmented Language Models"),
        ("2301.12652", "REPLUG: Retrieval-Augmented Black-Box Language Models"),
        ("2312.06648", "Dense X Retrieval: What Retrieval Granularity Should We Use?"),
        ("2212.03533", "Text Embeddings by Weakly-Supervised Contrastive Pre-training"),
        ("2312.10997", "Retrieval-Augmented Generation for Large Language Models: A Survey"),
        ("2309.15217", "RAGAS: Automated Evaluation of Retrieval Augmented Generation"),
        ("2404.16130", "From Local to Global: A Graph RAG Approach to Query-Focused Summarization"),
        ("2305.14283", "Query Rewriting for Retrieval-Augmented Large Language Models"),
        ("2305.06983", "Active Retrieval Augmented Generation"),
        ("2212.14024", "Demonstrate-Search-Predict: Composing retrieval and language models for knowledge-intensive NLP"),
        ("2210.07316", "MTEB: Massive Text Embedding Benchmark"),
        ("2007.00808", "Approximate Nearest Neighbor Negative Contrastive Learning for Dense Text Retrieval"),
        ("2107.05720", "SPLADE: Sparse Lexical and Expansion Model for First Stage Ranking"),
        ("1901.04085", "Passage Re-ranking with BERT"),
        ("1611.09268", "MS MARCO: A Human Generated MAchine Reading COmprehension Dataset"),
        ("1809.09600", "HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering"),
    ],
    "Reasoning, Prompting & Agents": [
        ("2201.11903", "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models"),
        ("2203.11171", "Self-Consistency Improves Chain of Thought Reasoning in Language Models"),
        ("2205.10625", "Least-to-Most Prompting Enables Complex Reasoning in Large Language Models"),
        ("2205.11916", "Large Language Models are Zero-Shot Reasoners"),
        ("2305.10601", "Tree of Thoughts: Deliberate Problem Solving with Large Language Models"),
        ("2210.03350", "Measuring and Narrowing the Compositionality Gap in Language Models"),
        ("2210.03629", "ReAct: Synergizing Reasoning and Acting in Language Models"),
        ("2302.04761", "Toolformer: Language Models Can Teach Themselves to Use Tools"),
        ("2303.11366", "Reflexion: Language Agents with Verbal Reinforcement Learning"),
        ("2304.03442", "Generative Agents: Interactive Simulacra of Human Behavior"),
        ("2308.08155", "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation"),
        ("2303.17760", "CAMEL: Communicative Agents for \"Mind\" Exploration of Large Language Model Society"),
        ("2308.00352", "MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework"),
        ("2305.16291", "Voyager: An Open-Ended Embodied Agent with Large Language Models"),
        ("2303.17580", "HuggingGPT: Solving AI Tasks with ChatGPT and its Friends in Hugging Face"),
        ("2305.15334", "Gorilla: Large Language Model Connected with Massive APIs"),
        ("2309.07864", "The Rise and Potential of Large Language Model Based Agents: A Survey"),
    ],
    "Alignment & Instruction Tuning": [
        ("2203.02155", "Training language models to follow instructions with human feedback"),
        ("1706.03741", "Deep reinforcement learning from human preferences"),
        ("2009.01325", "Learning to summarize from human feedback"),
        ("2305.18290", "Direct Preference Optimization: Your Language Model is Secretly a Reward Model"),
        ("2212.08073", "Constitutional AI: Harmlessness from AI Feedback"),
        ("2109.01652", "Finetuned Language Models Are Zero-Shot Learners"),
        ("2210.11416", "Scaling Instruction-Finetuned Language Models"),
        ("2212.10560", "Self-Instruct: Aligning Language Models with Self-Generated Instructions"),
        ("2306.05685", "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena"),
    ],
    "Hallucination & Evaluation": [
        ("2109.07958", "TruthfulQA: Measuring How Models Mimic Human Falsehoods"),
        ("2202.03629", "Survey of Hallucination in Natural Language Generation"),
        ("2305.14251", "FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation"),
        ("2303.08896", "SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection for Generative Large Language Models"),
        ("2211.09110", "Holistic Evaluation of Language Models"),
        ("2009.03300", "Measuring Massive Multitask Language Understanding"),
    ],
    "Efficiency & Systems": [
        ("2205.14135", "FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness"),
        ("2309.06180", "Efficient Memory Management for Large Language Model Serving with PagedAttention"),
        ("2210.17323", "GPTQ: Accurate Post-Training Quantization for Generative Pre-trained Transformers"),
        ("2208.07339", "LLM.int8(): 8-bit Matrix Multiplication for Transformers at Scale"),
        ("1910.01108", "DistilBERT, a distilled version of BERT: smaller, faster, cheaper and lighter"),
        ("1503.02531", "Distilling the Knowledge in a Neural Network"),
        ("2211.17192", "Fast Inference from Transformers via Speculative Decoding"),
        ("1910.02054", "ZeRO: Memory Optimizations Toward Training Trillion Parameter Models"),
        ("1909.08053", "Megatron-LM: Training Multi-Billion Parameter Language Models Using Model Parallelism"),
    ],
    "Scientific Document Understanding": [
        ("1903.10676", "SciBERT: A Pretrained Language Model for Scientific Text"),
        ("2004.07180", "SPECTER: Document-level Representation Learning using Citation-informed Transformers"),
        ("2211.09085", "Galactica: A Large Language Model for Science"),
        ("1911.02782", "S2ORC: The Semantic Scholar Open Research Corpus"),
        ("1912.08777", "PEGASUS: Pre-training with Extracted Gap-sentences for Abstractive Summarization"),
        ("2004.15011", "TLDR: Extreme Summarization of Scientific Documents"),
        ("1804.05685", "A Discourse-Aware Attention Model for Abstractive Summarization of Long Documents"),
        ("2105.03011", "A Dataset of Information-Seeking Questions and Answers Anchored in Research Papers"),
        ("2004.14974", "Fact or Fiction: Verifying Scientific Claims"),
        ("2312.07559", "PaperQA: Retrieval-Augmented Generative Agent for Scientific Research"),
        ("2308.13418", "Nougat: Neural Optical Understanding for Academic Documents"),
    ],
}


def norm_title(t):
    return set(re.findall(r"[a-z0-9]+", t.lower()))


def title_match(a, b):
    A, B = norm_title(a), norm_title(b)
    return len(A & B) / max(1, len(A | B))


def parse_entries(xml_text):
    out = []
    for e in ET.fromstring(xml_text).findall("a:entry", NS):
        eid = e.findtext("a:id", default="", namespaces=NS)
        m = re.search(r"abs/([^v]+)(v\d+)?$", eid)
        if not m:
            continue
        out.append({
            "id": m.group(1),
            "title": re.sub(r"\s+", " ", e.findtext("a:title", default="", namespaces=NS)).strip(),
            "abstract": re.sub(r"\s+", " ", e.findtext("a:summary", default="", namespaces=NS)).strip(),
            "authors": [a.findtext("a:name", default="", namespaces=NS) for a in e.findall("a:author", NS)],
            "published": e.findtext("a:published", default="", namespaces=NS)[:10],
            "categories": [c.get("term") for c in e.findall("a:category", NS)],
        })
    return out


def api_get(params):
    for attempt in range(4):
        r = requests.get(API, params=params, headers=HEADERS, timeout=60)
        if r.status_code == 200:
            return r.text
        time.sleep(DELAY * (attempt + 2))
    r.raise_for_status()


def resolve_metadata():
    seeds = [(topic, aid, title) for topic, items in SEED.items() for aid, title in items]
    found = {}
    for i in range(0, len(seeds), 50):
        batch = seeds[i:i + 50]
        xml = api_get({"id_list": ",".join(a for _, a, _ in batch), "max_results": len(batch)})
        for e in parse_entries(xml):
            found[e["id"]] = e
        time.sleep(DELAY)
    papers = []
    for topic, aid, title in seeds:
        e = found.get(aid)
        if e and title_match(e["title"], title) >= 0.6:
            papers.append({**e, "topic": topic}); continue
        print(f"  ! id {aid} does not match '{title[:50]}' (got: {e['title'][:50] if e else None}); searching by title")
        words = [w for w in re.findall(r"[A-Za-z0-9]+", title) if len(w) > 3][:7]
        xml = api_get({"search_query": " AND ".join(f"ti:{w}" for w in words), "max_results": 5})
        time.sleep(DELAY)
        cands = sorted(parse_entries(xml), key=lambda c: -title_match(c["title"], title))
        if cands and title_match(cands[0]["title"], title) >= 0.6:
            print(f"    -> resolved to {cands[0]['id']}: {cands[0]['title'][:60]}")
            papers.append({**cands[0], "topic": topic})
        else:
            print(f"    -> could not resolve, skipping")
    return papers


def download_pdf(aid):
    path = os.path.join(RAW, aid.replace("/", "_") + ".pdf")
    if os.path.exists(path) and os.path.getsize(path) > 10000:
        return path
    for attempt in range(4):
        try:
            # export.arxiv.org is arXiv's official mirror for programmatic access
            r = requests.get(f"https://export.arxiv.org/pdf/{aid}", headers=HEADERS, timeout=120)
            if r.status_code == 200 and r.content[:4] == b"%PDF":
                with open(path, "wb") as f:
                    f.write(r.content)
                time.sleep(DELAY)
                return path
        except requests.RequestException:
            pass
        time.sleep(DELAY * (attempt + 2))
    return None


def extract_pages(path):
    from pypdf import PdfReader
    reader = PdfReader(path)
    pages = []
    for page in reader.pages[:MAX_PAGES]:
        try:
            pages.append(clean_text(page.extract_text() or ""))
        except Exception:
            pages.append("")
    return pages, len(reader.pages)


def main():
    os.makedirs(RAW, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    print(f"[1/3] Verifying {sum(len(v) for v in SEED.values())} seed papers against the arXiv API ...")
    papers = resolve_metadata()
    print(f"      {len(papers)} papers verified.")

    print("[2/3] Downloading PDFs (cached) ...")
    for n, p in enumerate(papers, 1):
        p["pdf_path"] = download_pdf(p["id"])
        print(f"      {n:3d}/{len(papers)} {'ok ' if p['pdf_path'] else 'ERR'} {p['id']}  {p['title'][:60]}")

    print("[3/3] Extracting, cleaning and chunking ...")
    chunks_out, papers_out = [], []
    for p in papers:
        if not p.get("pdf_path"):
            continue
        try:
            pages, n_pages = extract_pages(p["pdf_path"])
        except Exception as ex:
            print(f"      ! could not read {p['id']}: {ex}"); continue
        # Use the official arXiv abstract as chunk 0: clean, and always attributed to the Abstract.
        doc_chunks = [{"text": p["abstract"], "page_start": 1, "page_end": 1, "section": "Abstract", "heading": "Abstract"}]
        body = chunk_document(pages)
        doc_chunks += [c for c in body if c["section"] != "Abstract"]
        for j, c in enumerate(doc_chunks):
            chunks_out.append({"id": f"{p['id']}#{j}", "paper_id": p["id"], **c})
        papers_out.append({
            "id": p["id"], "title": p["title"], "authors": p["authors"], "year": int(p["published"][:4]),
            "published": p["published"], "topic": p["topic"], "categories": p["categories"],
            "abstract": p["abstract"], "url": f"https://arxiv.org/abs/{p['id']}",
            "n_pages": n_pages, "n_chunks": len(doc_chunks),
        })
        print(f"      {p['id']:<11} {n_pages:3d} pages -> {len(doc_chunks):4d} chunks")

    with open(os.path.join(OUT, "papers.jsonl"), "w", encoding="utf-8") as f:
        for p in papers_out:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, "chunks.jsonl"), "w", encoding="utf-8") as f:
        for c in chunks_out:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"\nDone: {len(papers_out)} papers, {len(chunks_out)} chunks -> data/corpus/")


if __name__ == "__main__":
    main()
