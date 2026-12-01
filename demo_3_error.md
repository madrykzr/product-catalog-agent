# Demo 3: errors handled gracefully

Real run on 01 Dec 2026 23:45 with gemini-3.5-flash-lite. User lines are scripted, the rest is the live output.

**You:** Show me the details for product id P-9999

```
  [tool call]   get_product_details({"product_id": "P-9999"})
  [tool result] {"status": "error", "error": "product_not_found", "message": "No product has the id 'P-9999'. Search by name or code to find the right one."}
Agent: No product has the id 'P-9999'. Search by name or code to find the right one.
```

**You:** Add -3 of FST-HB-M12X50

```
  [tool call]   search_products({"query": "FST-HB-M12X50"})
  [tool result] {"status": "selected", "confidence": 1.0, "product": {"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "code": "FST-HB-M12X50", "category": "Fasteners", "price": 1.85, "currency": "MYR", "uom": "PCS", "stock": 420}}
  [tool call]   add_to_shortlist({"items": [{"quantity": -3, "product_id": "P-0001"}]})
  [tool result] {"status": "error", "message": "Nothing was added.", "problems": [{"id": "P-0001", "error": "invalid_quantity", "message": "Quantity must be a whole number from 1 to 100000. Got -3."}]}
Agent: Quantity must be a whole number from 1 to 100000. Got -3.
```

**You:** Show my shortlist

```
  [tool call]   get_shortlist({})
  [tool result] {"status": "empty", "message": "Your shortlist is empty."}
Agent: Your shortlist is empty.
```


## State at the end

```json
{
  "selected_product": "P-0001",
  "shortlist": []
}
```
