# Public End-to-End Evaluation

Generated `2026-12-14T07:06:34+00:00` on commit `7c1babb` with model `deepseek-v4-flash`.

Each question goes through the production `ask()`: Chinese questions are rewritten to English by the LLM (not the hand-written rewrite used in the retrieval run), then retrieval, then a grounded answer.

**Scoring.** Answerable: passes if the answer contains every expected keyword (a keyword may list alternatives with `|`). No-answer: passes if the answer is a refusal, detected by the refusal phrases of `eval_acceptance.py` plus `EXTRA_REFUSAL_MARKERS` (added after the first run; see the script). Keyword checks are a proxy and can miss correct answers phrased differently, so every failure is listed below for manual review.

## Results

| Group | Passed |
|---|---:|
| answerable | 53/60 |
| no answer (correct refusal) | 13/13 |
| all | 66/73 |
| category: direct | 15/16 |
| category: paraphrase | 15/16 |
| category: cross_doc | 9/13 |
| category: numeric | 14/15 |
| category: no_answer | 13/13 |
| language: en | 36/42 |
| language: zh | 20/21 |
| language: mixed | 10/10 |
| author: claude-draft | 43/49 (answerable 35/41, no answer 8/8) |
| author: example | 6/6 (answerable 5/5, no answer 1/1) |
| author: wu | 17/18 (answerable 13/14, no answer 4/4) |

- Answerable questions where the model said all or part of the answer was missing: 4
- No-answer questions where the model gave an answer instead of refusing: 0
- Answerable questions whose returned sources included an expected file: 60/60
- Errors: 0
- End-to-end latency per question: P50 3274.4 ms, P95 8853.3 ms (n=73)

## Failures

### cd-direct-zh-02 (direct, zh)

- Question: 梯形图（ladder logic）这个名字是怎么来的？
- Keyword hits: {'rail|轨|竖': False}; refused: False; error: None
- Returned sources: Ladder_logic.md, Programmable_logic_controller.md
- Answer:

> 提供的文档没有说明“梯形图（ladder logic）”这个名字的由来，因此无法从这些材料中找到答案。
> 
> 文档中只提到：梯形图是一种图形化编程语言，外观类似用机电继电器搭建的系统原理图 [Programmable_logic_controller.md p.1]；并且梯形图中的“rung”（梯级）代表一条规则 [Ladder_logic.md p.1]，但并未解释名称本身的来源。

### cd-num-en-08 (numeric, en)

- Question: How many corporate members does ODVA have?
- Keyword hits: {'300': False}; refused: True; error: None
- Returned sources: Distributed_control_system.md, EtherNet_IP.md, Optical_character_recognition.md
- Answer:

> The answer cannot be found in the provided documents. The context mentions that EtherNet/IP is under the sole control of ODVA and its members and that ODVA, Inc. manages all four CIP-based networks, but it does not state how many corporate members ODVA has [EtherNet_IP.md p.1].

### cd-cross-en-01 (cross_doc, en)

- Question: Which barcode made barcodes commercially successful in supermarkets, and whose proposal was chosen for its design?
- Keyword hits: {'Universal Product Code|UPC': True, 'Laurer': False}; refused: True; error: None
- Returned sources: Barcode.md
- Answer:

> The Universal Product Code barcode made barcodes commercially successful by being adopted to automate supermarket checkout systems [Barcode.md p.1]. The provided documents do not contain information about whose proposal was chosen for its design.

### cd-cross-en-04 (cross_doc, en)

- Question: Which protocol is often used between a SCADA supervisory computer and remote terminal units, and which PLC maker created it?
- Keyword hits: {'Modbus': True, 'Modicon': False}; refused: False; error: None
- Returned sources: Modbus.md, Programmable_logic_controller.md, SCADA.md
- Answer:

> The protocol often used to connect a plant/system supervisory computer with a remote terminal unit (RTU) in SCADA systems is Modbus [Modbus.md p.1]. Modbus uses serial communication lines, Ethernet, or the Internet protocol suite as a transport layer, and supports communication to and from multiple devices on the same cable or Ethernet network [Modbus.md p.1].
> 
> However, the provided documents do not state which PLC maker created Modbus, so that part of the answer cannot be found in the provided context.

### cd-cross-en-06 (cross_doc, en)

- Question: At which level of a SCADA system do PLCs sit, and what kind of real-time system is a PLC?
- Keyword hits: {'Level 1|level 1': False, 'hard real-time': False}; refused: False; error: None
- Returned sources: Programmable_logic_controller.md, SCADA.md
- Answer:

> PLCs sit at the subordinate/field control level beneath the SCADA supervisory system: SCADA provides high-level supervision and operator interfaces, while subordinated operations such as real-time control logic and controller calculations are performed by networked modules connected to field sensors and actuators [SCADA.md p.1]. Sensors and actuators are monitored and controlled from PLCs or a DCS [SCADA.md p.1].
> 
> A PLC generally contains a real-time operating system, such as OS-9 or VxWorks [Programmable_logic_controller.md p.1], and PLCs operate autonomously on near-real-time control of the process using the last command given from the supervisory system [SCADA.md p.1].

