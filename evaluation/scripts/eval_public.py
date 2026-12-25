"""
Public retrieval evaluation on an open Wikipedia corpus. No LLM calls, no API cost.

It runs the production retrieval path (store._vector_search + reranker.rerank) against a
separate Chroma store built from evaluation/public/corpus, and scores each question by
whether the returned chunks contain the labelled evidence quotes.

Usage (from the project root):
    py -m evaluation.scripts.eval_public --check      # validate questions.json only (no models)
    py -m evaluation.scripts.eval_public --rebuild    # rebuild the public store, then evaluate
    py -m evaluation.scripts.eval_public              # evaluate with the existing store

Outputs: evaluation/public/results/public_retrieval_results.json and public_retrieval_report.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

from evaluation.paths import CHROMA_DATA_ROOT, PROJECT_ROOT

PUBLIC_DIR = PROJECT_ROOT / "evaluation" / "public"
CORPUS_DIR = PUBLIC_DIR / "corpus"
QUESTIONS_PATH = PUBLIC_DIR / "questions.json"
RESULTS_DIR = PUBLIC_DIR / "results"
DB_DIR = CHROMA_DATA_ROOT / "chroma_data_public"

CATEGORIES = ("direct", "paraphrase", "cross_doc", "numeric", "no_answer")
LANGUAGES = ("en", "zh", "mixed")
THRESHOLD = 0.85  # same as store.search
CONFIGS = ("vector", "rerank")  # vector: distance order; rerank: production Cross-Encoder order
KS = (1, 3, 5)


# ---------------------------------------------------------------- pure helpers (unit-tested)

def norm(text: str) -> str:
    """Lower-case and collapse whitespace, so quotes match across line wraps."""
    return " ".join(text.split()).lower()


def validate(questions: list[dict], chunk_texts: dict[str, list[str]]) -> list[str]:
    """Return a list of problems; empty means the question set is usable."""
    errors: list[str] = []
    seen: set[str] = set()
    for q in questions:
        qid = q.get("id", "<no id>")
        for field in ("id", "category", "language", "question", "should_answer", "expected_keywords", "evidence"):
            if field not in q:
                errors.append(f"{qid}: missing field '{field}'")
        if qid in seen:
            errors.append(f"{qid}: duplicate id")
        seen.add(qid)
        cat, lang, evidence = q.get("category"), q.get("language"), q.get("evidence") or []
        if cat not in CATEGORIES:
            errors.append(f"{qid}: category must be one of {CATEGORIES}")
        if lang not in LANGUAGES:
            errors.append(f"{qid}: language must be one of {LANGUAGES}")
        if lang in ("zh", "mixed") and not q.get("rewritten_en"):
            errors.append(f"{qid}: zh / mixed questions need 'rewritten_en' (the English query used for retrieval)")
        if q.get("should_answer"):
            if cat == "no_answer":
                errors.append(f"{qid}: category no_answer must have should_answer false")
            if not evidence:
                errors.append(f"{qid}: answerable questions need at least one evidence quote")
            if not q.get("expected_keywords"):
                errors.append(f"{qid}: answerable questions need expected_keywords")
            if cat == "cross_doc" and len({e.get('source') for e in evidence}) < 2:
                errors.append(f"{qid}: cross_doc needs evidence from at least two files")
        else:
            if cat != "no_answer":
                errors.append(f"{qid}: should_answer false is only for category no_answer")
            if evidence:
                errors.append(f"{qid}: no_answer questions must have empty evidence")
        for e in evidence:
            src = e.get("source")
            if src not in chunk_texts:
                errors.append(f"{qid}: unknown source '{src}'")
                continue
            for quote in quotes_of(e):
                if len(quote.split()) < 3:
                    errors.append(f"{qid}: quote '{quote}' is too short to be unambiguous (use 3+ words)")
                elif not any(norm(quote) in norm(t) for t in chunk_texts[src]):
                    errors.append(f"{qid}: quote not found inside a single chunk of {src}: '{quote}'")
    return errors


def quotes_of(evidence_item: dict) -> list[str]:
    """The main quote plus any alt_quotes: places in the same file that state the same fact."""
    return [evidence_item.get("quote", "")] + list(evidence_item.get("alt_quotes", []))


def keyword_passes(answer: str, keywords: list[str]) -> dict[str, bool]:
    """Each keyword may list alternatives separated by '|' (for example Chinese and English forms)."""
    folded = answer.casefold()
    return {kw: any(alt.strip().casefold() in folded for alt in kw.split("|")) for kw in keywords}


def evidence_ranks(results: list[dict], evidence: list[dict]) -> list[int | None]:
    """For each evidence item, the 1-based rank of the first returned chunk containing it."""
    ranks: list[int | None] = []
    for e in evidence:
        rank = None
        for i, chunk in enumerate(results, start=1):
            if chunk["source"] == e["source"] and any(norm(qt) in norm(chunk["text"]) for qt in quotes_of(e)):
                rank = i
                break
        ranks.append(rank)
    return ranks


def hit_at(ranks: list[int | None], k: int) -> bool:
    """At least one evidence item is in the top k."""
    return any(r is not None and r <= k for r in ranks)


def recall_at(ranks: list[int | None], k: int) -> float:
    """Share of evidence items in the top k (matters for cross_doc questions)."""
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def reciprocal_rank(ranks: list[int | None], k: int = 10) -> float:
    found = [r for r in ranks if r is not None and r <= k]
    return 1.0 / min(found) if found else 0.0


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile: the ceil(p * n)-th smallest value."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(1, math.ceil(p * len(ordered))) - 1]


def summarize(rows: list[dict], config: str) -> dict:
    """Metrics over answerable rows for one config. Denominator = number of answerable rows."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    out = {"n": n}
    for k in KS:
        out[f"hit@{k}"] = sum(hit_at(r["ranks"][config], k) for r in rows) / n
    out["recall@5"] = sum(recall_at(r["ranks"][config], 5) for r in rows) / n
    out["mrr@10"] = sum(reciprocal_rank(r["ranks"][config]) for r in rows) / n
    return out


