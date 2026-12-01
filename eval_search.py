"""Run the search_products TOOL on the 20 eval queries, before and after tuning.

    python eval_search.py                 real run, writes eval_results.md
    python eval_search.py --replay        reuse saved meaning scores (no model)
    python eval_search.py --keyword-only  half the engine, writes docs/ only

The one tuning change: BEFORE_TUNING vs AFTER_TUNING in agent/services/search.py.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from agent.services.catalog_access import KIT_DIR, CatalogService
from agent.services.search import (AFTER_TUNING, BEFORE_TUNING, HybridSearch,
                                   SentenceTransformerEmbedder)
from agent.tools import MAX_CHARS, make_tools

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
CACHE = DOCS / "semantic_scores.json"
CASES = json.loads((KIT_DIR / "eval" / "queries.json").read_text(encoding="utf-8"))


class ReplaySearch(HybridSearch):
    """Uses meaning scores saved by an earlier real run."""

    def semantic_scores(self, query):
        return self.saved[query]


async def run(search: HybridSearch) -> list[dict]:
    search_tool = make_tools(search)[0]
    rows = []
    for number, case in enumerate(CASES):
        out = await search_tool.ainvoke({
            "name": "search_products", "args": {"query": case["query"]},
            "id": f"eval-{number}", "type": "tool_call",
        })
        content = out.update["messages"][0].content
        data = json.loads(content)
        if data["status"] == "selected":
            shown = [data["product"]["id"]]
        elif data["status"] == "needs_clarification":
            shown = [r["id"] for r in data["results"]]
        else:
            shown = []
        got = shown[0] if shown else None
        hits = search.rank(case["query"])
        ids = [h.product["id"] for h in hits]
        rows.append({
            **case, "got": got, "status": data["status"], "chars": len(content),
            "shown": case["expected_id"] in shown,
            "rank": ids.index(case["expected_id"]) + 1 if case["expected_id"] in ids else None,
            "score": hits[0].score if hits else 0.0,
            "gap": round(hits[0].score - hits[1].score, 3) if len(hits) > 1 else None,
        })
    return rows


def summary(rows: list[dict]) -> dict:
    auto = [r for r in rows if r["status"] == "selected"]
    return {
        "top1": sum(r["got"] == r["expected_id"] for r in rows),
        "top5": sum(r["rank"] is not None and r["rank"] <= 5 for r in rows),
        "shown": sum(r["shown"] for r in rows),
        "auto": len(auto),
        "wrong_auto": [r for r in auto if r["got"] != r["expected_id"]],
        "failed": [r for r in rows if r["got"] != r["expected_id"]],
    }


def baseline() -> list[tuple[str, str, str | None]]:
    service = CatalogService()
    failed = []
    for case in CASES:
        top = service.search(case["query"], limit=1)
        got = top[0]["id"] if top else None
        if got != case["expected_id"]:
            failed.append((case["query"], case["expected_id"], got))
    return failed


def report(mode: str, before_rows, after_rows) -> str:
    n = len(CASES)
    base = baseline()
    b, a = summary(before_rows), summary(after_rows)
    out = [
        "# Eval results",
        "",
        f"Mode: **{mode}**. Run on {datetime.now():%d %b %Y %H:%M}.",
        "",
        "One tuning change: semantic / keyword weight from "
        f"{BEFORE_TUNING.semantic} / {BEFORE_TUNING.keyword} to "
        f"{AFTER_TUNING.semantic} / {AFTER_TUNING.keyword}. "
        "Nothing else differs between these two runs.",
        "",
        "A safety rule was added after the first real run (docs/eval_first_run.md): "
        "always ask when two or more products match the typed code or name exactly. "
        "It applies to both runs below.",
        "",
        "Also added after review: the tool lists a choice only if it scores at least half "
        "of the best one, and says so plainly when no typed word matches. These change "
        "what is shown, not which product comes first.",
        "",
        "\"Wanted item shown\" means the expected product was selected or was in the "
        "list of choices shown to the user.",
        "",
        "| Run | Top 1 | In top 5 | Wanted item shown | Auto selected | Wrong auto selects |",
        "|---|---|---|---|---|---|",
        f"| CatalogService baseline | {n - len(base)}/{n} | n/a | n/a | n/a | n/a |",
        f"| Before tuning | {b['top1']}/{n} | {b['top5']}/{n} | {b['shown']}/{n} | {b['auto']} | {len(b['wrong_auto'])} |",
        f"| After tuning | {a['top1']}/{n} | {a['top5']}/{n} | {a['shown']}/{n} | {a['auto']} | {len(a['wrong_auto'])} |",
        "",
    ]
    for title, failed in (("Baseline", base),
                          ("Before tuning", [(r["query"], r["expected_id"], r["got"]) for r in b["failed"]]),
                          ("After tuning", [(r["query"], r["expected_id"], r["got"]) for r in a["failed"]])):
        out += [f"## Failing queries: {title}", ""]
        out += [f"* `{q}` (wanted {want}, got {got or 'nothing'})" for q, want, got in failed] or ["None."]
        out += [""]
    out += ["## Every query after tuning", "",
            "| Query | Wanted | Got | Status | Top score | Gap to second |",
            "|---|---|---|---|---|---|"]
    out += [f"| {r['query']} | {r['expected_id']} | {r['got'] or 'nothing'} | {r['status']} "
            f"| {r['score']:.3f} | {'n/a' if r['gap'] is None else r['gap']} |" for r in after_rows]
    longest = max(r["chars"] for r in before_rows + after_rows)
    out += ["", f"Longest search_products result: {longest} characters (limit {MAX_CHARS}).", ""]
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--keyword-only", action="store_true")
    group.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    DOCS.mkdir(exist_ok=True)

    if args.keyword_only:
        search = HybridSearch(embedder=None)
        mode, target = "KEYWORD HALF ONLY (no embeddings)", DOCS / "eval_keyword_only.md"
    elif args.replay:
        search = ReplaySearch(embedder=None)
        search.saved = json.loads(CACHE.read_text(encoding="utf-8"))
        mode, target = "hybrid, replaying saved embedding scores", ROOT / "eval_results.md"
    else:
        search = HybridSearch(embedder=SentenceTransformerEmbedder())
        saved = {c["query"]: search.semantic_scores(c["query"]) for c in CASES}
        CACHE.write_text(json.dumps(saved), encoding="utf-8")
        mode, target = "hybrid (all-MiniLM-L6-v2 plus keyword)", ROOT / "eval_results.md"

    before = asyncio.run(run(search.with_weights(
        semantic=BEFORE_TUNING.semantic, keyword=BEFORE_TUNING.keyword)))
    after = asyncio.run(run(search.with_weights(
        semantic=AFTER_TUNING.semantic, keyword=AFTER_TUNING.keyword)))
    text = report(mode, before, after)
    target.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved to {target}")


if __name__ == "__main__":
    main()
