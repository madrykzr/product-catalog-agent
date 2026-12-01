# Product Catalog Research Agent: Write Up

Adry (Muhammad Adry Bin Kamarul Zamli)

## a. How the scoring works

As in credit scoring, weighted signals add up to one score, and only a clear score is approved without asking.

**Score = 0.65 × meaning + 0.35 × keyword + bonuses**

* **Meaning** (0 to 1): closeness to the name, category and description, from a small model on my PC. It gets more weight because most baseline failures use different words from the catalog.
* **Keyword** (0 to 1): typed words found in the name or code, after cleaning, so "18 watt" matches "18W".
* **Bonuses:** 0.50 for a whole code, 0.35 for a whole name (a code identifies better, like an account number against a customer name), and 0.10 when both methods find the product.
* A product below both floors (meaning 0.30, keyword 0.34) is not a match.

**Auto select** needs a score of at least 0.70 and a lead of at least 0.15. It is refused when two or more products match the code or name exactly. Otherwise the tool shows up to 5 choices, each scoring at least half of the best, with its own question, which a middleware step passes on word for word without calling the model. If no typed word matches, the question says the choices are only close in meaning. With no match, it says so and suggests categories.

With no matching word a score cannot pass 0.65, so meaning alone never auto selects. The lead matters because similar items both score high: the two PG16 glands score 1.28 and 1.27. Both show confidence 1.0 because that number is capped, yet the agent asks.

**Trade off:** the agent asks often. On the 20 test queries it auto selected 8, asked on 11 and found nothing on 1. A question costs seconds; a wrong item costs a wrong order. Low floors keep correct answers but let weak ones through: "chainsaw", which we do not sell, offers a circular saw as close in meaning.

**When auto select goes wrong:**

* The user types the code of the standard item but wants the heavy duty one.
* We do not sell the size asked for and one similar product exists. "steel toe boots size 10" scored 0.690 against size 7, just 0.01 below the line.
* The data is confusing: my first run picked P-0042, named TORQMAX, over P-0043, coded TORQMAX.
* I set the numbers by judgement and tested few queries, so they are not proven.

## b. What I checked in CatalogService

`verify_catalog.py` calls the service and prints what really comes back (saved in `docs/verify_output.txt`). I also read the source and raw data.

**Service problems**

1. The category filter does nothing: "cable" in Plumbing returned 5 rows, none from Plumbing.
2. In legacy page mode, an offset past the end repeats the last page, so reading until empty never ends.
3. Full stops stick to words: "vents" finds nothing, "vents." finds the goggles.
4. Returned rows are live records. Changing a returned price changed the price in the service.
5. `search_async` is not really async: the search runs on the event loop thread and blocks it while it runs.
6. A negative offset returns rows from near the end with no error.

**Data problems:** two spellings of "Electrical"; codes that differ only by letter case or dash type, or end in a space; P-0055 with name and code swapped, so "wd40" finds nothing; TORQMAX on two products; two products sharing a name; ids in two formats; empty prices and stock; and P-0061 at about 3,800 characters.

**What I did:** I left the kit unedited. My code copies rows, merges the spellings, cleans dashes and spaces, ranks results itself and runs search on a separate thread.

**The 2,000 character limit:** about half of the P-0061 description is repeated sentences, so I remove those first, which loses nothing. I keep the first sentence and every warning, because safe use matters most, then add others while there is room. Delivery lead time and spare parts are dropped and the result is marked as shortened, so the agent cannot answer a delivery question for this item.

## c. Eval results

Top 1 is the first product returned, whether selected or listed. Before is 0.50 meaning and 0.50 keyword; after is 0.65 and 0.35.

| Run | Top 1 | First run: auto, wrong auto | With safety rule: auto, wrong auto |
|---|---|---|---|
| CatalogService baseline | 10/20 | n/a | n/a |
| Before tuning | 17/20 | 10, 1 | 9, 0 |
| After tuning | 17/20 | 9, 1 | 8, 0 |

**Baseline fails:** armoured cable 6mm, TORQMAX, wd40, elcb, hard hat with vents, rust loosener can, disposable hand protection, fluorescent worker jacket, spike arrestor for switchboard, dynabolt.

**Fail before and after tuning** (the same three, with the same wrong answers):

* **TORQMAX:** got P-0042, wanted P-0043 (score 1.189 against 0.851).
* **rust loosener can:** got P-0005. The wanted P-0055 was below both floors (meaning 0.188, keyword 0).
* **dynabolt:** nothing returned. The model does not connect this trade name (meaning 0.107).

**Against the baseline:** better, 17 against 10, and no query it passed now fails. Of my 17, only 8 were auto selected; for the other 9 the user still had to choose.

**Did the one change help:** no. I chose it before any real result. Only "wd40" changed, from a correct auto select (0.762) to a question (0.691). Meaning weights from 0.4 to 0.8 all gave 17/20, so I kept my planned value.

**Added after seeing results**, apart from the tuning change and with top 1 unchanged: the exact match rule (because of TORQMAX), the half score cut and the plain wording. The wanted item is still shown to the user in 18/20. First results: `docs/eval_first_run.md`.

## d. What stops an invented product id

There is a check in code, not only in the prompt.

* Only `search_products` adds ids to an approved list in agent state. `add_to_shortlist` rejects any other id, even a real one.
* Search refuses text containing a product id. My keyword only test missed that the real model let "P-0018" approve itself by meaning; now no id search approves anything. An id is accepted only if an earlier search returned it.
* If one line in a batch fails, nothing is added.

**What it does not stop**

* An id from search is not proof of what the user wants. The model could run another search, or pick the wrong choice, and add it.
* Nothing checks lines or quantities against the words of the user. In my first live demo the model resent earlier lines (18 bolts instead of 8) and added an item the user had only picked. Clearer instructions fixed both in three repeat runs, but no code prevents it.
* The approved list is held in memory only.

## e. One thing I would improve with more time

A separate test set from real user wording, with items we do not sell and longer conversations. My text cleaning ("6.0mm" to "6mm", "watt" to "w") was written with these 20 queries in view, so 17/20 partly fits them. A separate set would let me set the weights and the 0.70 line from evidence and count wrong auto selects, which matter more to me than top 1.