# ---------------------------------------------------------------- pipeline

def load_chunk_texts() -> dict[str, list]:
    from chunker import load_document_paragraphs

    return {f.name: load_document_paragraphs(f) for f in sorted(CORPUS_DIR.glob("*.md"))}


def public_store():
    """The production store module, pointed at the public Chroma directory."""
    import store

    store.DB_DIR = DB_DIR
    return store


def rebuild(store, chunks: dict[str, list]) -> int:
    if DB_DIR.exists():
        shutil.rmtree(DB_DIR)
    return sum(store.add_chunks(cs) for cs in chunks.values())


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=PROJECT_ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def evaluate(store, questions: list[dict]) -> dict:
    from reranker import CE_MODEL, get_scorer, rerank

    started = time.perf_counter()
    store.warm_up_vector_components()
    cold_vector_ms = (time.perf_counter() - started) * 1000
    started = time.perf_counter()
    scorer = get_scorer()
    if scorer is not None:
        scorer.predict([("warm up", "warm up")], show_progress_bar=False)
    cold_rerank_ms = (time.perf_counter() - started) * 1000

    rows = []
    for q in questions:
        query = q.get("rewritten_en") or q["question"]
        t0 = time.perf_counter()
        hits = store._vector_search(query, THRESHOLD)
        t1 = time.perf_counter()
        reranked = rerank(query, hits, top_k=None)
        t2 = time.perf_counter()
        evidence = q.get("evidence") or []
        rows.append({
            "id": q["id"],
            "author": q.get("author", ""),
            "category": q["category"],
            "language": q["language"],
            "question": q["question"],
            "query": query,
            "should_answer": q["should_answer"],
            "label_note": q.get("label_note", ""),
            "candidates": len(hits),
            "best_distance": round(hits[0]["distance"], 4) if hits else None,
            "ranks": {"vector": evidence_ranks(hits, evidence), "rerank": evidence_ranks(reranked, evidence)},
            "top3_rerank": [{"source": c["source"], "distance": round(c["distance"], 4), "text": c["text"][:160]}
                            for c in reranked[:3]],
            "vector_ms": round((t1 - t0) * 1000, 2),
            "rerank_ms": round((t2 - t1) * 1000, 2),
        })

    chunk_count = public_store().get_metadata_collection().count()
    return {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "environment": {
            "commit": git_commit(),
            "python": platform.python_version(),
            "machine": f"{platform.system()} {platform.release()} / {platform.processor() or platform.machine()}",
            "embedding_model": store.EMBED_MODEL,
            "rerank_model": CE_MODEL,
            "reranker_loaded": scorer is not None,
            "threshold": THRESHOLD,
            "recall_limit": store.RERANK_RECALL,
            "corpus_files": len(list(CORPUS_DIR.glob('*.md'))),
            "chunks": chunk_count,
            "cold_vector_ms": round(cold_vector_ms, 1),
            "cold_rerank_ms": round(cold_rerank_ms, 1),
        },
        "rows": rows,
    }


