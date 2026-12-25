# Public Retrieval Evaluation

Generated `2026-12-14T07:08:43+00:00` on commit `2a37093`.

Retrieval only: no LLM is called, so this measures whether the right evidence reaches the model, not answer quality. Chinese and mixed questions use their hand-written `rewritten_en` query.

## Setup

- Corpus: 15 English Wikipedia articles → 900 chunks (see `ATTRIBUTION.md`)
- Questions: 73 total, 60 answerable, 13 with no answer in the corpus; authors: claude-draft 49, example 6, wu 18
- Embedding `all-MiniLM-L6-v2`, cosine distance threshold 0.85, top 10 candidates; reranker `cross-encoder/ms-marco-MiniLM-L-6-v2` (loaded: True)
- Machine: Windows 11 / Intel64 Family 6 Model 140 Stepping 1, GenuineIntel, Python 3.12.10

**Metrics** (denominator = answerable questions in the group): Hit@k = at least one evidence quote is in a returned chunk ranked ≤ k; Evidence Recall@5 = share of a question's evidence quotes found in the top 5 (differs from Hit@5 only for cross-document questions); MRR@10 = mean of 1 / rank of the first evidence chunk.
Both configs rank the same ≤ 10 candidates, so they share the same Hit@10.

## Results

| Group | n | Config | Hit@1 | Hit@3 | Hit@5 | Evidence Recall@5 | MRR@10 |
|---|---:|---|---:|---:|---:|---:|---:|
| all | 60 | vector | 58.3% | 78.3% | 81.7% | 78.3% | 0.693 |
| all | 60 | rerank | 88.3% | 90.0% | 91.7% | 85.8% | 0.896 |
| category: direct | 16 | vector | 50.0% | 75.0% | 81.2% | 81.2% | 0.648 |
| category: direct | 16 | rerank | 87.5% | 93.8% | 93.8% | 93.8% | 0.906 |
| category: paraphrase | 16 | vector | 62.5% | 81.2% | 87.5% | 87.5% | 0.742 |
| category: paraphrase | 16 | rerank | 93.8% | 93.8% | 93.8% | 93.8% | 0.938 |
| category: cross_doc | 13 | vector | 53.8% | 61.5% | 61.5% | 46.2% | 0.592 |
| category: cross_doc | 13 | rerank | 76.9% | 76.9% | 84.6% | 57.7% | 0.788 |
| category: numeric | 15 | vector | 66.7% | 93.3% | 93.3% | 93.3% | 0.778 |
| category: numeric | 15 | rerank | 93.3% | 93.3% | 93.3% | 93.3% | 0.933 |
| language: en | 35 | vector | 51.4% | 71.4% | 77.1% | 72.9% | 0.630 |
| language: en | 35 | rerank | 82.9% | 85.7% | 88.6% | 81.4% | 0.850 |
| language: zh | 17 | vector | 82.4% | 94.1% | 94.1% | 91.2% | 0.873 |
| language: zh | 17 | rerank | 94.1% | 94.1% | 94.1% | 91.2% | 0.941 |
| language: mixed | 8 | vector | 37.5% | 75.0% | 75.0% | 75.0% | 0.590 |
| language: mixed | 8 | rerank | 100.0% | 100.0% | 100.0% | 93.8% | 1.000 |
| author: claude-draft | 41 | vector | 58.5% | 75.6% | 80.5% | 78.0% | 0.692 |
| author: claude-draft | 41 | rerank | 85.4% | 87.8% | 90.2% | 85.4% | 0.872 |
| author: example | 5 | vector | 0.0% | 80.0% | 80.0% | 70.0% | 0.325 |
| author: example | 5 | rerank | 100.0% | 100.0% | 100.0% | 90.0% | 1.000 |
| author: wu | 14 | vector | 78.6% | 85.7% | 85.7% | 82.1% | 0.829 |
| author: wu | 14 | rerank | 92.9% | 92.9% | 92.9% | 85.7% | 0.929 |

