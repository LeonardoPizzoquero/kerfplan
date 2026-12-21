---
name: kerfplan
description: Plan how to cut bars, tubes, aluminium profiles or timber with the least waste, using the kerfplan MCP tools. Use when the user describes an order of pieces to cut from stock lengths (e.g. "10 pieces of 1200 mm from 6 m bars"), mentions saw kerf, offcuts, or asks how many bars to buy.
---

# Cutting plans with kerfplan

1. Collect the inputs. Ask only for what is missing:
   - stock bar length(s), and whether quantity is limited
   - offcuts already in stock (length × quantity), if any
   - pieces: length × quantity (convert m or cm to integer mm)
   - saw kerf in mm (typical: 2–4 mm for metal, 3–5 mm for wood)
   - minimum useful leftover (what the shop keeps on the rack, often 300–500 mm)
2. Call `plan_cuts`. To quote material before planning, `minimum_bars` is enough.
3. Answer in the user's language:
   - the headline: bars per size, efficiency, scrap, reusable leftovers
   - the patterns as a cutting list ("5× bar 6000: 850×5 + 430×4, leftover 6 mm")
   - whether it is optimal (bars used == lower_bound), or how many bars from optimal it can be at most
4. When they use the CLI, offer the CSV for the shop floor (`kerfplan plan ... --csv-out plan.csv`),
   and `--lang pt-BR` for Brazilian Portuguese output.

Do not invent kerf or leftover values silently. Either ask, or state the assumption.
