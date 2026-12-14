# Public End-to-End Evaluation

Generated `2026-12-14T06:12:43+00:00` on commit `19341af` with model `deepseek-v4-flash`.

Each question goes through the production `ask()`: Chinese questions are rewritten to English by the LLM (not the hand-written rewrite used in the retrieval run), then retrieval, then a grounded answer.

**Scoring.** Answerable: passes if the answer contains every expected keyword (a keyword may list alternatives with `|`). No-answer: passes if the answer is a refusal, detected by the refusal phrases of `eval_acceptance.py` plus `EXTRA_REFUSAL_MARKERS` (added after the first run; see the script). Keyword checks are a proxy and can miss correct answers phrased differently, so every failure is listed below for manual review.

## Results

| Group | Passed |
|---|---:|
| answerable | 41/46 |
| no answer (correct refusal) | 9/9 |
| all | 50/55 |
| category: direct | 14/14 |
| category: paraphrase | 11/11 |
| category: cross_doc | 5/9 |
| category: numeric | 11/12 |
| category: no_answer | 9/9 |
| language: en | 31/36 |
| language: zh | 13/13 |
| language: mixed | 6/6 |

- Answerable questions where the model said all or part of the answer was missing: 4
- No-answer questions where the model gave an answer instead of refusing: 0
- Answerable questions whose returned sources included an expected file: 46/46
- Errors: 0
- End-to-end latency per question: P50 1780.2 ms, P95 3487.7 ms (n=55)

## Failures

### cd-num-en-08 (numeric, en)

- Question: How many corporate members does ODVA have?
- Keyword hits: {'300': False}; refused: True; error: None
- Returned sources: Distributed_control_system.md, EtherNet_IP.md, Optical_character_recognition.md
- Answer:

> The provided documents do not contain information on how many corporate members ODVA has.

### cd-cross-en-01 (cross_doc, en)

- Question: Which barcode made barcodes commercially successful in supermarkets, and whose proposal was chosen for its design?
- Keyword hits: {'Universal Product Code|UPC': True, 'Laurer': False}; refused: True; error: None
- Returned sources: Barcode.md
- Answer:

> The barcode that made barcodes commercially successful in supermarkets was the Universal Product Code barcode, adopted to automate supermarket checkout systems [Barcode.md p.1]. The provided documents do not contain information about whose proposal was chosen for its design.

### cd-cross-en-04 (cross_doc, en)

- Question: Which protocol is often used between a SCADA supervisory computer and remote terminal units, and which PLC maker created it?
- Keyword hits: {'Modbus': True, 'Modicon': False}; refused: False; error: None
- Returned sources: Modbus.md, Programmable_logic_controller.md, SCADA.md
- Answer:

> The protocol often used to connect a supervisory computer with a remote terminal unit (RTU) in SCADA systems is **Modbus** [Modbus.md p.1].
> 
> However, the provided documents do not state which PLC manufacturer created Modbus — that information cannot be found in the provided context.

### cd-cross-en-06 (cross_doc, en)

- Question: At which level of a SCADA system do PLCs sit, and what kind of real-time system is a PLC?
- Keyword hits: {'Level 1|level 1': False, 'hard real-time': False}; refused: False; error: None
- Returned sources: Programmable_logic_controller.md, SCADA.md
- Answer:

> PLCs sit at the subordinate control level rather than the high-level supervision level: SCADA is described as a control-system architecture for “high-level supervision,” while “real-time control logic or controller calculations” are performed by networked modules connected to field sensors and actuators [SCADA.md p.1]. PLCs are also described as operating autonomously for near-real-time control of the process using the last command from the supervisory system [SCADA.md p.1].
> 
> As for the kind of real-time system: modern PLCs generally contain a real-time operating system, such as OS-9 or VxWorks [Programmable_logic_controller.md p.1].

### cd-cross-en-08 (cross_doc, en)

- Question: Which code was invented for labelling automobile parts, and what product carried the first UPC ever scanned at a checkout?
- Keyword hits: {'QR': False, 'Juicy Fruit': False}; refused: True; error: None
- Returned sources: Barcode.md, Universal_Product_Code.md
- Answer:

> The answer cannot be found in the provided documents. The context mentions a Computer Identics scanning system installed at a General Motors (Buick) factory to identify transmissions [Barcode.md p.1], but it does not identify any code invented specifically for labelling automobile parts. It also contains no information about which product carried the first UPC ever scanned at a checkout.

## No-answer questions: what the model said

- ex-noanswer-en-01 (refused): The answer cannot be found in the provided documents.
- cd-none-en-01 (refused): The context does not contain information about what a Modicon 084 cost when it was first sold.
- cd-none-zh-02 (refused): 提供的文档中没有关于三菱 FX5U PLC 的信息，因此无法找到该型号最多支持多少个 I/O 点这一问题的答案。
- cd-none-en-03 (refused): The answer cannot be found in the provided documents. The context describes OPC UA as transport-agnostic and mentions that it can use TCP, UDP, or Ethernet directly [OPC_Unified_Architecture.md p.1], 
- cd-none-en-04 (refused): The provided documents do not contain a figure for how many QR codes are scanned worldwide every day, so the answer cannot be found in the provided documents.
- cd-none-zh-05 (refused): 提供的文档中没有关于 SICK 公司或其读码器型号的信息，无法从所给内容中找到该问题的答案。
- cd-none-en-06 (refused): The answer cannot be found in the provided documents. The context mentions that in 2004 the rights were transferred to the Modbus Organization, described as a trade association of users and suppliers 
- cd-none-en-07 (refused): The answer cannot be found in the provided documents.
- cd-none-mixed-08 (refused): 提供的文档中没有包含 Code 128 扫描器典型读取距离的具体数值，因此无法找到该问题的答案。文档仅提到条码越长，激光扫描器与条码图像之间所需的距离就越大，超过一定长度/距离后会造成读取困难或无法读取 [Code_128.md p.1]，但未给出典型的读取距离数值。