# ---------------------------------------------------------------- report

def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def metrics_table(groups: list[tuple[str, list[dict]]]) -> list[str]:
    lines = ["| Group | n | Config | Hit@1 | Hit@3 | Hit@5 | Evidence Recall@5 | MRR@10 |",
             "|---|---:|---|---:|---:|---:|---:|---:|"]
    for name, rows in groups:
        for cfg in CONFIGS:
            s = summarize(rows, cfg)
            if s["n"] == 0:
                continue
            lines.append(f"| {name} | {s['n']} | {cfg} | {pct(s['hit@1'])} | {pct(s['hit@3'])} | {pct(s['hit@5'])} "
                         f"| {pct(s['recall@5'])} | {s['mrr@10']:.3f} |")
    return lines


BLIND_AUTHOR = "wu"  # written by the project author, frozen in git before the first run


def author_groups(rows: list[dict]) -> list[tuple[str, list[dict]]]:
    authors = sorted({r["author"] or "unknown" for r in rows})
    return [(f"author: {a}", [r for r in rows if (r["author"] or "unknown") == a]) for a in authors]


def render_report(result: dict) -> str:
    env, rows = result["environment"], result["rows"]
    answerable = [r for r in rows if r["should_answer"]]
    unanswerable = [r for r in rows if not r["should_answer"]]
    authors = {}
    for r in rows:
        authors[r["author"] or "unknown"] = authors.get(r["author"] or "unknown", 0) + 1

    out = ["# Public Retrieval Evaluation", "",
           f"Generated `{result['generated']}` on commit `{env['commit']}`.", "",
           "Retrieval only: no LLM is called, so this measures whether the right evidence reaches the model, "
           "not answer quality. Chinese and mixed questions use their hand-written `rewritten_en` query.", "",
           "## Setup", "",
           f"- Corpus: {env['corpus_files']} English Wikipedia articles → {env['chunks']} chunks (see `ATTRIBUTION.md`)",
           f"- Questions: {len(rows)} total, {len(answerable)} answerable, {len(unanswerable)} with no answer in the corpus; "
           f"authors: {', '.join(f'{k} {v}' for k, v in sorted(authors.items()))}",
           f"- Embedding `{env['embedding_model']}`, cosine distance threshold {env['threshold']}, "
           f"top {env['recall_limit']} candidates; reranker `{env['rerank_model']}` (loaded: {env['reranker_loaded']})",
           f"- Machine: {env['machine']}, Python {env['python']}", "",
           "**Metrics** (denominator = answerable questions in the group): Hit@k = at least one evidence quote is in a "
           "returned chunk ranked ≤ k; Evidence Recall@5 = share of a question's evidence quotes found in the top 5 "
           "(differs from Hit@5 only for cross-document questions); MRR@10 = mean of 1 / rank of the first evidence chunk.",
           "Both configs rank the same ≤ 10 candidates, so they share the same Hit@10.", "",
           "## Results", ""]
    groups = [("all", answerable)]
    groups += [(f"category: {c}", [r for r in answerable if r["category"] == c]) for c in CATEGORIES if c != "no_answer"]
    groups += [(f"language: {l}", [r for r in answerable if r["language"] == l]) for l in LANGUAGES]
    groups += author_groups(answerable)
    out += metrics_table(groups)

    blind = [r for r in answerable if r["author"] == BLIND_AUTHOR]
    if blind:
        out += ["", f"### Blind set (author `{BLIND_AUTHOR}`)", "",
                "Written without querying the system and committed (2a37093) before its first run. "
                "The other questions were drafted while the evaluation was being built.", ""]
        bgroups = [("all", blind)]
        bgroups += [(f"category: {c}", [r for r in blind if r["category"] == c]) for c in CATEGORIES if c != "no_answer"]
        out += metrics_table([(n, g) for n, g in bgroups if g])

    out += ["", "## Questions with no answer in the corpus", "",
            "Refusal is decided by the LLM, so it is measured in the end-to-end run. Here we only report whether the "
            "distance threshold already filtered everything out.", ""]
    if unanswerable:
        empty = sum(1 for r in unanswerable if r["candidates"] == 0)
        out.append(f"- Retrieval returned nothing for {empty}/{len(unanswerable)}; "
                   f"the rest passed candidates to the model (best distances: "
                   f"{', '.join(str(r['best_distance']) for r in unanswerable)}).")
    else:
        out.append("- None in this set.")

    vec = [r["vector_ms"] for r in rows]
    rr = [r["rerank_ms"] for r in rows]
    out += ["", "## Latency (this machine, warm, per question)", "",
            "| Stage | P50 ms | P95 ms | n |", "|---|---:|---:|---:|",
            f"| vector search | {percentile(vec, .5)} | {percentile(vec, .95)} | {len(vec)} |",
            f"| rerank | {percentile(rr, .5)} | {percentile(rr, .95)} | {len(rr)} |", "",
            f"Cold start before the first question: vector {env['cold_vector_ms']} ms, reranker {env['cold_rerank_ms']} ms. "
            "Percentiles use the nearest-rank method; small samples are not stable estimates.", ""]

    misses = [r for r in answerable if not hit_at(r["ranks"]["rerank"], 5)]
    out += ["## Misses (rerank, evidence not in top 5)", ""]
    if not misses:
        out.append("None.")
    for r in misses:
        out += [f"### {r['id']} ({r['category']}, {r['language']})", "",
                f"- Question: {r['question']}", f"- Query: {r['query']}",
                f"- Evidence ranks: vector {r['ranks']['vector']}, rerank {r['ranks']['rerank']} (None = not in top 10)",
                "- Top results after rerank:"]
        out += [f"  {i}. `{c['source']}` (distance {c['distance']}): {c['text']}…" for i, c in enumerate(r["top3_rerank"], 1)]
        out.append("")

    notes = [r for r in rows if r.get("label_note")]
    out += ["## Label changes after the first run", ""]
    out += [f"- {r['id']}: {r['label_note']}" for r in notes] or ["None."]
    out.append("")

    changed = [(r, reciprocal_rank(r["ranks"]["vector"]), reciprocal_rank(r["ranks"]["rerank"])) for r in answerable]
    better = [r["id"] for r, v, k in changed if k > v]
    worse = [r["id"] for r, v, k in changed if k < v]
    out += ["", "## Rerank vs vector order", "",
            f"- Rerank moved the first evidence up for {len(better)} question(s): {', '.join(better) or '-'}",
            f"- Rerank moved it down for {len(worse)} question(s): {', '.join(worse) or '-'}", ""]
    return "\n".join(out)