### Blind set (author `wu`)

Written without querying the system and committed (2a37093) before its first run. The other questions were drafted while the evaluation was being built.

| Group | n | Config | Hit@1 | Hit@3 | Hit@5 | Evidence Recall@5 | MRR@10 |
|---|---:|---|---:|---:|---:|---:|---:|
| all | 14 | vector | 78.6% | 85.7% | 85.7% | 82.1% | 0.829 |
| all | 14 | rerank | 92.9% | 92.9% | 92.9% | 85.7% | 0.929 |
| category: direct | 2 | vector | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| category: direct | 2 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| category: paraphrase | 5 | vector | 60.0% | 80.0% | 80.0% | 80.0% | 0.700 |
| category: paraphrase | 5 | rerank | 80.0% | 80.0% | 80.0% | 80.0% | 0.800 |
| category: cross_doc | 4 | vector | 75.0% | 75.0% | 75.0% | 62.5% | 0.778 |
| category: cross_doc | 4 | rerank | 100.0% | 100.0% | 100.0% | 75.0% | 1.000 |
| category: numeric | 3 | vector | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |
| category: numeric | 3 | rerank | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 |

## Questions with no answer in the corpus

Refusal is decided by the LLM, so it is measured in the end-to-end run. Here we only report whether the distance threshold already filtered everything out.

- Retrieval returned nothing for 0/13; the rest passed candidates to the model (best distances: 0.5686, 0.3443, 0.5367, 0.3556, 0.2934, 0.3842, 0.4113, 0.5887, 0.4272, 0.4335, 0.4583, 0.5264, 0.6107).

## Latency (this machine, warm, per question)

| Stage | P50 ms | P95 ms | n |
|---|---:|---:|---:|
| vector search | 31.87 | 37.33 | 73 |
| rerank | 271.19 | 356.13 | 73 |

Cold start before the first question: vector 9020.7 ms, reranker 2273.2 ms. Percentiles use the nearest-rank method; small samples are not stable estimates.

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

### wu-para-en-02 (paraphrase, en)

- Question: When a Modbus slave receives a corrupted message that fails its CRC or parity check, what does it send back to the master?
- Query: When a Modbus slave receives a corrupted message that fails its CRC or parity check, what does it send back to the master?
- Evidence ranks: vector [None], rerank [None] (None = not in top 10)
- Top results after rerank:
  1. `Modbus.md` (distance 0.4416): In unicast mode, the master will initiate a request to a single slave with a specific address. Upon receiving and finishing the request, the slave will respond …
  2. `Modbus.md` (distance 0.4585): The (Modbus Organization) is using "client-server" to describe Modbus communications, characterized by communication between [client device (s), which initiates…
  3. `Modbus.md` (distance 0.4547): Address is slave address PDU is defined identically to the PDU of Modbus Application protocol The Error check field with CRC/LRC: The error check methods depend…

## Label changes after the first run

- ex-mixed-01: Keyword widened from "four" to "four|4" after the blind-set run, where the Chinese answer said "4 个"; the answer was correct.
- cd-num-zh-01: Added alt quote: the 12-digit fact is also stated in the Encoding section, which retrieval returned first.


## Rerank vs vector order

- Rerank moved the first evidence up for 19 question(s): ex-direct-en-01, ex-numeric-zh-01, ex-paraphrase-en-01, ex-mixed-01, ex-crossdoc-en-01, cd-direct-en-01, cd-direct-en-05, cd-direct-en-06, cd-direct-mixed-10, cd-para-en-01, cd-para-en-04, cd-para-mixed-08, cd-num-zh-01, cd-num-en-03, cd-num-en-05, cd-cross-en-02, cd-cross-en-04, wu-para-mixed-04, wu-cross-mixed-03
- Rerank moved it down for 0 question(s): -
