"""Evaluate the GENERATION half of OwnRAG: do answers stick to the evidence, and does it refuse
questions our library cannot answer?

In-domain (30): 24 questions sampled (seed 7) from eval/questions.jsonl + 6 cross-paper questions.
Off-topic: 15 *test* questions from eval/offtopic_questions.jsonl (the 10 *calibration* ones are
reported separately, because they were used to set the answerability-gate thresholds).

Metrics
  Citation coverage   share of answer sentences carrying at least one [n] citation
  Invalid citations   share of [n] that point to no evidence chunk
  Citation support    share of cited sentences whose content words are >= 60% present in the cited
                      chunk(s) (a transparent lexical-entailment check we implement ourselves)
  Gold grounding      share of answers citing at least one chunk from a correct paper
  False refusals      in-domain questions answered with 'Not found in the library'
  Refusal rate        off-topic questions correctly answered with 'Not found in the library'
Control: the same answers with every citation re-pointed to a random *wrong* evidence chunk. A good
support metric must drop sharply on this control.

Usage (any OpenAI-compatible endpoint; defaults to a local Ollama llama3):
  python scripts/evaluate_generation.py
  python scripts/evaluate_generation.py --base-url https://api.groq.com/openai/v1 --model llama-3.3-70b-versatile --api-key gsk_...
"""
import argparse
import json
import os
import random
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles default to cp1252
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ownrag import get_shared  # noqa: E402
from ownrag.text import tokenize  # noqa: E402

EVAL = os.path.join(ROOT, "eval")
NOT_FOUND = "not found in the library"
CROSS_PAPER = [
    "How does LoRA compare with adapters and prefix tuning?",
    "What are the main ways to reduce hallucination in retrieval-augmented generation?",
    "Why does BM25 remain a strong baseline against dense retrievers?",
    "How do agents like ReAct and Reflexion use feedback from the environment?",
    "What makes FlashAttention faster than standard attention?",
    "How is RLHF different from Direct Preference Optimization?",
]
SUPPORT_THRESHOLD = 0.6


def llm_client(args):
    from openai import OpenAI
    client = OpenAI(base_url=args.base_url, api_key=args.api_key or "none", timeout=180)

    def call(system, user):
        r = client.chat.completions.create(model=args.model, temperature=0,
                                           messages=[{"role": "system", "content": system},
                                                     {"role": "user", "content": user}])
        out = r.choices[0].message.content or ""
        return re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
    return call


def answer_sentences(answer):
    """Split an answer into checkable sentences (markdown bullets and headings removed)."""
    out = []
    # keep a citation with the sentence it follows: "claim. [3] Next" -> "claim [3]. Next"
    answer = re.sub(r"([.!?])[ \t]*((?:\[\d+\][ \t]*)+)",
                    lambda m: " " + m.group(2).strip() + m.group(1) + " ", answer)
    for line in answer.split("\n"):
        line = re.sub(r"^\s*([-*•]|\d+[.)])\s+", "", line).strip().strip("*#").strip()
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\[(])", line):
            s = s.strip()
            if len(re.sub(r"\[\d+\]", "", s).split()) >= 5 and not s.endswith(":"):
                out.append(s)
    return out


def support(sentence, chunk_texts):
    words = set(tokenize(re.sub(r"\[\d+\]", "", sentence)))
    if not words:
        return 1.0
    evidence = set()
    for t in chunk_texts:
        evidence |= set(tokenize(t))
    return len(words & evidence) / len(words)


def score_answer(answer, hits, rng=None):
    """Citation metrics for one answer. With `rng`, citations are re-pointed to wrong chunks (control)."""
    k = len(hits)
    sents = answer_sentences(answer)
    cited_sents, supported, n_cites, invalid = 0, 0, 0, 0
    for s in sents:
        nums = [int(n) for n in re.findall(r"\[(\d+)\]", s)]
        n_cites += len(nums)
        valid = [n for n in nums if 1 <= n <= k]
        invalid += len(nums) - len(valid)
        if not valid:
            continue
        cited_sents += 1
        if rng is not None:
            valid = [rng.choice([m for m in range(1, k + 1) if m not in valid] or valid) for _ in valid]
        if support(s, [hits[n - 1]["text"] for n in valid]) >= SUPPORT_THRESHOLD:
            supported += 1
    return {"sentences": len(sents), "cited_sentences": cited_sents, "supported": supported,
            "citations": n_cites, "invalid": invalid}


