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
            src, quote = e.get("source"), e.get("quote", "")
            if src not in chunk_texts:
                errors.append(f"{qid}: unknown source '{src}'")
            elif len(quote.split()) < 3:
                errors.append(f"{qid}: quote '{quote}' is too short to be unambiguous (use 3+ words)")
            elif not any(norm(quote) in norm(t) for t in chunk_texts[src]):
                errors.append(f"{qid}: quote not found inside a single chunk of {src}: '{quote}'")
    return errors


def evidence_ranks(results: list[dict], evidence: list[dict]) -> list[int | None]:
    """For each evidence item, the 1-based rank of the first returned chunk containing it."""
    ranks: list[int | None] = []
    for e in evidence:
        rank = None
        for i, chunk in enumerate(results, start=1):
            if chunk["source"] == e["source"] and norm(e["quote"]) in norm(chunk["text"]):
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
    out += metrics_table(groups)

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

    changed = [(r, reciprocal_rank(r["ranks"]["vector"]), reciprocal_rank(r["ranks"]["rerank"])) for r in answerable]
    better = [r["id"] for r, v, k in changed if k > v]
    worse = [r["id"] for r, v, k in changed if k < v]
    out += ["", "## Rerank vs vector order", "",
            f"- Rerank moved the first evidence up for {len(better)} question(s): {', '.join(better) or '-'}",
            f"- Rerank moved it down for {len(worse)} question(s): {', '.join(worse) or '-'}", ""]
    return "\n".join(out)


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="validate questions.json and exit")
    parser.add_argument("--rebuild", action="store_true", help="rebuild the public Chroma store first")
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
