"""Run the three demo conversations for real and save the transcripts.

The user lines are scripted. Everything else (tool calls, results, answers)
is whatever Gemini and the tools actually did in this run.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

from agent.agent import DEFAULT_MODEL, build_agent
from agent.services.search import HybridSearch, SentenceTransformerEmbedder
from main import turn

ROOT = Path(__file__).resolve().parent
PAUSE_SECONDS = 8  # be gentle with the free tier limits

DEMOS = [
    ("demo_1_clarification.md", "Demo 1: ambiguous search, clarification, selection",
     ["I need a cable gland PG16", "The brass one please"]),
    ("demo_2_shortlist.md", "Demo 2: state across turns, quantities merged, batch add",
     ["Add 5 of FST-HB-M12X50",
      "Also add 2 of LMP-LED-18W",
      "Add 3 more of FST-HB-M12X50 and 4 of HT-TAPE-5M",
      "Show my shortlist"]),
    ("demo_3_error.md", "Demo 3: errors handled gracefully",
     ["Show me the details for product id P-9999",
      "Add -3 of FST-HB-M12X50",
      "Show my shortlist"]),
]


def scrub(text: str) -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return text.replace(key, "***") if key else text


async def main() -> int:
    agent = build_agent(search=HybridSearch(embedder=SentenceTransformerEmbedder()))
    model = os.getenv("GEMINI_MODEL") or DEFAULT_MODEL
    failures = 0
    for filename, title, turns in DEMOS:
        config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        out = [f"# {title}", "",
               f"Real run on {datetime.now():%d %b %Y %H:%M} with {model}. "
               "User lines are scripted, the rest is the live output.", ""]
        state = {}
        for text in turns:
            out += [f"**You:** {text}", "", "```"]
            try:
                lines, state = await turn(agent, config, text)
                out += lines
            except Exception as error:
                failures += 1
                out += [f"RUN FAILED: {type(error).__name__}: {scrub(str(error))[:500]}", "```"]
                break
            out += ["```", ""]
            print(f"{filename}: done turn '{text}'")
            await asyncio.sleep(PAUSE_SECONDS)
        out += ["", "## State at the end", "", "```json",
                json.dumps({"selected_product": (state.get("selected_product") or {}).get("id"),
                            "shortlist": state.get("shortlist", [])},
                           indent=2, ensure_ascii=False), "```", ""]
        (ROOT / filename).write_text(scrub("\n".join(out)), encoding="utf-8")
        print(f"Saved {filename}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
