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

Questions marked `"author": "example"` were written to test the pipeline. The rest were written and
labelled by the project author.
