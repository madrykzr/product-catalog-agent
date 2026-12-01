"""Offline tests. No API key, no internet, no embedding model.

A scripted fake model plays the part of Gemini, so we test OUR code:
reducer, tools, guard, middleware and size limit. Search runs keyword only.

Run:  python -m pytest -q
"""

import asyncio
import json
import sys
from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.agent import build_agent  # noqa: E402
from agent.services.search import HybridSearch  # noqa: E402
from agent.state import add_shortlist_items, replace_shortlist  # noqa: E402
from agent.tools import (MAX_CHARS, clarification_question, make_tools,  # noqa: E402
                         product_card)

SEARCH = HybridSearch(embedder=None)


class FakeModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, call_id):
    return {"name": name, "args": args, "id": call_id, "type": "tool_call"}


def says(text="", *calls):
    return AIMessage(content=text, tool_calls=list(calls))


def run(script, user_turns):
    """Play the turns and return the final state and the unused model replies."""
    replies = iter(script)
    agent = build_agent(model=FakeModel(messages=replies), search=SEARCH)
    config = {"configurable": {"thread_id": "t"}}

    async def go():
        state = None
        for text in user_turns:
            state = await agent.ainvoke({"messages": [HumanMessage(text)]}, config)
        return state

    return asyncio.run(go()), list(replies)


def tool_results(state, name):
    return [json.loads(m.content) for m in state["messages"]
            if isinstance(m, ToolMessage) and m.name == name]


# ---------------------------------------------------------------- reducer

def line(pid, qty):
    return {"id": pid, "quantity": qty}


def test_reducer_appends_and_sums_without_changing_the_old_list():
    old = add_shortlist_items([], [line("A", 2)])
    new = add_shortlist_items(old, [line("A", 3), line("B", 1), line("B", 4)])
    assert new == [line("A", 5), line("B", 5)]
    assert old == [line("A", 2)]


def test_reducer_replace_signal_clears_the_list():
    old = [line("A", 2)]
    assert add_shortlist_items(old, replace_shortlist([line("B", 1)])) == [line("B", 1)]
    assert add_shortlist_items(old, replace_shortlist()) == []


# ------------------------------------------------------------------ search

def test_exact_code_is_auto_selected():
    hits = SEARCH.rank("FST-HB-M12X50")
    assert hits[0].product["id"] == "P-0001" and SEARCH.is_confident(hits)


@pytest.mark.parametrize("query", ["cable gland pg16", "MCB-63A-C", "TORQMAX"])
def test_lookalike_products_are_not_auto_selected(query):
    hits = SEARCH.rank(query)
    assert len(hits) >= 2 and not SEARCH.is_confident(hits)


def test_nonsense_returns_nothing():
    assert SEARCH.rank("xyzzy unicorn") == []


def test_two_exact_matches_always_ask_even_when_one_is_far_ahead():
    # TORQMAX is the name of P-0042 and the code of P-0043. These are the
    # meaning scores from the real eval run, so no model is needed here.
    hits = SEARCH.rank("TORQMAX", semantic={"P-0042": 0.598, "P-0043": 0.055})
    assert [h.product["id"] for h in hits[:2]] == ["P-0042", "P-0043"]
    assert hits[0].score - hits[1].score >= SEARCH.weights.auto_margin
    assert not SEARCH.is_confident(hits)


# ------------------------------------------------------------- 2,000 limit

def test_every_product_card_fits_and_keeps_the_warning():
    for product in SEARCH.products:
        card = product_card(product)
        assert len(json.dumps(card, ensure_ascii=False)) <= MAX_CHARS, product["id"]
    valve = product_card(SEARCH.catalog.get("P-0061"))
    assert valve["description_shortened"]
    assert "Do not use as a throttling device" in valve["description"]


def test_catalog_is_not_changed_by_our_callers():
    row = SEARCH.catalog.get("P-0001")
    row["price"] = 0
    assert SEARCH.catalog.get("P-0001")["price"] == 1.85


