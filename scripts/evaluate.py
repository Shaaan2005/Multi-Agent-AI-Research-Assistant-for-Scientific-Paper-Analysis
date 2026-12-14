"""Evaluate OwnRAG retrieval on two benchmarks built from our own dataset.

Benchmark A: Hand-written questions (eval/questions.jsonl)
    80 natural-language questions written by us, each labelled with the paper(s) that answer it.
    Measures: can a user who describes an idea find the right paper?

Benchmark B: Masked Passage Attribution, MPA (eval/mpa_queries.jsonl, generated here)
    Inspired by the Inverse Cloze Task (Lee et al., 2019). We sample a sentence from deep inside a
    paper (Method / Experiments / Results / ... never the abstract), HIDE every chunk that contains it,
    and ask the retriever to find the source paper from its remaining passages. Exact word overlap
    cannot solve this, so it separates lexical from semantic retrieval far better than Benchmark A.

Paper-level metrics (best chunk per paper):
  Hit@k     share of queries with a correct paper in the top k
  Recall@10 share of all correct papers found in the top 10
  MRR       mean reciprocal rank of the first correct paper
  nDCG@10   rank-discounted gain with binary relevance

Outputs: eval/results.json, eval/RESULTS.md, eval/results_chart.png
Run:     python scripts/evaluate.py
"""
import json
import math
import os
import random
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles default to cp1252
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ownrag import OwnRAG  # noqa: E402
from ownrag.text import split_sentences  # noqa: E402

EVAL = os.path.join(ROOT, "eval")
CONFIGS = [
    ("bm25", "BM25 (lexical)"),
    ("lsa", "LSA (latent semantic)"),
    ("dense", "Dense (bge-small)"),
    ("bm25+lsa", "OwnRAG default: BM25 + LSA (RRF)"),
    ("bm25+dense", "BM25 + Dense (RRF)"),
    ("hybrid", "BM25 + LSA + Dense (RRF)"),
]
MPA_N, MPA_SEED = 400, 42
MPA_SECTIONS = {"Method", "Experiments", "Results", "Body", "Related Work", "Conclusion", "Limitations"}


# ---------------------------------------------------------------------------- benchmarks
def load_handwritten(rag):
    qs = [json.loads(l) for l in open(os.path.join(EVAL, "questions.jsonl"), encoding="utf-8")]
    qs = [dict(q, gold=[g for g in q["gold"] if g in rag.papers]) for q in qs]
    return [dict(q, exclude=None) for q in qs if q["gold"]]


def build_mpa(rag):
    """Sample informative sentences from body chunks; hide every chunk that contains them."""
    path = os.path.join(EVAL, "mpa_queries.jsonl")
    rng = random.Random(MPA_SEED)
    candidates = [i for i, c in enumerate(rag.chunks) if c["section"] in MPA_SECTIONS]
    rng.shuffle(candidates)
    out, used = [], set()
    for ci in candidates:
        c = rag.chunks[ci]
        sents = [s for s in split_sentences(c["text"])
                 if 15 <= len(s.split()) <= 45
                 and sum(ch.isalpha() for ch in s) / len(s) > 0.8      # prose, not a table dump
                 and len(re.findall(r"\d", s)) <= 4
                 and not re.search(r"\b(Figure|Fig\.|Table|Appendix)\b", s)]
        if not sents:
            continue
        s = rng.choice(sents)
        key = s[:80]
        if key in used:
            continue
        used.add(key)
        pid = c["paper_id"]
        hidden = [j for j, d in enumerate(rag.chunks) if d["paper_id"] == pid and key[:60] in d["text"]]
        out.append({"qid": f"mpa{len(out) + 1:03d}", "question": s, "gold": [pid], "source_chunk": c["id"],
                    "section": c["section"], "exclude": hidden})
        if len(out) >= MPA_N:
            break
    with open(path, "w", encoding="utf-8") as f:
        for q in out:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    return out


# ---------------------------------------------------------------------------- metrics
def metrics_for(ranked, gold):
    gold = set(gold)
    first = next((r for r, pid in enumerate(ranked, 1) if pid in gold), None)
    out = {"rr": 1 / first if first else 0.0, "first_rank": first}
    for k in (1, 3, 5, 10):
        top = set(ranked[:k])
        out[f"hit@{k}"] = float(bool(top & gold))
        out[f"recall@{k}"] = len(top & gold) / len(gold)
    dcg = sum(1 / math.log2(r + 1) for r, pid in enumerate(ranked[:10], 1) if pid in gold)
    idcg = sum(1 / math.log2(r + 1) for r in range(1, min(len(gold), 10) + 1))
    out["ndcg@10"] = dcg / idcg
    return out


