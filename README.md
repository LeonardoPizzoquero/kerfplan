# cortes

**Cutting plans for bars, tubes and profiles that waste less, for small shops and their AI agents.**

[Português](README.pt-BR.md)

A metalwork, aluminium-frame or furniture shop gets an order ("10 × 1200 mm,
25 × 850 mm, ...") and has to cut it from 6 m bars. Most shops plan by hand
or with First Fit Decreasing. cortes plans with the real shop-floor rules:

- **saw kerf** (every cut eats a few millimetres)
- **offcuts already on the rack**, which are used first when equally good
- **reusable leftovers** above a minimum length go back to the rack and don't count as scrap
- **several bar sizes** at once
- a **proven lower bound** (Martello–Toth L2): when the plan reaches it, the CLI says the plan is optimal

It ships as a library, a CLI with Portuguese output and an MCP server, and has no dependencies.

## Results

Bars above the proven lower bound on 19 generated orders (6 m bars). Lower is
better, and 0 means optimal. Reproduce with `python benchmarks/run.py`.

| solver | shop (bound 279) | uniform (247) | large (298) | triplets (70) | total |
|---|---|---|---|---|---|
| `ffd` (what most tools do) | 17 | 2 | 13 | 10 | **42** |
| `bfd` | 17 | 2 | 13 | 10 | **42** |
| `pattern` (exact DP per bar) | 16 | 1 | 20 | 3 | **40** |
| `portfolio` | 10 | 1 | 10 | 3 | **24** |
| `best` (portfolio + local search) | 7 | 1 | 9 | 3 | **20** |

That is **52% fewer wasted bars than FFD**. The local search in `best` was
found by running an AlphaEvolve-style loop with
[evolab](https://github.com/LeonardoPizzoquero/evolab) (see
[evolab/cutting-stock-1d](evolab/cutting-stock-1d/)). It generalizes: on the
held-out `triplets` family, which was never used while evolving it, the excess
drops from 14% (FFD) to 4%.

## Install

```bash
pip install "cortes[mcp] @ git+https://github.com/LeonardoPizzoquero/cortes"
```

## CLI

```bash
cortes plano --barra 6000 --retalho 2400x3 \
  --peca 1200x10:montante --peca 850x25 --peca 430x40 --peca 2300x6 \
  --serra 3 --sobra-min 300
```

```
Plano de corte: 13 barras, aproveitamento 95,6%
  Barras usadas: 10 × 6000, 3 × retalho 2400
  Sucata: 776 mm | sobras reaproveitáveis: 1.970 mm | perda na serra: 204 mm

  Qtd  Barra        Cortes (mm)                                    Sobra
   5×  6000         850×5 + 430×4                                  6
   1×  6000         1200 + 430×11                                  37
   ...
```

- English aliases work too: `plan --stock --piece --offcut --kerf --min-leftover`.
- Read the order from a spreadsheet with `--csv pedido.csv` (columns: length; quantity; label).
- Export the plan for the shop floor with `--csv-out plano.csv`.
- Get machine-readable output with `--json`.

## Python

```python
from cortes import Stock, Piece, plan_cuts

plan = plan_cuts([Stock(6000)], [Piece(1200, 10), Piece(850, 25)], kerf=3, min_leftover=300)
print(plan.efficiency_pct, plan.lower_bound, plan.patterns[0])
```

## For AI agents (MCP)

```bash
claude mcp add cortes -- cortes mcp
```

| Tool | What it does |
|---|---|
| `plan_cuts(stocks, pieces, kerf, min_leftover)` | full cutting plan, scrap, reusable leftovers, efficiency, optimality bound |
| `minimum_bars(bar_length, pieces, kerf)` | proven minimum number of bars, to quote material before planning |

Then ask your agent something like: *"I need 10 pieces of 1200 and 25 of 850
from 6 m tubes, 3 mm saw, and I have 3 offcuts of 2.4 m. What's the plan?"*

## Limitations (v0.1)

- 1D only. 2D sheet cutting (MDF, glass) is on the roadmap.
- With several bar sizes or limited stock, the planner uses the pattern heuristic without local search.
- Lengths are integers in mm.

## License

MIT
