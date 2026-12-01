"""The four tools.

A tool is a counter service the model can request. The model fills in the form,
our code checks it and does the work. The model never touches state directly.

Every result is a small dict (or a LangGraph Command that also updates state)
and always fits in 2,000 characters.
"""

from __future__ import annotations

import asyncio
import json
import re
from decimal import Decimal
from typing import Annotated, Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command
from pydantic import BaseModel, Field

from .services.catalog_access import ProductNotFound
from .services.search import HybridSearch, Hit, has_product_id
from .state import replace_shortlist

MAX_CHARS = 2000
MAX_QUANTITY = 100_000
TOP_N = 5


def size(payload: dict) -> int:
    return len(json.dumps(payload, ensure_ascii=False))


def money(value: float | Decimal | None, currency: str = "MYR") -> str:
    if value is None:
        return "price not available"
    return f"{currency} {Decimal(str(value)):.2f}"


def _command(tool_name: str, tool_call_id: str, payload: dict, **updates) -> Command:
    """Reply to the model AND update state in one step."""
    message = ToolMessage(
        content=json.dumps(payload, ensure_ascii=False),
        name=tool_name,
        tool_call_id=tool_call_id,
    )
    return Command(update={"messages": [message], **updates})


# ------------------------------------------------------------- long text

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_WARNING = re.compile(r"\b(do not|must|requires?|void|warning|discontinued|not suitable)\b", re.I)


def trim_description(text: str, budget: int) -> tuple[str, bool]:
    """Shorten a long description without losing what matters.

    1. Remove sentences that are repeated (P-0061 repeats half of itself).
    2. If still too long, keep the first sentence and every warning sentence,
       then add the others in order while there is room.
    """
    sentences = list(dict.fromkeys(_SENTENCE.split(text.strip())))
    joined = " ".join(sentences)
    if len(joined) <= budget:
        return joined, len(joined) < len(text.strip())

    keep: set[int] = set()
    used = 0
    priority = [0] + [i for i, s in enumerate(sentences) if _WARNING.search(s)]
    for i in [*priority, *range(len(sentences))]:
        if i not in keep and used + len(sentences[i]) + 1 <= budget:
            keep.add(i)
            used += len(sentences[i]) + 1
    if not keep:
        return text[:budget], True
    return " ".join(sentences[i] for i in sorted(keep)), True


def product_card(product: dict) -> dict:
    card = {
        key: product.get(key)
        for key in ("id", "name", "code", "category", "price", "currency", "uom", "stock")
    }
    if card["price"] is None:
        card["price_note"] = "Price not available for this product."
    if card["stock"] is None:
        card["stock_note"] = "Stock level not recorded."
    description = product.get("description") or ""
    budget = MAX_CHARS - size(card) - 150
    card["description"], shortened = trim_description(description, budget)
    if shortened:
        card["description_shortened"] = True
    while size(card) > MAX_CHARS - 40 and card["description"]:   # safety net
        card["description"] = card["description"][:-50]
    return card


# ------------------------------------------------------------- search wording

def _choice_line(number: int, hit: Hit) -> str:
    p = hit.product
    hint = _SENTENCE.split(p["description"])[0][:80]
    return (f'{number}. {p["name"][:60]} [{p["id"]}], code {p["code"][:30]}, '
            f'{money(p["price"], p["currency"])}. {hint}')


def clarification_question(hits: list[Hit], meaning_only: bool = False) -> str:
    """The TOOL owns this wording. The agent shows it as it is."""
    top = hits[:TOP_N]
    if meaning_only:
        head = ("No product name or code matches your words. "
                + ("This is the closest by meaning. Is it what you need?" if len(top) == 1
                   else "These are the closest by meaning. Is one of them what you need?"))
    elif len(top) == 1:
        head = "I found one possible match but I am not sure. Is this the one you mean?"
    else:
        head = "I found a few possible matches. Which one do you mean?"
    lines = [_choice_line(n, h) for n, h in enumerate(top, 1)]
    return "\n".join([head, *lines, "Reply with the number or the id."])


class ShortlistLine(BaseModel):
    product_id: str = Field(description="Id returned by search_products, e.g. P-0001")
    quantity: float = Field(
        description="Number to add now, exactly as the user said it. Not the new total."
    )


