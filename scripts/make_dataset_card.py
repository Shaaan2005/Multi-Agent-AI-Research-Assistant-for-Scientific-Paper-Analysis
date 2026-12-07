"""Generate DATASET.md (the dataset card) from data/corpus + data/index/stats.json.

Run after build_index.py:  python scripts/make_dataset_card.py
"""
import json
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
papers = [json.loads(l) for l in open(os.path.join(ROOT, "data", "corpus", "papers.jsonl"), encoding="utf-8")]
S = json.load(open(os.path.join(ROOT, "data", "index", "stats.json"), encoding="utf-8"))
by_topic = defaultdict(list)
for p in papers:
    by_topic[p["topic"]].append(p)

lines = [
    "# Dataset Card: AI Research Library (OwnRAG corpus)",
    "",
    "Our own retrieval corpus for the Multi-Agent AI Research Assistant: the full text of landmark research",
    "papers on large language models, retrieval, agents and scientific-document understanding, i.e. the",
    "same field the assistant is built to analyse.",
    "",
    "## At a glance",
    "",
    "| Property | Value |",
    "|---|---|",
    f"| Papers | {S['n_papers']} |",
    f"| Pages processed (≤ 40 per paper, references and appendices removed) | {S['n_pages']:,} |",
    f"| Chunks | {S['n_chunks']:,} |",
    f"| Words | {S['n_words']:,} |",
    f"| Average chunk length | {S['avg_chunk_words']} words |",
    f"| Publication years | {S['years'][0]}–{S['years'][1]} |",
    f"| Topics | {len(S['topics'])} |",
    f"| Built | {S['built']} |",
    "",
    "## How it was collected",
    "",
    "1. **Curation.** We hand-picked papers in 8 topic areas (list below): the foundational and most-cited work",
    "   that a student or researcher in this field is expected to know. The seed list lives in",
    "   `scripts/build_dataset.py`.",
    "2. **Verification.** Every arXiv id is checked against the arXiv API and must match the expected title;",
    "   mismatches are re-resolved by title search.",
    "3. **Download.** PDFs are fetched from arXiv's export mirror, rate-limited per arXiv's access policy.",
    "   Raw PDFs are not stored in the repository (`data/raw_pdfs/` is git-ignored); the script re-creates them.",
    "4. **Extraction & cleaning.** Page-by-page text extraction (pypdf), ligature and hyphenation repair,",
    "   control-character removal. Everything after the *References* heading is dropped.",
    "5. **Structuring.** Section headings (numbered, un-numbered and small-caps) are detected and mapped to",
    "   canonical sections: Abstract, Introduction, Related Work, Method, Experiments, Results, Limitations,",
    "   Conclusion (other headings → Body; generic sub-headings inherit their parent section).",
    "6. **Chunking.** Sentence-aware chunks of ~170 words with ~35 words of overlap. Chunks never cross a",
    "   section boundary and keep their start/end page for citation. The official arXiv abstract is chunk 0.",
    "",
    "## Files",
    "",
    "| File | Content |",
    "|---|---|",
    "| `data/corpus/papers.jsonl` | one record per paper: id, title, authors, year, topic, categories, abstract, url, n_pages, n_chunks |",
    "| `data/corpus/chunks.jsonl` | one record per chunk: id, paper_id, text, page_start, page_end, section, heading |",
    "| `data/index/` | BM25, LSA and dense indexes built from the chunks (`scripts/build_index.py`) |",
    "| `eval/questions.jsonl` | our hand-written evaluation questions with gold paper ids |",
    "",
    "## Section distribution",
    "",
    "| Section | Chunks |",
    "|---|---|",
] + [f"| {k} | {v:,} |" for k, v in sorted(S["sections"].items(), key=lambda kv: -kv[1])] + [
    "",
    "## Papers by topic",
    "",
]
for topic in sorted(by_topic, key=lambda t: -len(by_topic[t])):
    lines.append(f"### {topic} ({len(by_topic[topic])})\n")
    for p in sorted(by_topic[topic], key=lambda p: p["year"]):
        lines.append(f"- {p['title']} ({p['year']}), [arXiv:{p['id']}]({p['url']}), {p['n_chunks']} chunks")
    lines.append("")
lines += [
    "## Licence and intended use",
    "",
    "Papers are distributed by arXiv under their authors' chosen licences. We store extracted text only for",
    "non-commercial academic research and education (this course project), always with attribution and a link",
    "to the original paper; the raw PDFs are not redistributed.",
    "",
    "## Known limitations",
    "",
    "- PDF extraction loses tables, figures and most mathematical notation; equations appear as flattened text.",
    "- Heading detection is heuristic, so some chunks are labelled *Body* instead of a specific section.",
    "- Pages beyond 40 per paper (mostly appendices) are not included.",
    "- The corpus is deliberately focused on one field (AI/NLP), so questions from other fields will (correctly)",
    "  return 'Not found in the library'.",
]
open(os.path.join(ROOT, "DATASET.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("DATASET.md written")