### cd-cross-en-08 (cross_doc, en)

- Question: Which code was invented for labelling automobile parts, and what product carried the first UPC ever scanned at a checkout?
- Keyword hits: {'QR': False, 'Juicy Fruit': False}; refused: True; error: None
- Returned sources: Barcode.md, Universal_Product_Code.md
- Answer:

> The provided documents do not contain the answer to either part of the question: they do not identify a code invented specifically for labelling automobile parts, nor do they state what product carried the first UPC ever scanned at a checkout.

### wu-para-en-02 (paraphrase, en)

- Question: When a Modbus slave receives a corrupted message that fails its CRC or parity check, what does it send back to the master?
- Keyword hits: {'not respond|no response|nothing|not send|no reply|ignore|discard|timeout|time out': False}; refused: True; error: None
- Returned sources: Modbus.md
- Answer:

> The provided documents do not contain the answer to what a Modbus slave sends back to the master when it receives a corrupted message that fails its CRC or parity check.

## Scoring changes made after seeing answers

- Refusal phrases: `EXTRA_REFUSAL_MARKERS` was extended twice, after the first run and after the blind-set run ("没有找到"); each time a correct refusal had been scored as an answer.
- `--rescore` re-applies the current rules to the saved answers without calling the LLM again.
- ex-mixed-01: Keyword widened from "four" to "four|4" after the blind-set run, where the Chinese answer said "4 个"; the answer was correct.
- cd-num-zh-01: Added alt quote: the 12-digit fact is also stated in the Encoding section, which retrieval returned first.

## No-answer questions: what the model said

- ex-noanswer-en-01 (refused): The answer cannot be found in the provided documents. The context mentions only that PLCs "can be designed for many arrangements of digital and analog I/O, extended temperature ranges, immunity to ele
- cd-none-en-01 (refused): The answer cannot be found in the provided documents. The context describes the Modicon 084 as the first PLC, built in 1969 as Bedford Associates' eighty-fourth project [Programmable_logic_controller.
- cd-none-zh-02 (refused): 提供的文档中没有关于三菱 FX5U PLC 的信息，因此无法从这些文档中确定它最多支持多少个 I/O 点。

文档只笼统地提到 PLC 的规模可以从“具有数十个输入和输出（I/O）的小型模块化设备”到“具有数千个 I/O 的大型机架式模块化设备”不等 [Programmable_logic_controller.md p.1]，但未涉及任何具体型号（包括 FX5U）的 I/O 点数上限。
- cd-none-en-03 (refused): The answer cannot be found in the provided documents. The context describes OPC UA's transport protocols (TCP, UDP, Ethernet, HTTPS, WebSockets, AMQP, MQTT) [OPC_Unified_Architecture.md p.1] and its c
- cd-none-en-04 (refused): The answer cannot be found in the provided documents.
- cd-none-zh-05 (refused): 在提供的文档中无法找到该问题的答案。所给内容仅泛泛介绍了条码阅读器的一般原理与用途，并未提及 SICK 公司或其生产的任何型号。[Barcode.md p.1]
- cd-none-en-06 (refused): The answer cannot be found in the provided documents. The context states only that in 2004 the rights were transferred to the Modbus Organization, described as "a trade association of users and suppli
- cd-none-en-07 (refused): The answer cannot be found in the provided documents. The context describes EtherNet/IP as an industrial network protocol that adapts CIP to standard Ethernet and notes its management by ODVA, Inc. [E
- cd-none-mixed-08 (refused): 提供的文档中没有包含 Code 128 扫描器的典型读取距离这一信息，因此无法从所给内容中找到答案。文档仅提到条码越长，激光扫描器需要距离条码图像越远，超过一定长度/距离后读取会变得困难甚至无法读取 [Code_128.md p.1]，但未给出具体的典型读取距离数值。
- wu-none-zh-01 (refused): 提供的文档中没有关于西门子 S7-1500 PLC 的 Profinet 接口最多可连接多少个 IO-Device 的信息，因此无法从所给资料中找到答案。
- wu-none-en-02 (refused): The answer cannot be found in the provided documents. The context discusses RS-485 as a physical layer option for Modbus over Serial Line [Modbus.md p.1], but it does not specify any termination resis
- wu-none-mixed-03 (refused): 提供的文档中没有关于基恩士（Keyence）SR-X 系列读码器 IP 防护等级的信息，因此无法从这些材料中找到答案。
- wu-none-zh-04 (refused): 提供的文档中没有找到关于这一问题的答案。文档仅介绍了机器视觉的定义、应用领域（如自动检测、过程控制、机器人引导）以及成像方式（可见光2D成像、多光谱、高光谱、红外、线扫描、3D表面成像和X射线成像等）[Machine_vision.md p.1]，并未涉及打光选型或针对反光金属表面划痕检测应选用何种光源的内容。
