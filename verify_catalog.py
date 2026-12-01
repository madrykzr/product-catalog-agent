"""Checks on CatalogService and the catalog data, run BEFORE building on them.

Think of it like KYC on a new customer: do not trust the form, verify it.

Run:  python verify_catalog.py
Only reads the kit. Changes nothing on disk. No API key and no internet needed.
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "product-catalog-kit"))

from catalog import CatalogService  # noqa: E402

svc = CatalogService()
rows = svc.all_products()


def title(text: str) -> None:
    print(f"\n=== {text} ===")


def ids(result):
    return [r["id"] for r in result]


title("0. Size of the catalog")
print("products:", len(rows), "| category strings:", len(svc.list_categories()))

title("1. Does the category filter work?")
hits = svc.search("cable", category="Plumbing", limit=5)
print('search("cable", category="Plumbing") returned:')
for r in hits:
    print(f'   {r["id"]}  {r["name"]:<28} category = {r["category"]}')
wrong = [r for r in hits if r["category"] != "Plumbing"]
print(f"rows outside Plumbing: {len(wrong)} of {len(hits)}")
print("same result with no filter:", ids(hits) == ids(svc.search("cable", limit=5)))

title("2. Legacy paging past the end")
total = len(svc.search("cable", limit=100))
legacy = CatalogService(page_mode="legacy")
print("total matches for 'cable':", total)
print("strict, offset=500 :", ids(svc.search("cable", limit=5, offset=500)))
print("legacy, offset=500 :", ids(legacy.search("cable", limit=5, offset=500)))
offset, pages = 0, 0
while pages < 50:  # safety stop, a real loop has no stop
    if not legacy.search("cable", limit=5, offset=offset):
        break
    offset += 5
    pages += 1
print(f"'read until empty' loop in legacy mode: {pages} pages "
      f"({'never ends, stopped by safety limit' if pages == 50 else 'ended'})")

title("3a. Category spelling")
for cat in ("Electrical", "Electricals"):
    print(f"{cat!r}:", [r["id"] for r in rows if r["category"] == cat])

title("3b. Product codes")
by_code = defaultdict(list)
for r in rows:
    by_code[r["code"].strip().lower()].append((r["id"], r["code"]))
print("same code ignoring case:", [v for v in by_code.values() if len(v) > 1])
print("spaces around code     :",
      [(r["id"], r["code"]) for r in rows if r["code"] != r["code"].strip()])
print("lowercase code         :",
      [(r["id"], r["code"]) for r in rows if r["code"] == r["code"].lower()
       and any(c.isalpha() for c in r["code"])])
print("code looks like a name :",
      [(r["id"], r["code"], r["name"]) for r in rows if r["code"].count(" ") >= 2])

title("3c. Ids, prices, stock")
print("ids not like P-xxxx:", [r["id"] for r in rows if not r["id"].startswith("P-")])
print("price is null      :", [(r["id"], r["name"]) for r in rows if r["price"] is None])
print("stock is null      :", [(r["id"], r["name"]) for r in rows if r["stock"] is None])
print("stock is zero      :", [(r["id"], r["name"]) for r in rows if r["stock"] == 0])

title("4. Rows too big for a 2,000 character tool result")
sizes = sorted(((len(json.dumps(r, ensure_ascii=False)), r["id"]) for r in rows),
               reverse=True)
for size, pid in sizes[:3]:
    print(f"   {pid}: {size} characters", "<-- OVER 2,000" if size > 2000 else "")

title("5. Eval target with no price")
print({k: svc.get_product("P-0053")[k] for k in ("id", "name", "price", "stock")})

title("NEW 1. Two codes that look the same, one typed with long dashes")
for pid in ("P-0023", "P-0024"):
    p = svc.get_product(pid)
    odd = [hex(ord(c)) for c in p["code"] if ord(c) > 127]
    print(f'   {pid} {p["name"]:<17} code={p["code"]}  non ASCII: {odd or "none"}')
a = svc.get_product("P-0023")["code"]
b = svc.get_product("P-0024")["code"]
print("exactly equal?", a == b, "| equal after fixing the dashes?",
      a == b.replace("\u2013", "-"))
print('user types "MCB-63A-C", search() top 2:',
      [(x["id"], x["name"]) for x in svc.search("MCB-63A-C", limit=2)])

title("NEW 2. Full stops stick to words, so words at sentence end are lost")
print("P-0051 description:", svc.get_product("P-0051")["description"])
print('search("vents")  ->', ids(svc.search("vents")))
print('search("vents.") ->', ids(svc.search("vents.")))

title("NEW 3. Returned rows are the live records, not copies")
scratch = CatalogService()  # separate copy, so nothing else is affected
row = scratch.get_product("P-0001")
before = row["price"]
row["price"] = 0.01
print(f"price was {before}, caller changed its copy, service now says",
      scratch.get_product("P-0001")["price"])

title("NEW 4. search_async is not really async")
seen = []
original = svc.search


def spy(*args, **kwargs):
    seen.append(threading.current_thread().name)
    return original(*args, **kwargs)


svc.search = spy
asyncio.run(svc.search_async("cable"))
svc.search = original
print("search_async ran the search on thread:", seen[0],
      "(the event loop thread, so it blocks everything else)")

title("NEW 5. Negative offset returns rows from the end")
print("offset=0  :", ids(svc.search("cable", limit=3)))
print("offset=-5 :", ids(svc.search("cable", limit=3, offset=-5)),
      "(rows from near the end, no error raised)")

title("NEW 6. Same product listed twice, name and code mixed up")
for pid in ("P-0042", "P-0043"):
    p = svc.get_product(pid)
    print(f'   {pid} name={p["name"]!r} code={p["code"]!r} '
          f'price={p["price"]} stock={p["stock"]}')

title("NEW 7. Two different products with the same name")
for pid in ("P-0017", "P-0018"):
    p = svc.get_product(pid)
    print(f'   {pid} {p["name"]!r} price={p["price"]} | {p["description"]}')

title("NEW 8. P-0055 name and code are swapped, so 'wd40' finds nothing")
p = svc.get_product("P-0055")
print(f'   name={p["name"]!r} code={p["code"]!r}')
print('   search("wd40") ->', ids(svc.search("wd40")))

title("Baseline: CatalogService keyword ranking on the 20 eval queries")
cases = json.loads((ROOT / "product-catalog-kit" / "eval" / "queries.json")
                   .read_text(encoding="utf-8"))
failed = []
for c in cases:
    top = svc.search(c["query"], limit=1)
    got = top[0]["id"] if top else None
    if got != c["expected_id"]:
        failed.append((c["query"], c["expected_id"], got))
print(f"top 1 correct: {len(cases) - len(failed)}/{len(cases)}")
for q, want, got in failed:
    print(f"   FAIL {q!r}: wanted {want}, got {got}")
