# Demo 2: state across turns, quantities merged, batch add

Real run on 01 Dec 2026 23:44 with gemini-3.5-flash-lite. User lines are scripted, the rest is the live output.

**You:** Add 5 of FST-HB-M12X50

```
  [tool call]   search_products({"query": "FST-HB-M12X50"})
  [tool result] {"status": "selected", "confidence": 1.0, "product": {"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "code": "FST-HB-M12X50", "category": "Fasteners", "price": 1.85, "currency": "MYR", "uom": "PCS", "stock": 420}}
  [tool call]   add_to_shortlist({"items": [{"product_id": "P-0001", "quantity": 5}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0001", "quantity_added": 5, "quantity_now": 5}]}
Agent: Added 5 of Hex Bolt M12 x 50mm to your shortlist.
```

**You:** Also add 2 of LMP-LED-18W

```
  [tool call]   search_products({"query": "LMP-LED-18W"})
  [tool result] {"status": "selected", "confidence": 1.0, "product": {"id": "P-0032", "name": "LED Panel Light 18W", "code": "LMP-LED-18W", "category": "Electrical", "price": 32.0, "currency": "MYR", "uom": "PCS", "stock": 260}}
  [tool call]   add_to_shortlist({"items": [{"quantity": 2, "product_id": "P-0032"}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0032", "quantity_added": 2, "quantity_now": 2}]}
Agent: Added 2 of LED Panel Light 18W to your shortlist.
```

**You:** Add 3 more of FST-HB-M12X50 and 4 of HT-TAPE-5M

```
  [tool call]   search_products({"query": "FST-HB-M12X50"})
  [tool result] {"status": "selected", "confidence": 1.0, "product": {"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "code": "FST-HB-M12X50", "category": "Fasteners", "price": 1.85, "currency": "MYR", "uom": "PCS", "stock": 420}}
  [tool call]   search_products({"query": "HT-TAPE-5M"})
  [tool result] {"status": "selected", "confidence": 1.0, "product": {"id": "P-0041", "name": "Measuring Tape 5m", "code": "HT-TAPE-5M", "category": "Hand Tools", "price": 12.0, "currency": "MYR", "uom": "PCS", "stock": 380}}
  [tool call]   add_to_shortlist({"items": [{"quantity": 3, "product_id": "P-0001"}, {"quantity": 4, "product_id": "P-0041"}]})
  [tool result] {"status": "ok", "added": [{"id": "P-0001", "quantity_added": 3, "quantity_now": 8}, {"id": "P-0041", "quantity_added": 4, "quantity_now": 4}]}
Agent: Added 3 more of Hex Bolt M12 x 50mm and 4 of Measuring Tape 5m to your shortlist.
```

**You:** Show my shortlist

```
  [tool call]   get_shortlist({})
  [tool result] {"status": "ok", "running_total": "MYR 126.80", "number_of_lines": 3, "lines": [{"id": "P-0001", "name": "Hex Bolt M12 x 50mm", "qty": 8, "uom": "PCS", "unit_price": "MYR 1.85", "line_total": "MYR 14.80"}, {"id": "P-0032", "name": "LED Panel Light 18W", "qty": 2, "uom": "PCS", "unit_price": "MYR 32.00", "line_total": "MYR 64.00"}, {"id": "P-0041", "name": "Measuring Tape 5m", "qty": 4, "uom": "PCS", "unit_price": "MYR 12.00", "line_total": "MYR 48.00"}]}
Agent: Here is your shortlist:

- Hex Bolt M12 x 50mm: 8 PCS (MYR 14.80)
- LED Panel Light 18W: 2 PCS (MYR 64.00)
- Measuring Tape 5m: 4 PCS (MYR 48.00)

Running total: MYR 126.80
```


## State at the end

```json
{
  "selected_product": "P-0041",
  "shortlist": [
    {
      "id": "P-0001",
      "name": "Hex Bolt M12 x 50mm",
      "quantity": 8,
      "unit_price": 1.85,
      "currency": "MYR",
      "uom": "PCS"
    },
    {
      "id": "P-0032",
      "name": "LED Panel Light 18W",
      "quantity": 2,
      "unit_price": 32.0,
      "currency": "MYR",
      "uom": "PCS"
    },
    {
      "id": "P-0041",
      "name": "Measuring Tape 5m",
      "quantity": 4,
      "unit_price": 12.0,
      "currency": "MYR",
      "uom": "PCS"
    }
  ]
}
```