def test_search_tool_is_async():
    search_tool = make_tools(SEARCH)[0]
    assert search_tool.coroutine is not None and search_tool.func is None


# ------------------------------------------------------------- whole agent

def test_state_across_turns_merges_quantities_and_totals():
    script = [
        says("", call("search_products", {"query": "FST-HB-M12X50"}, "1")),
        says("", call("add_to_shortlist", {"items": [{"product_id": "P-0001", "quantity": 5}]}, "2")),
        says("Added 5."),
        says("", call("add_to_shortlist", {"items": [{"product_id": "P-0001", "quantity": 3}]}, "3")),
        says("Added 3."),
        says("", call("get_shortlist", {}, "4")),
        says("Here it is."),
    ]
    state, unused = run(script, ["add 5", "add 3 more", "show list"])
    assert not unused
    assert state["shortlist"][0]["quantity"] == 8
    assert tool_results(state, "get_shortlist")[0]["running_total"] == "MYR 14.80"


def test_batch_add_two_searches_in_one_step():
    script = [
        says("", call("search_products", {"query": "FST-HB-M12X50"}, "1"),
             call("search_products", {"query": "LMP-LED-18W"}, "2")),
        says("", call("add_to_shortlist", {"items": [
            {"product_id": "P-0001", "quantity": 5},
            {"product_id": "P-0032", "quantity": 3}]}, "3")),
        says("Added both."),
    ]
    state, _ = run(script, ["add 5 of A and 3 of B"])
    assert {x["id"]: x["quantity"] for x in state["shortlist"]} == {"P-0001": 5, "P-0032": 3}


def test_invented_id_is_rejected():
    script = [
        says("", call("add_to_shortlist", {"items": [{"product_id": "P-0002", "quantity": 1}]}, "1")),
        says("I need to search first."),
    ]
    state, _ = run(script, ["add it"])
    result = tool_results(state, "add_to_shortlist")[0]
    assert result["problems"][0]["error"] == "id_not_from_search"
    assert not state.get("shortlist")


@pytest.mark.parametrize("quantity", [0, -3, 2.5, 10**9])
def test_invalid_quantity_adds_nothing_even_in_a_batch(quantity):
    script = [
        says("", call("search_products", {"query": "FST-HB-M12X50"}, "1")),
        says("", call("add_to_shortlist", {"items": [
            {"product_id": "P-0001", "quantity": 2},
            {"product_id": "P-0001", "quantity": quantity}]}, "2")),
        says("That quantity is not valid."),
    ]
    state, _ = run(script, ["add"])
    result = tool_results(state, "add_to_shortlist")[0]
    assert result["problems"][0]["error"] == "invalid_quantity"
    assert not state.get("shortlist")


def test_product_not_found():
    script = [says("", call("get_product_details", {"product_id": "P-9999"}, "1")),
              says("Not found.")]
    state, _ = run(script, ["details P-9999"])
    assert tool_results(state, "get_product_details")[0]["error"] == "product_not_found"


def test_clarification_uses_the_tools_question_and_skips_the_model():
    script = [
        says("", call("search_products", {"query": "cable gland pg16"}, "1")),
        says("", call("get_product_details", {"product_id": "P-0018"}, "2")),
        says("This is the brass one."),
    ]
    replies = iter(script)
    agent = build_agent(model=FakeModel(messages=replies), search=SEARCH)
    config = {"configurable": {"thread_id": "t"}}

    async def go():
        first = await agent.ainvoke({"messages": [HumanMessage("cable gland pg16")]}, config)
        second = await agent.ainvoke({"messages": [HumanMessage("the brass one")]}, config)
        return first, second

    first, second = asyncio.run(go())
    question = tool_results(first, "search_products")[0]["question"]
    assert first["messages"][-1].content == question      # word for word
    assert first.get("selected_product") is None
    assert second["selected_product"]["id"] == "P-0018"
    assert len(second["messages"][-1].content) > 0


