# 出题指南

目标：出 **40–60 道题**，写进 `questions.json`。现在文件里的 6 道是 `"author": "example"` 的示例，只用来检查流程跑得通。你出的题写 `"author": "wu"`。

## 为什么题要你自己出

面试官一定会问三件事：题是谁出的？怎么判断对错？有没有用这些题调过参数？
你自己出题、自己标证据，才答得出来。**另外，出完题、看过第一次结果之后，不要回头去改题目或改系统配置来刷分。**要改就另开一批新题当盲测。

## 先读文档

文档在 `corpus/` 里，共 15 篇英文维基百科文章（PLC、梯形图、SCADA、DCS、条码、UPC、二维码、Data Matrix、Code 128、OCR、机器视觉、Modbus、PROFINET、EtherNet/IP、OPC UA）。
挑你熟悉或者感兴趣的段落出题，不需要读完全部。

## 题目数量建议（共 48 题左右）

| 类别 | 数量 | 怎么出 |
|---|---:|---|
| `direct` 直接查询 | 12 | 问法和原文很接近 |
| `paraphrase` 换说法 | 10 | 同一个事实，换一种问法，**不要照抄原文用词**。这类最能看出向量检索的真实水平 |
| `cross_doc` 跨文档 | 8 | 答案需要两篇文章，比如"发明第一台 PLC 的公司，后来还发布了什么协议" |
| `numeric` 数字 | 10 | 答案是数字、年份、数量 |
| `no_answer` 无答案 | 8 | 主题相关但文档里**确实没有**，比如具体型号的参数、价格。出完用搜索确认文档里真的没有 |

语言：大约一半英文、三分之一中文、其余中英混合。中文和混合题必须写 `rewritten_en`，即你自己翻成英文的检索用问题。系统真实运行时这一步由大模型改写，这里先人工固定，排除改写本身的误差。

## 每道题的格式

```json
{
  "id": "wu-paraphrase-zh-03",
  "author": "wu",
  "category": "paraphrase",
  "language": "zh",
  "question": "最早的可编程控制器是给哪家汽车公司做的？",
  "rewritten_en": "Which car maker was the first programmable controller built for?",
  "should_answer": true,
  "expected_keywords": ["General Motors"],
  "evidence": [
    {"source": "Programmable_logic_controller.md", "quote": "for General Motors in 1968"}
  ]
}
```

- `id`：唯一编号，建议写成 `wu-类别-语言-序号`。
- `expected_keywords`：正确答案里必须出现的词，以后跑端到端时用来判断答案对错。
- `evidence.quote`：从原文**原样复制**的一小段，至少 3 个词，而且要在同一段落里，不能跨段。脚本按它判断检索有没有找到证据。
- `cross_doc` 要写两条以上 evidence，分别来自不同文件。
- `no_answer` 题：`should_answer` 写 `false`，`expected_keywords` 和 `evidence` 都写 `[]`。

## 检查和运行

在项目根目录：

```powershell
.venv\Scripts\python -m evaluation.scripts.eval_public --check
```

它会指出哪道题缺字段、引文在原文里找不到，或者跨文档题只用了一个文件。全部通过后：

```powershell
.venv\Scripts\python -m evaluation.scripts.eval_public --rebuild
```

报告在 `results/public_retrieval_report.md`。

## 看结果时要想的问题（面试会问）

1. 没找到证据的题，是向量没召回（前 10 都没有），还是召回了但重排排错了？
2. `paraphrase` 是不是明显比 `direct` 差？为什么？
3. 中文题经过人工英文改写后，和英文题还有没有差距？
4. 无答案题有几道被距离阈值直接挡住了？没挡住的，交给模型以后它能不能拒答？这要在端到端评测里看。
