# Product Catalog Research Agent

An agent that searches a hardware catalog of 63 products, asks which one you mean
when it is not sure, and keeps a shortlist with a running total.

Built with `create_agent` (langchain 1.0.4, langgraph 1.0.3), Gemini Flash, and
local `all-MiniLM-L6-v2` embeddings.

## Run it on Windows

You need Python 3.10 to 3.13.

1. Double click `setup_windows.bat` (creates `.venv` and installs packages).
2. Open `.env` and paste your key after `GEMINI_API_KEY=`. The file is git ignored.
3. Double click `run_all.bat`. It runs the tests, the kit checks, the eval and the
   three demos. The first run downloads the embedding model.
4. Double click `chat.bat` to chat yourself.

Same thing from PowerShell, inside this folder:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q          # offline, no key needed
.venv\Scripts\python verify_catalog.py     # offline
.venv\Scripts\python eval_search.py        # writes eval_results.md
.venv\Scripts\python run_demos.py          # needs the Gemini key
.venv\Scripts\python main.py               # chat
```

The default model is `gemini-3.5-flash-lite`, which was used to record the demos.
To use another Flash model add `GEMINI_MODEL=...` to `.env`.

## Results and demos

| File | What it shows |
|---|---|
| [WRITEUP.md](WRITEUP.md) | Write up |
| [eval_results.md](eval_results.md) | Eval on 20 queries, before and after tuning, with failing names |
| [docs/eval_first_run.md](docs/eval_first_run.md) | First eval run, before the exact match safety rule |
| [demo_1_clarification.md](demo_1_clarification.md) | Ambiguous search, question, selection |
| [demo_2_shortlist.md](demo_2_shortlist.md) | Several turns, merged quantities, batch add, total |
| [demo_3_error.md](demo_3_error.md) | Product not found and invalid quantity |

## What is where

| Path | What it does |
|---|---|
| `agent/state.py` | State and reducers |
| `agent/tools.py` | The four tools, invented id guard, 2,000 character limit |
| `agent/agent.py` | System prompt, middleware, `create_agent` |
| `agent/services/search.py` | Hybrid scoring, weights, confidence rule |
| `agent/services/catalog_access.py` | Safe wrapper around the kit (copies rows, merges category spelling) |
| `eval_search.py` | 20 query eval, before and after one tuning change |
| `run_demos.py` | Records the three demo transcripts from live runs |
| `verify_catalog.py` | Checks run on the kit before building on it |
| `tests/` | Offline tests with a scripted fake model |
| `product-catalog-kit/` | Starter kit, unchanged (commit a9a321d, copied without its git history) |

## Extra: batch operations

"Add 5 of FST-HB-M12X50 and 3 of LMP-LED-18W" becomes one `add_to_shortlist`
call with two lines. If one line is invalid, nothing is added.
