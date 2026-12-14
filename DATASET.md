# Dataset Card: AI Research Library (OwnRAG corpus)

Our own retrieval corpus for the Multi-Agent AI Research Assistant: the full text of landmark research
papers on large language models, retrieval, agents and scientific-document understanding, i.e. the
same field the assistant is built to analyse.

## At a glance

| Property | Value |
|---|---|
| Papers | 117 |
| Pages processed (≤ 40 per paper, references and appendices removed) | 3,221 |
| Chunks | 6,541 |
| Words | 953,798 |
| Average chunk length | 145.8 words |
| Publication years | 2015–2024 |
| Topics | 8 |
| Built | 2026-12-08 |

## How it was collected

1. **Curation.** We hand-picked papers in 8 topic areas (list below): the foundational and most-cited work
   that a student or researcher in this field is expected to know. The seed list lives in
   `scripts/build_dataset.py`.
2. **Verification.** Every arXiv id is checked against the arXiv API and must match the expected title;
   mismatches are re-resolved by title search.
3. **Download.** PDFs are fetched from arXiv's export mirror, rate-limited per arXiv's access policy.
   Raw PDFs are not stored in the repository (`data/raw_pdfs/` is git-ignored); the script re-creates them.
4. **Extraction & cleaning.** Page-by-page text extraction (pypdf), ligature and hyphenation repair,
   control-character removal. Everything after the *References* heading is dropped.
5. **Structuring.** Section headings (numbered, un-numbered and small-caps) are detected and mapped to
   canonical sections: Abstract, Introduction, Related Work, Method, Experiments, Results, Limitations,
   Conclusion (other headings → Body; generic sub-headings inherit their parent section).
6. **Chunking.** Sentence-aware chunks of ~170 words with ~35 words of overlap. Chunks never cross a
   section boundary and keep their start/end page for citation. The official arXiv abstract is chunk 0.

## Files

| File | Content |
|---|---|
| `data/corpus/papers.jsonl` | one record per paper: id, title, authors, year, topic, categories, abstract, url, n_pages, n_chunks |
| `data/corpus/chunks.jsonl` | one record per chunk: id, paper_id, text, page_start, page_end, section, heading |
| `data/index/` | BM25, LSA and dense indexes built from the chunks (`scripts/build_index.py`) |
| `eval/questions.jsonl` | our hand-written evaluation questions with gold paper ids |

## Section distribution

| Section | Chunks |
|---|---|
| Method | 1,766 |
| Results | 1,078 |
| Experiments | 1,056 |
| Body | 866 |
| Introduction | 749 |
| Related Work | 565 |
| Conclusion | 198 |
| Limitations | 146 |
| Abstract | 117 |

## Papers by topic

### Retrieval & RAG (32)