# ---------------------------------------------------------------- end-to-end (calls the LLM)

# The acceptance script's refusal phrases, plus the wording the system prompt itself asks for
# ("state that the answer cannot be found in the provided documents") and its Chinese forms.
# Added after the first run, when 8 of 9 correct refusals were scored as answers.
EXTRA_REFUSAL_MARKERS = (
    "cannot be found in the provided documents",
    "do not contain information",
    "does not contain information",
    "does not contain a figure",
    "无法找到",
    "找不到",
    "没有关于",
    "没有包含",
    # Added after the blind-set run (wu-none-zh-04 was a correct refusal scored as an answer).
    "没有找到",
)


def is_refusal_e2e(answer: str) -> bool:
    from evaluation.scripts.eval_acceptance import is_refusal

    folded = answer.casefold()
    return is_refusal(answer) or any(m.casefold() in folded for m in EXTRA_REFUSAL_MARKERS)


def score_e2e(q: dict, answer: str, error: str | None) -> dict:
    refused = is_refusal_e2e(answer)
    kw = keyword_passes(answer, q["expected_keywords"]) if q["should_answer"] else {}
    if q["should_answer"]:
        passed = error is None and all(kw.values())
    else:
        passed = error is None and refused
    return {"keyword_hits": kw, "refused": refused, "passed": passed}


