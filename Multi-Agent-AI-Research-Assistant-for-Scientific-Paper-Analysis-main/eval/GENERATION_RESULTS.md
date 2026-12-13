# OwnRAG answer-quality evaluation

Generator: `llama3` (local, via Ollama) vs our extractive (no-LLM) answerer. Run on 2026-12-08.
In-domain: 30 questions (24 sampled hand-written + 6 cross-paper). Off-topic test: 15 questions never used for calibration.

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

Citation support threshold: ≥ 60% of a sentence's content words must occur in the chunk(s) it cites. The control row shows the check is meaningful: support collapses when citations point at the wrong evidence. Lexical overlap cannot judge paraphrases or logical errors, so it is a lower-bound proxy, not a full factuality judgement. Sample answers are in `eval/generation_results.json`.