- MS MARCO: A Human Generated MAchine Reading COmprehension Dataset (2016), [arXiv:1611.09268](https://arxiv.org/abs/1611.09268), 39 chunks
- HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering (2018), [arXiv:1809.09600](https://arxiv.org/abs/1809.09600), 47 chunks
- Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks (2019), [arXiv:1908.10084](https://arxiv.org/abs/1908.10084), 38 chunks
- Passage Re-ranking with BERT (2019), [arXiv:1901.04085](https://arxiv.org/abs/1901.04085), 12 chunks
- Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (2020), [arXiv:2005.11401](https://arxiv.org/abs/2005.11401), 35 chunks
- Dense Passage Retrieval for Open-Domain Question Answering (2020), [arXiv:2004.04906](https://arxiv.org/abs/2004.04906), 49 chunks
- REALM: Retrieval-Augmented Language Model Pre-Training (2020), [arXiv:2002.08909](https://arxiv.org/abs/2002.08909), 45 chunks
- Leveraging Passage Retrieval with Generative Models for Open Domain Question Answering (2020), [arXiv:2007.01282](https://arxiv.org/abs/2007.01282), 22 chunks
- ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT (2020), [arXiv:2004.12832](https://arxiv.org/abs/2004.12832), 63 chunks
- Approximate Nearest Neighbor Negative Contrastive Learning for Dense Text Retrieval (2020), [arXiv:2007.00808](https://arxiv.org/abs/2007.00808), 36 chunks
- Improving language models by retrieving from trillions of tokens (2021), [arXiv:2112.04426](https://arxiv.org/abs/2112.04426), 75 chunks
- ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction (2021), [arXiv:2112.01488](https://arxiv.org/abs/2112.01488), 53 chunks
- Unsupervised Dense Information Retrieval with Contrastive Learning (2021), [arXiv:2112.09118](https://arxiv.org/abs/2112.09118), 59 chunks
- BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models (2021), [arXiv:2104.08663](https://arxiv.org/abs/2104.08663), 45 chunks
- SPLADE: Sparse Lexical and Expansion Model for First Stage Ranking (2021), [arXiv:2107.05720](https://arxiv.org/abs/2107.05720), 27 chunks
- Atlas: Few-shot Learning with Retrieval Augmented Language Models (2022), [arXiv:2208.03299](https://arxiv.org/abs/2208.03299), 82 chunks
- Precise Zero-Shot Dense Retrieval without Relevance Labels (2022), [arXiv:2212.10496](https://arxiv.org/abs/2212.10496), 30 chunks
- Text Embeddings by Weakly-Supervised Contrastive Pre-training (2022), [arXiv:2212.03533](https://arxiv.org/abs/2212.03533), 36 chunks
- Demonstrate-Search-Predict: Composing retrieval and language models for knowledge-intensive NLP (2022), [arXiv:2212.14024](https://arxiv.org/abs/2212.14024), 74 chunks
- MTEB: Massive Text Embedding Benchmark (2022), [arXiv:2210.07316](https://arxiv.org/abs/2210.07316), 52 chunks
- Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection (2023), [arXiv:2310.11511](https://arxiv.org/abs/2310.11511), 52 chunks
- Lost in the Middle: How Language Models Use Long Contexts (2023), [arXiv:2307.03172](https://arxiv.org/abs/2307.03172), 51 chunks
- In-Context Retrieval-Augmented Language Models (2023), [arXiv:2302.00083](https://arxiv.org/abs/2302.00083), 48 chunks
- REPLUG: Retrieval-Augmented Black-Box Language Models (2023), [arXiv:2301.12652](https://arxiv.org/abs/2301.12652), 37 chunks
- Dense X Retrieval: What Retrieval Granularity Should We Use? (2023), [arXiv:2312.06648](https://arxiv.org/abs/2312.06648), 45 chunks
- Retrieval-Augmented Generation for Large Language Models: A Survey (2023), [arXiv:2312.10997](https://arxiv.org/abs/2312.10997), 80 chunks
- Ragas: Automated Evaluation of Retrieval Augmented Generation (2023), [arXiv:2309.15217](https://arxiv.org/abs/2309.15217), 24 chunks
- Query Rewriting for Retrieval-Augmented Large Language Models (2023), [arXiv:2305.14283](https://arxiv.org/abs/2305.14283), 43 chunks
- Active Retrieval Augmented Generation (2023), [arXiv:2305.06983](https://arxiv.org/abs/2305.06983), 42 chunks
- RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval (2024), [arXiv:2401.18059](https://arxiv.org/abs/2401.18059), 41 chunks
- Corrective Retrieval Augmented Generation (2024), [arXiv:2401.15884](https://arxiv.org/abs/2401.15884), 42 chunks
- From Local to Global: A Graph RAG Approach to Query-Focused Summarization (2024), [arXiv:2404.16130](https://arxiv.org/abs/2404.16130), 52 chunks

### Foundation Models & Scaling (23)

- Attention Is All You Need (2017), [arXiv:1706.03762](https://arxiv.org/abs/1706.03762), 34 chunks
- Outrageously Large Neural Networks: The Sparsely-Gated Mixture-of-Experts Layer (2017), [arXiv:1701.06538](https://arxiv.org/abs/1701.06538), 40 chunks
- BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding (2018), [arXiv:1810.04805](https://arxiv.org/abs/1810.04805), 47 chunks
- RoBERTa: A Robustly Optimized BERT Pretraining Approach (2019), [arXiv:1907.11692](https://arxiv.org/abs/1907.11692), 48 chunks
- Exploring the Limits of Transfer Learning with a Unified Text-to-Text Transformer (2019), [arXiv:1910.10683](https://arxiv.org/abs/1910.10683), 157 chunks
- BART: Denoising Sequence-to-Sequence Pre-training for Natural Language Generation, Translation, and Comprehension (2019), [arXiv:1910.13461](https://arxiv.org/abs/1910.13461), 41 chunks
- ELECTRA: Pre-training Text Encoders as Discriminators Rather Than Generators (2020), [arXiv:2003.10555](https://arxiv.org/abs/2003.10555), 45 chunks
- Language Models are Few-Shot Learners (2020), [arXiv:2005.14165](https://arxiv.org/abs/2005.14165), 167 chunks
- Scaling Laws for Neural Language Models (2020), [arXiv:2001.08361](https://arxiv.org/abs/2001.08361), 104 chunks
- Longformer: The Long-Document Transformer (2020), [arXiv:2004.05150](https://arxiv.org/abs/2004.05150), 50 chunks
- Big Bird: Transformers for Longer Sequences (2020), [arXiv:2007.14062](https://arxiv.org/abs/2007.14062), 47 chunks
- Switch Transformers: Scaling to Trillion Parameter Models with Simple and Efficient Sparsity (2021), [arXiv:2101.03961](https://arxiv.org/abs/2101.03961), 101 chunks
- RoFormer: Enhanced Transformer with Rotary Position Embedding (2021), [arXiv:2104.09864](https://arxiv.org/abs/2104.09864), 45 chunks
- Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation (2021), [arXiv:2108.12409](https://arxiv.org/abs/2108.12409), 48 chunks
- Training Compute-Optimal Large Language Models (2022), [arXiv:2203.15556](https://arxiv.org/abs/2203.15556), 53 chunks
- PaLM: Scaling Language Modeling with Pathways (2022), [arXiv:2204.02311](https://arxiv.org/abs/2204.02311), 172 chunks
- Emergent Abilities of Large Language Models (2022), [arXiv:2206.07682](https://arxiv.org/abs/2206.07682), 50 chunks
- LLaMA: Open and Efficient Foundation Language Models (2023), [arXiv:2302.13971](https://arxiv.org/abs/2302.13971), 52 chunks
- Llama 2: Open Foundation and Fine-Tuned Chat Models (2023), [arXiv:2307.09288](https://arxiv.org/abs/2307.09288), 132 chunks
- Mistral 7B (2023), [arXiv:2310.06825](https://arxiv.org/abs/2310.06825), 23 chunks
- GPT-4 Technical Report (2023), [arXiv:2303.08774](https://arxiv.org/abs/2303.08774), 62 chunks
- Mamba: Linear-Time Sequence Modeling with Selective State Spaces (2023), [arXiv:2312.00752](https://arxiv.org/abs/2312.00752), 72 chunks
- Mixtral of Experts (2024), [arXiv:2401.04088](https://arxiv.org/abs/2401.04088), 25 chunks

### Reasoning, Prompting & Agents (17)

- Chain-of-Thought Prompting Elicits Reasoning in Large Language Models (2022), [arXiv:2201.11903](https://arxiv.org/abs/2201.11903), 43 chunks
- Self-Consistency Improves Chain of Thought Reasoning in Language Models (2022), [arXiv:2203.11171](https://arxiv.org/abs/2203.11171), 55 chunks
- Least-to-Most Prompting Enables Complex Reasoning in Large Language Models (2022), [arXiv:2205.10625](https://arxiv.org/abs/2205.10625), 38 chunks
- Large Language Models are Zero-Shot Reasoners (2022), [arXiv:2205.11916](https://arxiv.org/abs/2205.11916), 48 chunks
- Measuring and Narrowing the Compositionality Gap in Language Models (2022), [arXiv:2210.03350](https://arxiv.org/abs/2210.03350), 47 chunks
- ReAct: Synergizing Reasoning and Acting in Language Models (2022), [arXiv:2210.03629](https://arxiv.org/abs/2210.03629), 49 chunks
- Tree of Thoughts: Deliberate Problem Solving with Large Language Models (2023), [arXiv:2305.10601](https://arxiv.org/abs/2305.10601), 47 chunks
- Toolformer: Language Models Can Teach Themselves to Use Tools (2023), [arXiv:2302.04761](https://arxiv.org/abs/2302.04761), 59 chunks
- Reflexion: Language Agents with Verbal Reinforcement Learning (2023), [arXiv:2303.11366](https://arxiv.org/abs/2303.11366), 39 chunks
- Generative Agents: Interactive Simulacra of Human Behavior (2023), [arXiv:2304.03442](https://arxiv.org/abs/2304.03442), 110 chunks
- AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation (2023), [arXiv:2308.08155](https://arxiv.org/abs/2308.08155), 44 chunks
- CAMEL: Communicative Agents for "Mind" Exploration of Large Language Model Society (2023), [arXiv:2303.17760](https://arxiv.org/abs/2303.17760), 138 chunks
- MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework (2023), [arXiv:2308.00352](https://arxiv.org/abs/2308.00352), 35 chunks
- Voyager: An Open-Ended Embodied Agent with Large Language Models (2023), [arXiv:2305.16291](https://arxiv.org/abs/2305.16291), 42 chunks
- HuggingGPT: Solving AI Tasks with ChatGPT and its Friends in Hugging Face (2023), [arXiv:2303.17580](https://arxiv.org/abs/2303.17580), 47 chunks
- Gorilla: Large Language Model Connected with Massive APIs (2023), [arXiv:2305.15334](https://arxiv.org/abs/2305.15334), 43 chunks
- The Rise and Potential of Large Language Model Based Agents: A Survey (2023), [arXiv:2309.07864](https://arxiv.org/abs/2309.07864), 181 chunks

### Scientific Document Understanding (11)

- A Discourse-Aware Attention Model for Abstractive Summarization of Long Documents (2018), [arXiv:1804.05685](https://arxiv.org/abs/1804.05685), 22 chunks
- SciBERT: A Pretrained Language Model for Scientific Text (2019), [arXiv:1903.10676](https://arxiv.org/abs/1903.10676), 22 chunks
- S2ORC: The Semantic Scholar Open Research Corpus (2019), [arXiv:1911.02782](https://arxiv.org/abs/1911.02782), 40 chunks
- PEGASUS: Pre-training with Extracted Gap-sentences for Abstractive Summarization (2019), [arXiv:1912.08777](https://arxiv.org/abs/1912.08777), 42 chunks
- SPECTER: Document-level Representation Learning using Citation-informed Transformers (2020), [arXiv:2004.07180](https://arxiv.org/abs/2004.07180), 45 chunks
- TLDR: Extreme Summarization of Scientific Documents (2020), [arXiv:2004.15011](https://arxiv.org/abs/2004.15011), 34 chunks
- Fact or Fiction: Verifying Scientific Claims (2020), [arXiv:2004.14974](https://arxiv.org/abs/2004.14974), 37 chunks
- A Dataset of Information-Seeking Questions and Answers Anchored in Research Papers (2021), [arXiv:2105.03011](https://arxiv.org/abs/2105.03011), 44 chunks
- Galactica: A Large Language Model for Science (2022), [arXiv:2211.09085](https://arxiv.org/abs/2211.09085), 98 chunks
- PaperQA: Retrieval-Augmented Generative Agent for Scientific Research (2023), [arXiv:2312.07559](https://arxiv.org/abs/2312.07559), 43 chunks
- Nougat: Neural Optical Understanding for Academic Documents (2023), [arXiv:2308.13418](https://arxiv.org/abs/2308.13418), 42 chunks

### Parameter-Efficient Fine-Tuning (10)

- Parameter-Efficient Transfer Learning for NLP (2019), [arXiv:1902.00751](https://arxiv.org/abs/1902.00751), 44 chunks
- LoRA: Low-Rank Adaptation of Large Language Models (2021), [arXiv:2106.09685](https://arxiv.org/abs/2106.09685), 54 chunks
- Prefix-Tuning: Optimizing Continuous Prompts for Generation (2021), [arXiv:2101.00190](https://arxiv.org/abs/2101.00190), 46 chunks
- The Power of Scale for Parameter-Efficient Prompt Tuning (2021), [arXiv:2104.08691](https://arxiv.org/abs/2104.08691), 50 chunks
- P-Tuning v2: Prompt Tuning Can Be Comparable to Fine-tuning Universally Across Scales and Tasks (2021), [arXiv:2110.07602](https://arxiv.org/abs/2110.07602), 25 chunks
- BitFit: Simple Parameter-efficient Fine-tuning for Transformer-based Masked Language-models (2021), [arXiv:2106.10199](https://arxiv.org/abs/2106.10199), 25 chunks
- Few-Shot Parameter-Efficient Fine-Tuning is Better and Cheaper than In-Context Learning (2022), [arXiv:2205.05638](https://arxiv.org/abs/2205.05638), 48 chunks
- QLoRA: Efficient Finetuning of Quantized LLMs (2023), [arXiv:2305.14314](https://arxiv.org/abs/2305.14314), 76 chunks
- AdaLoRA: Adaptive Budget Allocation for Parameter-Efficient Fine-Tuning (2023), [arXiv:2303.10512](https://arxiv.org/abs/2303.10512), 47 chunks
- DoRA: Weight-Decomposed Low-Rank Adaptation (2024), [arXiv:2402.09353](https://arxiv.org/abs/2402.09353), 56 chunks

### Alignment & Instruction Tuning (9)

- Deep reinforcement learning from human preferences (2017), [arXiv:1706.03741](https://arxiv.org/abs/1706.03741), 41 chunks
- Learning to summarize from human feedback (2020), [arXiv:2009.01325](https://arxiv.org/abs/2009.01325), 47 chunks
- Finetuned Language Models Are Zero-Shot Learners (2021), [arXiv:2109.01652](https://arxiv.org/abs/2109.01652), 46 chunks
- Training language models to follow instructions with human feedback (2022), [arXiv:2203.02155](https://arxiv.org/abs/2203.02155), 95 chunks
- Constitutional AI: Harmlessness from AI Feedback (2022), [arXiv:2212.08073](https://arxiv.org/abs/2212.08073), 70 chunks
- Scaling Instruction-Finetuned Language Models (2022), [arXiv:2210.11416](https://arxiv.org/abs/2210.11416), 58 chunks
- Self-Instruct: Aligning Language Models with Self-Generated Instructions (2022), [arXiv:2212.10560](https://arxiv.org/abs/2212.10560), 49 chunks
- Direct Preference Optimization: Your Language Model is Secretly a Reward Model (2023), [arXiv:2305.18290](https://arxiv.org/abs/2305.18290), 49 chunks
- Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena (2023), [arXiv:2306.05685](https://arxiv.org/abs/2306.05685), 44 chunks

### Efficiency & Systems (9)

- Distilling the Knowledge in a Neural Network (2015), [arXiv:1503.02531](https://arxiv.org/abs/1503.02531), 44 chunks
- DistilBERT, a distilled version of BERT: smaller, faster, cheaper and lighter (2019), [arXiv:1910.01108](https://arxiv.org/abs/1910.01108), 17 chunks
- ZeRO: Memory Optimizations Toward Training Trillion Parameter Models (2019), [arXiv:1910.02054](https://arxiv.org/abs/1910.02054), 70 chunks
- Megatron-LM: Training Multi-Billion Parameter Language Models Using Model Parallelism (2019), [arXiv:1909.08053](https://arxiv.org/abs/1909.08053), 45 chunks
- FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness (2022), [arXiv:2205.14135](https://arxiv.org/abs/2205.14135), 46 chunks
- GPTQ: Accurate Post-Training Quantization for Generative Pre-trained Transformers (2022), [arXiv:2210.17323](https://arxiv.org/abs/2210.17323), 47 chunks
- LLM.int8(): 8-bit Matrix Multiplication for Transformers at Scale (2022), [arXiv:2208.07339](https://arxiv.org/abs/2208.07339), 46 chunks
- Fast Inference from Transformers via Speculative Decoding (2022), [arXiv:2211.17192](https://arxiv.org/abs/2211.17192), 41 chunks
- Efficient Memory Management for Large Language Model Serving with PagedAttention (2023), [arXiv:2309.06180](https://arxiv.org/abs/2309.06180), 82 chunks

### Hallucination & Evaluation (6)

- Measuring Massive Multitask Language Understanding (2020), [arXiv:2009.03300](https://arxiv.org/abs/2009.03300), 39 chunks
- TruthfulQA: Measuring How Models Mimic Human Falsehoods (2021), [arXiv:2109.07958](https://arxiv.org/abs/2109.07958), 40 chunks
- Survey of Hallucination in Natural Language Generation (2022), [arXiv:2202.03629](https://arxiv.org/abs/2202.03629), 143 chunks
- Holistic Evaluation of Language Models (2022), [arXiv:2211.09110](https://arxiv.org/abs/2211.09110), 192 chunks
- FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation (2023), [arXiv:2305.14251](https://arxiv.org/abs/2305.14251), 53 chunks
- SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection for Generative Large Language Models (2023), [arXiv:2303.08896](https://arxiv.org/abs/2303.08896), 41 chunks

## Licence and intended use

Papers are distributed by arXiv under their authors' chosen licences. We store extracted text only for
non-commercial academic research and education (this course project), always with attribution and a link
to the original paper; the raw PDFs are not redistributed.

## Known limitations

- PDF extraction loses tables, figures and most mathematical notation; equations appear as flattened text.
- Heading detection is heuristic, so some chunks are labelled *Body* instead of a specific section.
- Pages beyond 40 per paper (mostly appendices) are not included.
- The corpus is deliberately focused on one field (AI/NLP), so questions from other fields will (correctly)
  return 'Not found in the library'.