def run_e2e(store, questions: list[dict]) -> dict:
    """Run the production ask() (LLM rewrite for Chinese, retrieval, grounded answer) on the public store."""
    import ask

    rows = []
    for q in questions:
        started = time.perf_counter()
        error, answer, sources = None, "", []
        try:
            result = ask.ask(q["question"])
            answer, sources = result["answer"], result["sources"]
        except Exception as exc:  # record and continue; the report counts errors separately
            error = f"{type(exc).__name__}: {exc}"
        latency_ms = (time.perf_counter() - started) * 1000
        expected_sources = {e["source"] for e in q.get("evidence") or []}
        returned_sources = {s["source"] for s in sources}
        rows.append({
            "id": q["id"], "author": q.get("author", ""), "category": q["category"], "language": q["language"],
            "question": q["question"], "should_answer": q["should_answer"], "answer": answer,
            **score_e2e(q, answer, error),
            "source_hit": bool(expected_sources & returned_sources) if q["should_answer"] else None,
            "returned_sources": sorted(returned_sources), "error": error,
            "latency_ms": round(latency_ms, 1),
        })
        print(f"{q['id']}: {'PASS' if rows[-1]['passed'] else 'FAIL'} ({latency_ms:.0f} ms)", flush=True)
    return {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "model": ask.MODEL, "base_url": ask.BASE_URL, "commit": git_commit(), "rows": rows,
    }