def run_benchmark(rag, queries, name):
    results, per_q = {}, {}
    print(f"\n== {name}: {len(queries)} queries ==")
    for mode, label in CONFIGS:
        if "dense" in mode and rag.dense is None:
            print(f"skip {mode}: dense encoder unavailable"); continue
        rows, t0 = [], time.perf_counter()
        for q in queries:
            ex = set(q["exclude"]) if q.get("exclude") else None
            m = metrics_for(rag.rank_papers(q["question"], mode=mode, exclude=ex), q["gold"])
            rows.append(m)
            per_q.setdefault(q["qid"], {})[mode] = m["first_rank"]
        n = len(rows)
        agg = {k: round(sum(r[k] for r in rows) / n, 4) for k in rows[0] if k != "first_rank"}
        agg["mrr"] = agg.pop("rr")
        agg["latency_ms"] = round((time.perf_counter() - t0) / n * 1000, 1)
        agg["label"] = label
        results[mode] = agg
        print(f"{label:<44} Hit@1 {agg['hit@1']:.3f}  Hit@5 {agg['hit@5']:.3f}  Recall@10 {agg['recall@10']:.3f}  "
              f"MRR {agg['mrr']:.3f}  nDCG@10 {agg['ndcg@10']:.3f}  {agg['latency_ms']} ms/q")
    return results, per_q


def md_table(results):
    keys = ("hit@1", "hit@5", "recall@10", "mrr", "ndcg@10")
    best = {k: max(r[k] for r in results.values()) for k in keys}
    lines = ["| Retriever | Hit@1 | Hit@5 | Recall@10 | MRR | nDCG@10 | ms / query |", "|---|---|---|---|---|---|---|"]
    for r in results.values():
        cells = [f"**{r[k]:.3f}**" if r[k] == best[k] else f"{r[k]:.3f}" for k in keys]
        lines.append(f"| {r['label']} | " + " | ".join(cells) + f" | {r['latency_ms']} |")
    return lines


def main():
    rag = OwnRAG()
    bench_a = load_handwritten(rag)
    bench_b = build_mpa(rag)
    print(f"{len(rag.papers)} papers, {len(rag.chunks)} chunks")
    res_a, pq_a = run_benchmark(rag, bench_a, "A. Hand-written questions")
    res_b, pq_b = run_benchmark(rag, bench_b, "B. Masked Passage Attribution")

    date = time.strftime("%Y-%m-%d")
    out = {"date": date, "n_papers": len(rag.papers), "n_chunks": len(rag.chunks),
           "n_questions": len(bench_a), "results": res_a, "per_question_first_rank": pq_a,
           "mpa": {"n_queries": len(bench_b), "seed": MPA_SEED, "results": res_b, "per_query_first_rank": pq_b}}
    json.dump(out, open(os.path.join(EVAL, "results.json"), "w", encoding="utf-8"), indent=2)

    lines = ["# OwnRAG retrieval evaluation", "",
             f"Corpus: {len(rag.papers)} papers / {len(rag.chunks):,} chunks. Paper-level relevance. Run on {date}.", "",
             f"## A. Hand-written questions ({len(bench_a)})", "",
             "Natural-language questions written by us, each labelled with the paper(s) that answer it.", ""]
    lines += md_table(res_a)
    lines += ["", f"## B. Masked Passage Attribution ({len(bench_b)} queries, seed {MPA_SEED})", "",
              "A sentence sampled from deep inside a paper (never the abstract); every chunk containing it is hidden,",
              "so the retriever must recognise the paper from its *other* passages (Inverse-Cloze-style).", ""]
    lines += md_table(res_b)
    lines += ["", "Hit@k: share of queries with a correct paper in the top k. Recall@10: share of all correct papers in",
              "the top 10. MRR: mean of 1/rank of the first correct paper. nDCG@10: rank-discounted gain.",
              "Fusion weights were fixed in advance, not tuned on these queries."]
    open(os.path.join(EVAL, "RESULTS.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        metrics = [("hit@1", "Hit@1"), ("hit@5", "Hit@5"), ("mrr", "MRR"), ("ndcg@10", "nDCG@10")]
        colors = {"bm25": "#94a3b8", "lsa": "#a78bfa", "dense": "#38bdf8", "bm25+lsa": "#4f46e5",
                  "bm25+dense": "#7dd3fc", "hybrid": "#c4b5fd"}
        fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), dpi=150, sharey=True)
        for ax, (title, res) in zip(axes, [(f"A. Hand-written questions (n={len(bench_a)})", res_a),
                                           (f"B. Masked Passage Attribution (n={len(bench_b)})", res_b)]):
            modes = list(res)
            x = np.arange(len(metrics)); w = 0.8 / len(modes)
            for i, m in enumerate(modes):
                vals = [res[m][k] for k, _ in metrics]
                bars = ax.bar(x + (i - (len(modes) - 1) / 2) * w, vals, w * 0.92, label=res[m]["label"], color=colors[m])
                if m == "bm25+lsa":
                    for b, v in zip(bars, vals):
                        ax.text(b.get_x() + b.get_width() / 2, v + 0.012, f"{v:.2f}", ha="center", fontsize=7)
            ax.set_xticks(x, [l for _, l in metrics]); ax.set_ylim(0, 1.08); ax.set_title(title, fontsize=10)
            ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", alpha=0.25)
        axes[0].set_ylabel("score")
        axes[1].legend(fontsize=7, frameon=False, loc="upper right", ncol=2)
        fig.suptitle(f"OwnRAG retrieval quality on our corpus ({len(rag.papers)} papers, {len(rag.chunks):,} chunks)")
        fig.tight_layout(); fig.savefig(os.path.join(EVAL, "results_chart.png"))
        print("\nchart -> eval/results_chart.png")
    except ImportError:
        print("matplotlib not installed: skipped chart")


if __name__ == "__main__":
    main()
