"""Agent state and reducers.

State is the customer file the agent keeps during one conversation.
A reducer is the rule for HOW a new entry is written into that file.
Without a rule, a new value simply overwrites the old one.
"""

from __future__ import annotations

from typing import Annotated, Any

from typing_extensions import NotRequired

from langchain.agents import AgentState

REPLACE = "replace"


def replace_shortlist(items: list[dict] | None = None) -> dict:
    """The signal that tells the reducer: clear the list, then use these items."""
    return {"type": REPLACE, "items": list(items or [])}


def add_shortlist_items(current: list[dict] | None, update: Any) -> list[dict]:
    """Merge by product id and add up quantities, like posting deposits.

    New id: append a line. Same id: add the quantity to the existing line.
    Replace signal: clear the list first.
    """
    if update is None:
        return list(current or [])
    if isinstance(update, dict) and update.get("type") == REPLACE:
        current, update = [], update.get("items", [])

    merged = {item["id"]: dict(item) for item in (current or [])}  # copies only
    for item in update:
        if item["id"] in merged:
            total = merged[item["id"]]["quantity"] + item["quantity"]
            merged[item["id"]] = {**merged[item["id"]], **item, "quantity": total}
        else:
            merged[item["id"]] = dict(item)
    return list(merged.values())


def add_seen_ids(current: list[str] | None, update: list[str] | None) -> list[str]:
    """Keep every product id that search has returned, without repeats."""
    return list(dict.fromkeys([*(current or []), *(update or [])]))


def keep_latest(current: Any, update: Any) -> Any:
    """Last write wins. Needed because two tools can run in the same step
    (batch requests), and LangGraph rejects two writes without a rule."""
    return update


class CatalogState(AgentState):
    # "messages" comes from AgentState
    selected_product: NotRequired[Annotated[dict | None, keep_latest]]
    shortlist: NotRequired[Annotated[list[dict], add_shortlist_items]]
    # The approved list used by the invented id guard
    seen_product_ids: NotRequired[Annotated[list[str], add_seen_ids]]