def render_e2e_report(result: dict) -> str:
    rows = result["rows"]
    ans = [r for r in rows if r["should_answer"]]
    una = [r for r in rows if not r["should_answer"]]

    def rate(group: list[dict]) -> str:
        return f"{sum(r['passed'] for r in group)}/{len(group)}" if group else "-"

    lat = [r["latency_ms"] for r in rows if r["error"] is None]
    out = ["# Public End-to-End Evaluation", "",
           f"Generated `{result['generated']}` on commit `{result['commit']}` with model `{result['model']}`.", "",
           "Each question goes through the production `ask()`: Chinese questions are rewritten to English by the "
           "LLM (not the hand-written rewrite used in the retrieval run), then retrieval, then a grounded answer.", "",
           "**Scoring.** Answerable: passes if the answer contains every expected keyword (a keyword may list "
           "alternatives with `|`). No-answer: passes if the answer is a refusal, detected by the refusal phrases of "
           "`eval_acceptance.py` plus `EXTRA_REFUSAL_MARKERS` (added after the first run; see the script). Keyword checks are a proxy and can miss correct answers "
           "phrased differently, so every failure is listed below for manual review.", "",
           "## Results", "", "| Group | Passed |", "|---|---:|",
           f"| answerable | {rate(ans)} |", f"| no answer (correct refusal) | {rate(una)} |", f"| all | {rate(rows)} |"]
    out += [f"| category: {c} | {rate([r for r in rows if r['category'] == c])} |" for c in CATEGORIES]
    out += [f"| language: {l} | {rate([r for r in rows if r['language'] == l])} |" for l in LANGUAGES]
    for name, group in author_groups(rows):
        g_ans = [r for r in group if r["should_answer"]]
        g_una = [r for r in group if not r["should_answer"]]
        out.append(f"| {name} | {rate(group)} (answerable {rate(g_ans)}, no answer {rate(g_una)}) |")
    false_refusals = [r for r in ans if r["refused"]]
    leaked = [r for r in una if not r["refused"]]
    out += ["",
            f"- Answerable questions where the model said all or part of the answer was missing: {len(false_refusals)}",
            f"- No-answer questions where the model gave an answer instead of refusing: {len(leaked)}",
            f"- Answerable questions whose returned sources included an expected file: "
            f"{sum(1 for r in ans if r['source_hit'])}/{len(ans)}",
            f"- Errors: {sum(1 for r in rows if r['error'])}",
            f"- End-to-end latency per question: P50 {percentile(lat, .5)} ms, P95 {percentile(lat, .95)} ms (n={len(lat)})",
            "", "## Failures", ""]
    fails = [r for r in rows if not r["passed"]]
    if not fails:
        out.append("None.")
    for r in fails:
        out += [f"### {r['id']} ({r['category']}, {r['language']})", "",
                f"- Question: {r['question']}",
                f"- Keyword hits: {r['keyword_hits']}; refused: {r['refused']}; error: {r['error']}",
                f"- Returned sources: {', '.join(r['returned_sources']) or '-'}",
                "- Answer:", "", "> " + r["answer"].replace("\n", "\n> "), ""]
    out += ["## Scoring changes made after seeing answers", "",
            "- Refusal phrases: `EXTRA_REFUSAL_MARKERS` was extended twice, after the first run and after the "
            "blind-set run (\"没有找到\"); each time a correct refusal had been scored as an answer.",
            "- `--rescore` re-applies the current rules to the saved answers without calling the LLM again."]
    out += [f"- {r['id']}: {r['label_note']}" for r in rows if r.get("label_note")]
    out += ["", "## No-answer questions: what the model said", ""]
    for r in una:
        out.append(f"- {r['id']} ({'refused' if r['refused'] else 'ANSWERED'}): {r['answer'][:200]}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="validate questions.json and exit")
    parser.add_argument("--rebuild", action="store_true", help="rebuild the public Chroma store first")
    parser.add_argument("--rescore", action="store_true", help="re-score the saved end-to-end answers without calling the LLM")
    parser.add_argument("--e2e", action="store_true", help="end-to-end run through ask(); calls the LLM and costs money")
    args = parser.parse_args(argv)

    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    chunks = load_chunk_texts()
    errors = validate(questions, {name: [c.text for c in cs] for name, cs in chunks.items()})
    counts = {c: sum(1 for q in questions if q.get("category") == c) for c in CATEGORIES}
    print(f"{len(questions)} questions: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if errors:
        print("\n".join(["Problems in questions.json:"] + [f"  - {e}" for e in errors]))
        return 1
    print("questions.json OK")
    if args.check:
        return 0

    store = public_store()
    if args.rebuild or not DB_DIR.exists():
        print(f"Building public store: {rebuild(store, chunks)} chunks")
    if args.e2e or args.rescore:
        if args.rescore:  # re-score saved answers with the current scoring rules; no LLM calls
            e2e = json.loads((RESULTS_DIR / "public_e2e_results.json").read_text(encoding="utf-8"))
            by_id = {q["id"]: q for q in questions}
            for row in e2e["rows"]:
                row.update(score_e2e(by_id[row["id"]], row["answer"], row["error"]))
                row["label_note"] = by_id[row["id"]].get("label_note", "")
            e2e["rescored"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        else:
            e2e = run_e2e(store, questions)
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        (RESULTS_DIR / "public_e2e_results.json").write_text(
            json.dumps(e2e, ensure_ascii=False, indent=2), encoding="utf-8")
        report = render_e2e_report(e2e)
        (RESULTS_DIR / "public_e2e_report.md").write_text(report, encoding="utf-8")
        print(report)
        return 0
    result = evaluate(store, questions)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "public_retrieval_results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    report = render_report(result)
    (RESULTS_DIR / "public_retrieval_report.md").write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