def run_system(rag, questions, generate, use_gate=True, use_guard=True, cache=None):
    """Answer every question. Layers: answerability gate (before the LLM) and citation guard (after).
    `cache` reuses raw generations across ablations so every variant is judged on identical LLM output."""
    rows = []
    for q in questions:
        t0 = time.perf_counter()
        gate = rag.answerability(q["question"])
        hits, _ = rag.retrieve(q["question"], k=6)
        if use_gate and not gate["answerable"]:
            answer, status = rag.NOT_FOUND, "gated"
        else:
            key = q["question"]
            raw = cache.get(key) if cache is not None and key in cache else generate(q["question"], hits)
            if cache is not None:
                cache[key] = raw
            if use_guard:
                answer, status = rag.finalize_answer(raw, hits)
            else:
                answer = raw
                status = "refused" if raw.strip().lower().startswith(NOT_FOUND) else "raw"
        rows.append({**q, "answer": answer, "status": status, "gate": gate,
                     "refused": answer.strip().lower().startswith(NOT_FOUND),
                     "hits": hits, "seconds": round(time.perf_counter() - t0, 2)})
    return rows


def summarise(rows, in_domain: bool):
    n = len(rows)
    refused = sum(r["refused"] for r in rows)
    if not in_domain:
        return {"n": n, "refusal_rate": round(refused / n, 3)}
    answered = [r for r in rows if not r["refused"]]
    agg = {"sentences": 0, "cited_sentences": 0, "supported": 0, "citations": 0, "invalid": 0}
    ctrl = {"cited_sentences": 0, "supported": 0}
    rng = random.Random(0)
    for r in answered:
        m = score_answer(r["answer"], r["hits"])
        c = score_answer(r["answer"], r["hits"], rng=rng)
        for k2 in agg:
            agg[k2] += m[k2]
        ctrl["cited_sentences"] += c["cited_sentences"]; ctrl["supported"] += c["supported"]
    gold_rows = [r for r in answered if r.get("gold")]
    grounded = 0
    for r in gold_rows:
        cited = {int(x) for x in re.findall(r"\[(\d+)\]", r["answer"])}
        if any(r["hits"][c - 1]["paper_id"] in r["gold"] for c in cited if 1 <= c <= len(r["hits"])):
            grounded += 1
    div = lambda a, b: round(a / b, 3) if b else None
    return {"n": n, "false_refusal_rate": div(refused, n),
            "citation_coverage": div(agg["cited_sentences"], agg["sentences"]),
            "invalid_citation_rate": div(agg["invalid"], agg["citations"]),
            "citation_support": div(agg["supported"], agg["cited_sentences"]),
            "control_support_wrong_chunks": div(ctrl["supported"], ctrl["cited_sentences"]),
            "gold_grounding": div(grounded, len(gold_rows)),
            "avg_seconds": round(sum(r["seconds"] for r in rows) / n, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default=os.environ.get("EVAL_BASE_URL", "http://localhost:11434/v1"))
    ap.add_argument("--model", default=os.environ.get("EVAL_MODEL", "llama3"))
    ap.add_argument("--api-key", default=os.environ.get("LLM_API_KEY", ""))
    args = ap.parse_args()

    rag = get_shared()
    hand = [json.loads(l) for l in open(os.path.join(EVAL, "questions.jsonl"), encoding="utf-8")]
    in_domain = random.Random(7).sample(hand, 24) + [{"qid": f"x{i + 1}", "question": q, "gold": []}
                                                     for i, q in enumerate(CROSS_PAPER)]
    off = [json.loads(l) for l in open(os.path.join(EVAL, "offtopic_questions.jsonl"), encoding="utf-8")]
    off_test = [o for o in off if o["split"] == "test"]
    off_calib = [o for o in off if o["split"] == "calibration"]

    call = llm_client(args)
    cache_path = os.path.join(EVAL, "generation_cache.json")
    disk = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    llm_seconds = []                         # real generation time per call (stored with the cache)

    def gen_llm(question, hits):
        system, user = rag.build_prompt(question, hits)
        key = f"{args.model}||{user}"          # raw outputs are cached so re-scoring needs no LLM calls
        if key not in disk or isinstance(disk[key], str):
            t0 = time.perf_counter()
            answer = call(system, user)
            disk[key] = {"answer": answer, "seconds": round(time.perf_counter() - t0, 2)}
            json.dump(disk, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False)
        llm_seconds.append(disk[key]["seconds"])
        return disk[key]["answer"]

    def gen_extractive(question, hits):
        return rag.extractive_answer(question, hits)

    print(f"LLM: {args.model} @ {args.base_url}")
    results, samples = {}, {}
    for name, gen in (("llm", gen_llm), ("extractive", gen_extractive)):
        t = time.time()
        cache = {}
        rows_in = run_system(rag, in_domain, gen, cache=cache)
        rows_off_raw = run_system(rag, off_test, gen, use_gate=False, use_guard=False, cache=cache)
        rows_off_guard = run_system(rag, off_test, gen, use_gate=False, use_guard=True, cache=cache)
        rows_off = run_system(rag, off_test, gen, cache=cache)
        rows_calib = run_system(rag, off_calib, gen, cache=cache)
        rows_off_nogate = rows_off_raw
        results[name] = {"in_domain": summarise(rows_in, True),
                         "off_topic_test_full_system": summarise(rows_off, False),
                         "off_topic_test_guard_only": summarise(rows_off_guard, False),
                         "off_topic_test_raw_generator": summarise(rows_off_raw, False),
                         "off_topic_calibration_full_system": summarise(rows_calib, False),
                         "in_domain_blocked_uncited": sum(r["status"] == "blocked_uncited" for r in rows_in)}
        samples[name] = [{"question": r["question"], "answer": r["answer"],
                          "evidence": [f"[{h['rank']}] {h['paper']['title']} p.{h['page_start']}" for h in r["hits"]]}
                         for r in rows_in[:5] + rows_off_nogate[:3]]
        print(f"\n== {name} ({time.time() - t:.0f}s) ==")
        print(json.dumps(results[name], indent=2))
    gate_only = sum(not rag.answerability(o["question"])["answerable"] for o in off_test) / len(off_test)
    gate_false = sum(not rag.answerability(q["question"])["answerable"] for q in hand) / len(hand)

    out = {"date": time.strftime("%Y-%m-%d"), "model": args.model, "endpoint": args.base_url,
           "support_threshold": SUPPORT_THRESHOLD, "results": results,
           "gate": {"off_topic_test_refused_by_gate_alone": round(gate_only, 3),
                    "in_domain_80_refused_by_gate": round(gate_false, 3)},
           "samples": samples}
    json.dump(out, open(os.path.join(EVAL, "generation_results.json"), "w", encoding="utf-8"), indent=2,
              ensure_ascii=False)

    L, E = results["llm"], results["extractive"]
    timed = [t for t in llm_seconds if t is not None]
    llm_avg = f"{sum(timed) / len(timed):.1f} s" if timed else "n/a (cached)"
    pct = lambda v: "–" if v is None else f"{v:.0%}"
    md = [f"# OwnRAG answer-quality evaluation", "",
          f"Generator: `{args.model}` (local, via Ollama) vs our extractive (no-LLM) answerer. Run on {out['date']}.",
          f"In-domain: {L['in_domain']['n']} questions (24 sampled hand-written + 6 cross-paper). Off-topic test: "
          f"{len(off_test)} questions never used for calibration.", "",
          "| Metric | LLM answers | Extractive answers |", "|---|---|---|"]
    for key, label in [("citation_coverage", "Citation coverage (sentences with a citation)"),
                       ("citation_support", "Citation support (cited sentence backed by its chunk)"),
                       ("control_support_wrong_chunks", "↳ control: same answers, citations pointed at wrong chunks"),
                       ("invalid_citation_rate", "Invalid citations (number points to no evidence)"),
                       ("gold_grounding", "Cites a correct paper (questions with known answer)"),
                       ("false_refusal_rate", "False refusals on in-domain questions")]:
        md.append(f"| {label} | {pct(L['in_domain'][key])} | {pct(E['in_domain'][key])} |")
    for key, label in [("off_topic_test_raw_generator", "Off-topic refused: generator alone (no safety layers)"),
                       ("off_topic_test_guard_only", "Off-topic refused: generator + citation guard"),
                       ("off_topic_test_full_system", "Off-topic refused: full system (gate + generator + guard)")]:
        md.append(f"| {label} | {pct(L[key]['refusal_rate'])} | {pct(E[key]['refusal_rate'])} |")
    md += [
           f"| Avg. LLM generation time per answer (local GPU) | {llm_avg} | n/a (no LLM) |", "",
           f"Answerability gate alone refuses {gate_only:.0%} of off-topic test questions and "
           f"{gate_false:.0%} of all 80 in-domain questions.", "",
           f"Citation support threshold: ≥ {SUPPORT_THRESHOLD:.0%} of a sentence's content words must occur in the "
           "chunk(s) it cites. The control row shows the check is meaningful: support collapses when citations point "
           "at the wrong evidence. Lexical overlap cannot judge paraphrases or logical errors, so it is a lower-bound "
           "proxy, not a full factuality judgement. Sample answers are in `eval/generation_results.json`."]
    open(os.path.join(EVAL, "GENERATION_RESULTS.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n" + "\n".join(md))


if __name__ == "__main__":
    main()
