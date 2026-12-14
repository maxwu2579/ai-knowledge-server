# Public retrieval evaluation

The original acceptance set for this project used a private corpus, so its results could not be
published. This folder holds an evaluation anyone can rerun: a public corpus, a labelled question
set and a script that scores the production retrieval path against it.

| Path | What it is |
|---|---|
| `corpus/` | 15 English Wikipedia articles on industrial automation and automatic identification (PLCs, SCADA, barcodes, QR codes, OCR, machine vision, Modbus, PROFINET…), as plain-text Markdown |
| `ATTRIBUTION.md` | Article titles, revision IDs and licence (CC BY-SA 4.0) |
| `questions.json` | The question set: each answerable question cites exact evidence quotes from the corpus |
| `QUESTION_GUIDE_zh.md` | How the questions are written and labelled (Chinese) |
| `results/` | The latest report and per-question results |
| `../scripts/eval_public.py` | The evaluation script |

## Run it

```powershell
py -m evaluation.scripts.eval_public --check     # validate the question set, no models needed
py -m evaluation.scripts.eval_public --rebuild   # build the public Chroma store and evaluate
```

The public store is written to `data/chroma_data_public/` and never touches the main store.

## What is measured

Retrieval only, with no LLM call: for every question, does a chunk that contains the labelled
evidence quote come back, and at what rank? Two orders are compared on the same candidates: vector
distance only, and the production Cross-Encoder rerank. The report gives Hit@1/3/5, Evidence
Recall@5, MRR@10 by category and language, the no-answer questions, warm and cold latency, every
miss with its top results, and which questions rerank helped or hurt.

Answer quality and refusals depend on the LLM, so they are a separate end-to-end run.

## Question categories

| Category | Meaning |
|---|---|
| `direct` | Wording close to the source sentence |
| `paraphrase` | Same fact, different wording |
| `cross_doc` | Needs evidence from two or more articles |
| `numeric` | The answer is a number, year or quantity |
| `no_answer` | The corpus does not contain the answer; the system should refuse |

## Who wrote the questions

- `example` (6): written to test the pipeline.
- `claude-draft` (49): drafted with an AI assistant (Claude) from the corpus. Every evidence quote is
  checked against the corpus by `--check`, but the set has not yet been reviewed question by question.
- Questions written independently by the project author will be tagged `wu` and reported separately,
  as a blind set that was not used while building or tuning anything.

Changes made after seeing results are recorded, not hidden: `label_note` on a question (one alternative
quote added), and `EXTRA_REFUSAL_MARKERS` in the script (refusal detection extended).

## Latest results (55 questions: 46 answerable, 9 without an answer)

| Run | Result |
|---|---|
| Retrieval, vector order only | Hit@1 52.2%, Hit@5 80.4%, MRR@10 0.652 |
| Retrieval, with Cross-Encoder rerank (production) | Hit@1 87.0%, Hit@5 91.3%, MRR@10 0.886 |
| End-to-end, answerable (`deepseek-v4-flash`) | 41/46 contain all expected keywords |
| End-to-end, no answer in the corpus | 9/9 refused, 0 made-up answers |
| End-to-end latency on a laptop CPU | P50 1.8 s, P95 3.5 s |

Every single-fact question passed end to end. All five failures are retrieval misses: four
cross-document questions and one numeric question. In each of them the model said what it could
not find rather than guessing. Full details are in `results/`.
