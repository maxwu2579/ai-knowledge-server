"""Offline tests for the public retrieval evaluation helpers (no models, no Chroma)."""

from evaluation.scripts.eval_public import (
    evidence_ranks,
    hit_at,
    percentile,
    recall_at,
    reciprocal_rank,
    summarize,
    validate,
)

CHUNKS = {
    "a.md": ["Code 128 includes 108 symbols in total.", "Unrelated text about PLCs."],
    "b.md": ["Modbus was originally published in 1979 by Modicon."],
}


def q(**over):
    base = {
        "id": "q1", "category": "direct", "language": "en", "question": "?",
        "should_answer": True, "expected_keywords": ["108"],
        "evidence": [{"source": "a.md", "quote": "includes 108 symbols"}],
    }
    base.update(over)
    return base


def test_valid_question_passes():
    assert validate([q()], CHUNKS) == []


def test_quote_must_exist_in_a_single_chunk_and_whitespace_is_ignored():
    assert validate([q(evidence=[{"source": "a.md", "quote": "includes   108\nsymbols"}])], CHUNKS) == []
    errors = validate([q(evidence=[{"source": "a.md", "quote": "includes 109 symbols"}])], CHUNKS)
    assert any("not found" in e for e in errors)


def test_rules_for_language_category_and_duplicates():
    assert any("rewritten_en" in e for e in validate([q(language="zh")], CHUNKS))
    assert any("two files" in e for e in validate([q(category="cross_doc")], CHUNKS))
    assert any("duplicate" in e for e in validate([q(), q()], CHUNKS))
    no_answer = q(category="no_answer", should_answer=False, expected_keywords=[], evidence=[])
    assert validate([no_answer], CHUNKS) == []
    assert any("empty evidence" in e for e in validate([q(category="no_answer", should_answer=False)], CHUNKS))


def test_evidence_ranks_need_matching_source():
    results = [
        {"source": "b.md", "text": "includes 108 symbols"},  # right text, wrong file: not a hit
        {"source": "a.md", "text": "Code 128 includes 108 symbols in total."},
    ]
    ev = [{"source": "a.md", "quote": "includes 108 symbols"}, {"source": "b.md", "quote": "published in 1979"}]
    assert evidence_ranks(results, ev) == [2, None]


def test_hit_recall_and_mrr():
    ranks = [2, None]
    assert not hit_at(ranks, 1) and hit_at(ranks, 3)
    assert recall_at(ranks, 5) == 0.5
    assert reciprocal_rank(ranks) == 0.5
    assert reciprocal_rank([None]) == 0.0
    assert reciprocal_rank([11]) == 0.0  # outside top 10


def test_summarize_uses_answerable_rows_as_denominator():
    rows = [{"ranks": {"vector": [1], "rerank": [1]}}, {"ranks": {"vector": [None], "rerank": [4]}}]
    s = summarize(rows, "rerank")
    assert s["n"] == 2 and s["hit@1"] == 0.5 and s["hit@5"] == 1.0
    assert summarize([], "rerank") == {"n": 0}


def test_percentile_nearest_rank():
    values = list(range(1, 21))  # 1..20
    assert percentile(values, 0.95) == 19  # ceil(0.95 * 20) = 19th value
    assert percentile(values, 0.5) == 10
    assert percentile([], 0.5) is None


def test_alt_quotes_and_keyword_alternatives():
    from evaluation.scripts.eval_public import keyword_passes

    ev = [{"source": "a.md", "quote": "not in this chunk", "alt_quotes": ["includes 108 symbols"]}]
    assert evidence_ranks([{"source": "a.md", "text": "Code 128 includes 108 symbols."}], ev) == [1]
    assert keyword_passes("它是两条竖线", ["rail|竖"]) == {"rail|竖": True}
    assert keyword_passes("General Motors", ["general motors", "1968"]) == {"general motors": True, "1968": False}


def test_refusal_detection_covers_the_system_prompt_wording():
    from evaluation.scripts.eval_public import is_refusal_e2e, score_e2e

    assert is_refusal_e2e("The answer cannot be found in the provided documents.")
    assert is_refusal_e2e("提供的文档中没有关于 SICK 公司的信息，无法找到答案。")
    assert not is_refusal_e2e("Code 128 includes 108 symbols [Code_128.md p.1].")
    no_answer = {"should_answer": False, "expected_keywords": []}
    assert score_e2e(no_answer, "The answer cannot be found in the provided documents.", None)["passed"]
    assert not score_e2e(no_answer, "It costs 500 dollars.", None)["passed"]
