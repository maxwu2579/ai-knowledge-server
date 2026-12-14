# Public Retrieval Evaluation

Generated `2026-12-14T05:57:40+00:00` on commit `7ec61cc`.

Retrieval only: no LLM is called, so this measures whether the right evidence reaches the model, not answer quality. Chinese and mixed questions use their hand-written `rewritten_en` query.

## Setup

- Corpus: 15 English Wikipedia articles → 900 chunks (see `ATTRIBUTION.md`)
- Questions: 6 total, 5 answerable, 1 with no answer in the corpus; authors: example 6
- Embedding `all-MiniLM-L6-v2`, cosine distance threshold 0.85, top 10 candidates; reranker `cross-encoder/ms-marco-MiniLM-L-6-v2` (loaded: True)
- Machine: Windows 11 / Intel64 Family 6 Model 140 Stepping 1, GenuineIntel, Python 3.12.10

**Metrics** (denominator = answerable questions in the group): Hit@k = at least one evidence quote is in a returned chunk ranked ≤ k; Evidence Recall@5 = share of a question's evidence quotes found in the top 5 (differs from Hit@5 only for cross-document questions); MRR@10 = mean of 1 / rank of the first evidence chunk.
Both configs rank the same ≤ 10 candidates, so they share the same Hit@10.

## Results

| Group | n | Config | Hit@1 | Hit@3 | Hit@5 | Evidence Recall@5 | MRR@10 |
|---|---:|---|---:|---:|---:|---:|---:|
| all | 5 | vector | 0.0% | 80.0% | 80.0% | 70.0% | 0.325 |
| all | 5 | rerank | 100.0% | 100.0% | 100.0% | 90.0% | 1.000 |
| category: direct | 2 | vector | 0.0% | 100.0% | 100.0% | 100.0% | 0.417 |
| category: direct | 2 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| category: paraphrase | 1 | vector | 0.0% | 0.0% | 0.0% | 0.0% | 0.125 |
| category: paraphrase | 1 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| category: cross_doc | 1 | vector | 0.0% | 100.0% | 100.0% | 50.0% | 0.333 |
| category: cross_doc | 1 | rerank | 100.0% | 100.0% | 100.0% | 50.0% | 1.000 |
| category: numeric | 1 | vector | 0.0% | 100.0% | 100.0% | 100.0% | 0.333 |
| category: numeric | 1 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| language: en | 3 | vector | 0.0% | 66.7% | 66.7% | 50.0% | 0.264 |
| language: en | 3 | rerank | 100.0% | 100.0% | 100.0% | 83.3% | 1.000 |
| language: zh | 1 | vector | 0.0% | 100.0% | 100.0% | 100.0% | 0.333 |
| language: zh | 1 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| language: mixed | 1 | vector | 0.0% | 100.0% | 100.0% | 100.0% | 0.500 |
| language: mixed | 1 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |

## Questions with no answer in the corpus

Refusal is decided by the LLM, so it is measured in the end-to-end run. Here we only report whether the distance threshold already filtered everything out.

- Retrieval returned nothing for 0/1; the rest passed candidates to the model (best distances: 0.5686).

## Latency (this machine, warm, per question)

| Stage | P50 ms | P95 ms | n |
|---|---:|---:|---:|
| vector search | 35.08 | 40.92 | 6 |
| rerank | 288.55 | 375.37 | 6 |

Cold start before the first question: vector 54.3 ms, reranker 17451.8 ms. Percentiles use the nearest-rank method; small samples are not stable estimates.

## Misses (rerank, evidence not in top 5)

None.

## Rerank vs vector order

- Rerank moved the first evidence up for 5 question(s): ex-direct-en-01, ex-numeric-zh-01, ex-paraphrase-en-01, ex-mixed-01, ex-crossdoc-en-01
- Rerank moved it down for 0 question(s): -
