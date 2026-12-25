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
- `claude-draft` (49): drafted with an AI assistant (Claude) from the corpus while the evaluation was
  being built. Every evidence quote is checked against the corpus by `--check`.
- `wu` (18): the blind set. Written without querying the system, mostly from the middle and later
  sections of the articles, and committed in `2a37093` before its first run. Before that commit,
  five keyword lists were corrected (a bare `IL` or `3` matched almost any answer) and one English
  rewrite that hinted at the answer was reworded.

Changes made after seeing results are recorded, not hidden: `label_note` on a question, and
`EXTRA_REFUSAL_MARKERS` in the script. Both reports list them.

## Latest results (73 questions: 60 answerable, 13 without an answer)

| Run | All questions | Blind set (`wu`) |
|---|---|---|
| Retrieval, vector order only: Hit@1 / Hit@5 | 58.3% / 81.7% | 78.6% / 85.7% |
| Retrieval, with Cross-Encoder rerank (production): Hit@1 / Hit@5 | 88.3% / 91.7% | 92.9% / 92.9% |
| End-to-end, answerable (`deepseek-v4-flash`) | 53/60 | 13/14 |
| End-to-end, no answer in the corpus | 13/13 refused | 4/4 refused |
| End-to-end latency, P50 / P95 | 3.3 s / 8.9 s | |

Latency depends mostly on the LLM API at the time of the run: the same pipeline measured
P50 1.8 s / P95 3.5 s on an earlier run.

All seven end-to-end failures trace back to retrieval: the evidence for all or part of the answer
was not in the top five passages (four of them are cross-document questions). No question without
an answer in the corpus got a made-up answer. Full details are in `results/`.
