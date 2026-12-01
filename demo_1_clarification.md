# Demo 1: ambiguous search, clarification, selection

Real run on 01 Dec 2026 23:44 with gemini-3.5-flash-lite. User lines are scripted, the rest is the live output.

**You:** I need a cable gland PG16

```
  [tool call]   search_products({"query": "cable gland PG16"})
  [tool result] {"status": "needs_clarification", "question": "I found a few possible matches. Which one do you mean?\n1. Cable Gland PG16 [P-0018], code CBL-GLD-PG16-BR, MYR 1.55. Brass cable gland, PG16 thread, nickel plated, IP68.\n2. Cable Gland PG16 [P-0017], code CBL-GLD-PG16, MYR 1.30. Nylon cable gland, PG16 thread, IP68 when correctly torqued.\nReply with the number or the id.", "results": [{"id": "P-0018", "score": 1.28, "confidence": 1.0}, {"id": "P-0017", "score": 1.27, "confidence": 1.0}]}
Agent: I found a few possible matches. Which one do you mean?
1. Cable Gland PG16 [P-0018], code CBL-GLD-PG16-BR, MYR 1.55. Brass cable gland, PG16 thread, nickel plated, IP68.
2. Cable Gland PG16 [P-0017], code CBL-GLD-PG16, MYR 1.30. Nylon cable gland, PG16 thread, IP68 when correctly torqued.
Reply with the number or the id.
```

**You:** The brass one please

```
  [tool call]   get_product_details({"product_id": "P-0018"})
  [tool result] {"status": "ok", "product": {"id": "P-0018", "name": "Cable Gland PG16", "code": "CBL-GLD-PG16-BR", "category": "Cables & Wiring", "price": 1.55, "currency": "MYR", "uom": "PCS", "stock": 350, "description": "Brass cable gland, PG16 thread, nickel plated, IP68."}}
Agent: Cable Gland PG16 (Brass) [P-0018]
Price: MYR 1.55 per PCS
Stock: 350 PCS available
Description: Brass cable gland, PG16 thread, nickel plated, IP68.
```


## State at the end

```json
{
  "selected_product": "P-0018",
  "shortlist": []
}
```