def make_tools(search: HybridSearch) -> list:
    """Build the four tools around one shared search engine."""
    catalog = search.catalog

    @tool
    async def search_products(
        query: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command | dict[str, Any]:
        """Search the catalog by product name, description or code.

        Always use this before adding a product. Returns status "selected",
        "needs_clarification" or "no_results".

        Args:
            query: what the user is looking for, in their own words.
        """
        if not query or not query.strip():
            return {"status": "error", "error": "empty_query",
                    "message": "Tell me a product name or code to search for."}

        if has_product_id(query):
            return _command("search_products", tool_call_id, {
                "status": "no_results",
                "message": ("Search works on product names and codes, not ids. "
                            "Tell me the name or code. For an id you already have, "
                            "I can show its details."),
            })

        # Genuinely async: the embedding maths runs on a worker thread, so the
        # event loop stays free. (CatalogService.search_async does not do this.)
        hits = await asyncio.to_thread(search.rank, query.strip()[:200])

        if not hits:
            categories = ", ".join(catalog.categories())
            return _command("search_products", tool_call_id, {
                "status": "no_results",
                "message": (f"I could not find a product matching '{query[:80]}'. "
                            "Try a product name, a code such as FST-HB-M12X50, "
                            f"or browse by category: {categories}."),
            })

        if search.is_confident(hits):
            card = product_card(hits[0].product)
            card.pop("description", None)
            card.pop("description_shortened", None)
            return _command(
                "search_products", tool_call_id,
                {"status": "selected", "confidence": hits[0].confidence, "product": card},
                selected_product=card,
                seen_product_ids=[card["id"]],
            )

        top = search.choices(hits)[:TOP_N]
        return _command(
            "search_products", tool_call_id,
            {
                "status": "needs_clarification",
                "question": clarification_question(top, search.meaning_only(hits)),
                "results": [{"id": h.product["id"], "score": round(h.score, 2),
                             "confidence": h.confidence} for h in top],
            },
            selected_product=None,
            seen_product_ids=[h.product["id"] for h in top],
        )

    @tool
    def get_product_details(
        product_id: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command | dict[str, Any]:
        """Get price, stock and description for one product id.

        Args:
            product_id: an id such as P-0001, taken from search results.
        """
        try:
            product = catalog.get(product_id)
        except ProductNotFound:
            return {"status": "error", "error": "product_not_found",
                    "message": f"No product has the id '{product_id[:40]}'. "
                               "Search by name or code to find the right one."}
        card = product_card(product)
        selected = {k: v for k, v in card.items()
                    if k not in ("description", "description_shortened")}
        return _command("get_product_details", tool_call_id,
                        {"status": "ok", "product": card},
                        selected_product=selected)

    @tool
    def add_to_shortlist(
        items: list[ShortlistLine],
        state: Annotated[dict, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        replace_existing: bool = False,
    ) -> Command | dict[str, Any]:
        """Add one or MANY products to the shortlist in a single call.

        Quantities are ADDED to what is already on the list. Send only the new lines
        the latest request asks for. Never repeat earlier lines or send totals.
        If any line is invalid, nothing is added.

        Args:
            items: list of {product_id, quantity}. Ids must come from search_products.
            replace_existing: true only if the user asks to clear, restart or correct
                the list. Then items is the whole new list.
        """
        if not items and not replace_existing:
            return {"status": "error", "error": "no_items", "message": "No items given."}
        if len(items) > 20:
            return {"status": "error", "error": "too_many_items",
                    "message": "Add at most 20 lines at a time."}

        seen = set(state.get("seen_product_ids") or [])
        current = [] if replace_existing else (state.get("shortlist") or [])
        in_list = {line["id"]: line["quantity"] for line in current}
        new_lines, problems, warnings = [], [], []

        for item in items:
            pid = item.product_id.strip().upper()[:40]
            qty = item.quantity
            try:
                product = catalog.get(pid)
            except ProductNotFound:
                problems.append({"id": pid, "error": "product_not_found",
                                 "message": "No product has this id."})
                continue
            if pid not in seen:                       # the invented id guard
                problems.append({"id": pid, "error": "id_not_from_search",
                                 "message": "This id was not returned by search_products "
                                            "in this conversation. Search first."})
                continue
            if not (qty > 0 and qty <= MAX_QUANTITY and float(qty).is_integer()):
                problems.append({"id": pid, "error": "invalid_quantity",
                                 "message": f"Quantity must be a whole number from 1 to "
                                            f"{MAX_QUANTITY}. Got {qty:g}."})
                continue

            qty = int(qty)
            new_lines.append({
                "id": product["id"], "name": product["name"], "quantity": qty,
                "unit_price": product["price"], "currency": product["currency"],
                "uom": product["uom"],
            })
            in_list[pid] = in_list.get(pid, 0) + qty
            if product["stock"] is None:
                warnings.append(f"{pid}: stock level is not recorded.")
            elif in_list[pid] > product["stock"]:
                warnings.append(f"{pid}: shortlist now has {in_list[pid]} but stock is "
                                f"{product['stock']}.")
            if product["price"] is None:
                warnings.append(f"{pid}: no price yet, it is left out of the total.")

        if problems:
            return {"status": "error", "message": "Nothing was added.",
                    "problems": problems[:6]}

        update = replace_shortlist(new_lines) if replace_existing else new_lines
        payload = {
            "status": "ok",
            "added": [{"id": x["id"], "quantity_added": x["quantity"],
                       "quantity_now": in_list[x["id"]]} for x in new_lines],
        }
        if replace_existing:
            payload["list_was_cleared"] = True
        if warnings:
            payload["warnings"] = list(dict.fromkeys(warnings))[:6]
        while size(payload) > MAX_CHARS:
            payload["added"].pop()
            payload["more_lines_not_shown"] = True
        return _command("add_to_shortlist", tool_call_id, payload, shortlist=update)

    @tool
    def get_shortlist(state: Annotated[dict, InjectedState]) -> dict[str, Any]:
        """Show the shortlist with quantities and the running total."""
        lines = state.get("shortlist") or []
        if not lines:
            return {"status": "empty", "message": "Your shortlist is empty."}

        total, unpriced, rows = Decimal("0"), [], []
        for line in lines:
            row = {"id": line["id"], "name": line["name"][:50],
                   "qty": line["quantity"], "uom": line["uom"]}
            if line["unit_price"] is None:
                unpriced.append(line["id"])
                row["line_total"] = "price not available"
            else:
                amount = Decimal(str(line["unit_price"])) * line["quantity"]
                total += amount
                row["unit_price"] = money(line["unit_price"])
                row["line_total"] = money(amount)
            rows.append(row)

        payload = {"status": "ok", "running_total": money(total),
                   "number_of_lines": len(rows), "lines": rows}
        if unpriced:
            payload["total_excludes_unpriced"] = unpriced[:10]
        while size(payload) > MAX_CHARS - 30:          # total still covers all lines
            payload["lines"].pop()
            payload["lines_not_shown"] = payload["number_of_lines"] - len(payload["lines"])
        return payload

    return [search_products, get_product_details, add_to_shortlist, get_shortlist]
