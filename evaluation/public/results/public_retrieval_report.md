# Public Retrieval Evaluation

Generated `2026-12-14T06:10:48+00:00` on commit `19341af`.

Retrieval only: no LLM is called, so this measures whether the right evidence reaches the model, not answer quality. Chinese and mixed questions use their hand-written `rewritten_en` query.

## Setup

- Corpus: 15 English Wikipedia articles → 900 chunks (see `ATTRIBUTION.md`)
- Questions: 55 total, 46 answerable, 9 with no answer in the corpus; authors: claude-draft 49, example 6
- Embedding `all-MiniLM-L6-v2`, cosine distance threshold 0.85, top 10 candidates; reranker `cross-encoder/ms-marco-MiniLM-L-6-v2` (loaded: True)
- Machine: Windows 11 / Intel64 Family 6 Model 140 Stepping 1, GenuineIntel, Python 3.12.10

**Metrics** (denominator = answerable questions in the group): Hit@k = at least one evidence quote is in a returned chunk ranked ≤ k; Evidence Recall@5 = share of a question's evidence quotes found in the top 5 (differs from Hit@5 only for cross-document questions); MRR@10 = mean of 1 / rank of the first evidence chunk.
Both configs rank the same ≤ 10 candidates, so they share the same Hit@10.

## Results

| Group | n | Config | Hit@1 | Hit@3 | Hit@5 | Evidence Recall@5 | MRR@10 |
|---|---:|---|---:|---:|---:|---:|---:|
| all | 46 | vector | 52.2% | 76.1% | 80.4% | 77.2% | 0.652 |
| all | 46 | rerank | 87.0% | 89.1% | 91.3% | 85.9% | 0.886 |
| category: direct | 14 | vector | 42.9% | 71.4% | 78.6% | 78.6% | 0.597 |
| category: direct | 14 | rerank | 85.7% | 92.9% | 92.9% | 92.9% | 0.893 |
| category: paraphrase | 11 | vector | 63.6% | 81.8% | 90.9% | 90.9% | 0.761 |
| category: paraphrase | 11 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| category: cross_doc | 9 | vector | 44.4% | 55.6% | 55.6% | 38.9% | 0.509 |
| category: cross_doc | 9 | rerank | 66.7% | 66.7% | 77.8% | 50.0% | 0.694 |
| category: numeric | 12 | vector | 58.3% | 91.7% | 91.7% | 91.7% | 0.722 |
| category: numeric | 12 | rerank | 91.7% | 91.7% | 91.7% | 91.7% | 0.917 |
| language: en | 30 | vector | 46.7% | 70.0% | 76.7% | 73.3% | 0.601 |
| language: en | 30 | rerank | 83.3% | 86.7% | 90.0% | 83.3% | 0.858 |
| language: zh | 11 | vector | 72.7% | 90.9% | 90.9% | 86.4% | 0.803 |
| language: zh | 11 | rerank | 90.9% | 90.9% | 90.9% | 86.4% | 0.909 |
| language: mixed | 5 | vector | 40.0% | 80.0% | 80.0% | 80.0% | 0.622 |
| language: mixed | 5 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |

## Questions with no answer in the corpus

Refusal is decided by the LLM, so it is measured in the end-to-end run. Here we only report whether the distance threshold already filtered everything out.

- Retrieval returned nothing for 0/9; the rest passed candidates to the model (best distances: 0.5686, 0.3443, 0.5367, 0.3556, 0.2934, 0.3842, 0.4113, 0.5887, 0.4272).

## Latency (this machine, warm, per question)

| Stage | P50 ms | P95 ms | n |
|---|---:|---:|---:|
| vector search | 38.36 | 55.92 | 55 |
| rerank | 311.64 | 440.67 | 55 |

Cold start before the first question: vector 11122.3 ms, reranker 2165.3 ms. Percentiles use the nearest-rank method; small samples are not stable estimates.

## Misses (rerank, evidence not in top 5)

### cd-direct-zh-02 (direct, zh)