def test_replace_existing_restarts_the_list():
    script = [
        says("", call("search_products", {"query": "FST-HB-M12X50"}, "1")),
        says("", call("add_to_shortlist", {"items": [{"product_id": "P-0001", "quantity": 5}]}, "2")),
        says("ok"),
        says("", call("add_to_shortlist", {"items": [], "replace_existing": True}, "3")),
        says("cleared"),
    ]
    state, _ = run(script, ["add", "clear my list"])
    assert state["shortlist"] == []


def test_all_tool_results_stay_under_the_limit_even_with_a_huge_list():
    search_tool, details, add, show = make_tools(SEARCH)
    everything = [{"id": p["id"], "name": p["name"], "quantity": 100000,
                   "unit_price": p["price"], "currency": "MYR", "uom": p["uom"]}
                  for p in SEARCH.products]
    shown = show.func(state={"shortlist": everything})
    assert len(json.dumps(shown, ensure_ascii=False)) <= MAX_CHARS
    assert shown["number_of_lines"] == 63 and shown["lines_not_shown"] > 0

    async def longest():
        sizes = []
        for p in SEARCH.products:
            for query in (p["name"], p["code"], p["name"].split()[0]):
                out = await search_tool.ainvoke({"name": "search_products",
                    "args": {"query": query}, "id": "x", "type": "tool_call"})
                sizes.append(len(out.update["messages"][0].content))
        return max(sizes)

    assert asyncio.run(longest()) <= MAX_CHARS


def test_unpriced_product_is_left_out_of_the_total():
    show = make_tools(SEARCH)[3]
    result = show.func(state={"shortlist": [
        {"id": "P-0001", "name": "Hex Bolt", "quantity": 2, "unit_price": 1.85,
         "currency": "MYR", "uom": "PCS"},
        {"id": "P-0053", "name": "Safety Boots", "quantity": 1, "unit_price": None,
         "currency": "MYR", "uom": "PRS"}]})
    assert result["running_total"] == "MYR 3.70"
    assert result["total_excludes_unpriced"] == ["P-0053"]


def test_a_made_up_id_cannot_be_approved_by_searching_for_it():
    assert SEARCH.rank("P-0001") == []


@pytest.mark.parametrize("query", ["P-0018", "p0018", "add P 0018", "0090012"])
def test_search_text_with_a_product_id_finds_nothing_even_if_meaning_matches(query):
    # The real model gave some ids a high enough meaning score to approve them.
    assert SEARCH.rank(query, semantic={"P-0018": 0.9, "0090012": 0.9}) == []


def search_result(query):
    search_tool = make_tools(SEARCH)[0]
    out = asyncio.run(search_tool.ainvoke({"name": "search_products",
        "args": {"query": query}, "id": "x", "type": "tool_call"}))
    return json.loads(out.update["messages"][0].content), out.update


def test_searching_an_id_says_why_instead_of_not_found():
    data, update = search_result("P-0018")
    assert data["status"] == "no_results"
    assert "names and codes" in data["message"]
    assert not update.get("seen_product_ids")


def test_choices_far_below_the_best_are_not_listed():
    # Like demo 1: the glands score about 1.28, the cables about 0.37.
    semantic = {"P-0018": 0.741, "P-0017": 0.717,
                "P-0013": 0.55, "P-0022": 0.55, "P-0016": 0.55}
    hits = SEARCH.rank("cable gland pg16", semantic=semantic)
    assert len(hits) > 2
    assert {h.product["id"] for h in SEARCH.choices(hits)} == {"P-0017", "P-0018"}


def test_a_match_by_meaning_only_is_not_called_a_possible_match():
    # Meaning score of the washer for "rust loosener can" in the real run.
    hits = SEARCH.rank("rust loosener can", semantic={"P-0005": 0.303})
    assert [h.product["id"] for h in hits] == ["P-0005"]
    assert SEARCH.meaning_only(hits)
    question = clarification_question(hits, meaning_only=True)
    assert question.startswith("No product name or code matches your words.")
    assert "possible match" not in question


def test_every_product_can_still_be_found_by_its_code():
    for product in SEARCH.products:
        assert SEARCH.rank(product["code"]), product["id"]
