# OwnRAG retrieval evaluation

Corpus: 117 papers / 6,541 chunks. Paper-level relevance. Run on 2026-12-08.

## A. Hand-written questions (80)

Natural-language questions written by us, each labelled with the paper(s) that answer it.

| Retriever | Hit@1 | Hit@5 | Recall@10 | MRR | nDCG@10 | ms / query |
|---|---|---|---|---|---|---|
| BM25 (lexical) | 0.975 | **1.000** | **1.000** | 0.985 | 0.988 | 0.9 |
| LSA (latent semantic) | 0.963 | **1.000** | **1.000** | 0.979 | 0.982 | 6.3 |
| Dense (bge-small) | 0.887 | 0.988 | 0.988 | 0.935 | 0.944 | 6.8 |
| OwnRAG default: BM25 + LSA (RRF) | **0.988** | **1.000** | **1.000** | **0.992** | **0.993** | 11.6 |
| BM25 + Dense (RRF) | **0.988** | **1.000** | **1.000** | **0.992** | **0.993** | 13.0 |
| BM25 + LSA + Dense (RRF) | 0.975 | **1.000** | **1.000** | 0.988 | 0.991 | 22.3 |

## B. Masked Passage Attribution (400 queries, seed 42)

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