- Question: 梯形图（ladder logic）这个名字是怎么来的？
- Query: Why is ladder logic called ladder logic?
- Evidence ranks: vector [None], rerank [None] (None = not in top 10)
- Top results after rerank:
  1. `Ladder_logic.md` (distance 0.323): Ladder logic was originally a written method to document the design and construction of relay racks as used in manufacturing and process control. Each device in…
  2. `Ladder_logic.md` (distance 0.3364): Ladder logic is widely used to program PLCs, where sequential control of a process or manufacturing operation is required. Ladder logic is useful for simple but…
  3. `Ladder_logic.md` (distance 0.3332): # Ladder logic Ladder logic was originally a written method to document the design and construction of relay racks as used in manufacturing and process control.…

### cd-num-en-08 (numeric, en)

- Question: How many corporate members does ODVA have?
- Query: How many corporate members does ODVA have?
- Evidence ranks: vector [None], rerank [None] (None = not in top 10)
- Top results after rerank:
  1. `EtherNet_IP.md` (distance 0.5965): ## History Development of EtherNet/IP began in the 1990s within a technical working group of ControlNet International, Ltd.(CI), another trade and standards dev…
  2. `EtherNet_IP.md` (distance 0.6173): In addition, EtherNet/IP adapts key elements of the Internet Protocol suite to the CIP object model framework; for example, it uses UDP to transport I/O message…
  3. `EtherNet_IP.md` (distance 0.7597): Today, EtherNet/IP is one of four networks that adapt CIP to an industrial network along with DeviceNet, ControlNet and CompoNet. All of these networks are mana…

### cd-cross-en-06 (cross_doc, en)

- Question: At which level of a SCADA system do PLCs sit, and what kind of real-time system is a PLC?
- Query: At which level of a SCADA system do PLCs sit, and what kind of real-time system is a PLC?
- Evidence ranks: vector [None, None], rerank [None, None] (None = not in top 10)
- Top results after rerank:
  1. `SCADA.md` (distance 0.2777): In factory automation, PLCs typically have a high speed connection to the SCADA system. In remote applications, such as a large water treatment plant, PLCs may …
  2. `Programmable_logic_controller.md` (distance 0.3295): PLCs can range from small modular devices with tens of inputs and outputs (I/O), in a housing integral with the processor, to large rack-mounted modular devices…
  3. `Programmable_logic_controller.md` (distance 0.321): PLCs require a programming device that is used to develop and later download the created program into the memory of the controller. Modern PLCs generally contai…

### cd-cross-en-08 (cross_doc, en)

- Question: Which code was invented for labelling automobile parts, and what product carried the first UPC ever scanned at a checkout?
- Query: Which code was invented for labelling automobile parts, and what product carried the first UPC ever scanned at a checkout?
- Evidence ranks: vector [None, None], rerank [None, None] (None = not in top 10)
- Top results after rerank:
  1. `Universal_Product_Code.md` (distance 0.4147): # Universal Product Code The Universal Product Code (UPC or UPC code) is a barcode symbology that is used worldwide for tracking trade items in stores. The chos…
  2. `Universal_Product_Code.md` (distance 0.4165): The Universal Product Code (UPC or UPC code) is a barcode symbology that is used worldwide for tracking trade items in stores. The chosen symbology has bars (or…
  3. `Barcode.md` (distance 0.4392): Computer Identics Corporation installed one of its first two scanning systems in the spring of 1969 at a General Motors (Buick) factory in Flint, Michigan. The …

## Label changes after the first run

- cd-num-zh-01: Added alt quote: the 12-digit fact is also stated in the Encoding section, which retrieval returned first.


## Rerank vs vector order

- Rerank moved the first evidence up for 17 question(s): ex-direct-en-01, ex-numeric-zh-01, ex-paraphrase-en-01, ex-mixed-01, ex-crossdoc-en-01, cd-direct-en-01, cd-direct-en-05, cd-direct-en-06, cd-direct-mixed-10, cd-para-en-01, cd-para-en-04, cd-para-mixed-08, cd-num-zh-01, cd-num-en-03, cd-num-en-05, cd-cross-en-02, cd-cross-en-04
- Rerank moved it down for 0 question(s): -
