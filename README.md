# kerfplan

[![ci](https://github.com/LeonardoPizzoquero/kerfplan/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonardoPizzoquero/kerfplan/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/kerfplan)](https://pypi.org/project/kerfplan/)

**Cutting plans for bars, tubes and profiles that waste less, for small shops and their AI agents.**

[Português](README.pt-BR.md) · **Try it in the browser: [kerfplan.leonardopizzoquero.dev](https://kerfplan.leonardopizzoquero.dev)**

A metalwork, aluminium-frame or furniture shop gets an order ("10 × 1200 mm,
25 × 850 mm, ...") and has to cut it from 6 m bars. Most shops plan by hand
or with First Fit Decreasing. kerfplan plans with the real shop-floor rules:

- **saw kerf**: every cut eats a few millimetres
- **offcuts already on the rack**, which are used first when equally good
- **reusable leftovers**: above a minimum length they go back to the rack and don't count as scrap
- **several bar sizes** at once
- a **proven lower bound** (Martello–Toth L2): when the plan reaches it, kerfplan says the plan is optimal

It ships as a stdlib-only library, a CLI (English, with Brazilian Portuguese
output on request), an MCP server for AI agents, and a [web app](web/) that runs
the same solver in the browser.

## Results

Bars above the proven lower bound on 19 generated orders of 6 m bars. Lower is
better, and 0 means optimal. Reproduce with `python benchmarks/run.py`.

| solver | shop (bound 279) | uniform (247) | large (298) | triplets (70) | total |
|---|---|---|---|---|---|
| `ffd` (what most tools do) | 17 | 2 | 13 | 10 | **42** |
| `bfd` | 17 | 2 | 13 | 10 | **42** |
| `pattern` (exact DP per bar) | 16 | 1 | 20 | 3 | **40** |
| `portfolio` | 10 | 1 | 10 | 3 | **24** |
| `best` (portfolio + local search) | 7 | 1 | 9 | 3 | **20** |

That is **52% fewer wasted bars than FFD**. The local search in `best` was
found with an AlphaEvolve-style loop in
[evolab](https://github.com/LeonardoPizzoquero/evolab) (see
[evolab/cutting-stock-1d](evolab/cutting-stock-1d/)). It generalizes: on the
`triplets` family, which was never used while evolving it, the excess drops
from 14% (FFD) to 4%.

## In the browser

[kerfplan.leonardopizzoquero.dev](https://kerfplan.leonardopizzoquero.dev) runs the static site in [`web/`](web/): fill in the order, get the plan drawn to scale under a
tape measure, download it as CSV or print it for the saw. The solver is a TypeScript port of
this library, and CI checks that both return exactly the same plans (see
[web/README.md](web/README.md)). Nothing is sent to a server.

## Install

```bash
pip install "kerfplan[mcp]"   # or just: pip install kerfplan
```

## CLI

```bash
kerfplan plan --stock 6000 --offcut 2400x3 \
  --piece 1200x10:post --piece 850x25 --piece 430x40 --piece 2300x6 \
  --kerf 3 --min-leftover 300
```

```
Cutting plan: 13 bars, 95.6% of the material used
  Bars used: 10 × 6000, 3 × offcut 2400
  Scrap: 776 mm | reusable leftovers: 1,970 mm | lost to the saw: 204 mm

  Qty  Bar            Cuts (mm)                                      Leftover
   5×  6000           850×5 + 430×4                                  6
   1×  6000           1200 + 430×11                                  37
   ...
```

| Option | Meaning |
|---|---|
| `--stock 6000` | bar length in mm, unlimited. `6000x20` if only 20 are available. Repeatable |
| `--offcut 2400x3` | offcuts on the rack, used first when equally good. Repeatable |
| `--piece 1200x10:post` | 10 pieces of 1200 mm, with an optional label. Repeatable |
| `--pieces-csv order.csv` | read pieces from a CSV (length, quantity, label; `,` or `;`) |
| `--kerf 3` | saw blade width in mm |
| `--min-leftover 300` | leftovers from 300 mm go back to the rack |
| `--csv-out plan.csv` | write the plan as CSV for the shop floor |
| `--json` | machine-readable output |
| `--lang pt-BR` | Brazilian Portuguese output (or set `KERFPLAN_LANG=pt-BR`) |

`kerfplan bound --stock 6000 --piece 1200x10` prints the proven minimum number of bars.

## Python

```python
from kerfplan import Piece, Stock, plan_cuts

plan = plan_cuts([Stock(6000)], [Piece(1200, 10), Piece(850, 25)], kerf=3, min_leftover=300)
print(plan.efficiency_pct, plan.lower_bound, plan.patterns[0])
```

## For AI agents (MCP)

```bash
claude mcp add kerfplan -- kerfplan mcp
```

| Tool | What it does |
|---|---|
| `plan_cuts(stocks, pieces, kerf, min_leftover)` | full cutting plan, scrap, reusable leftovers, efficiency, optimality bound |
| `minimum_bars(bar_length, pieces, kerf)` | proven minimum number of bars, to quote material before planning |

Then ask your agent: *"I need 10 pieces of 1200 and 25 of 850 from 6 m tubes,
3 mm saw, and I have 3 offcuts of 2.4 m. What's the plan?"*

## Limitations

- 1D only. 2D sheet cutting (MDF, glass) is on the roadmap.
- With several bar sizes or limited stock, the planner uses the pattern heuristic without local search.
- Lengths are integers in mm.

## Contributing

See [AGENTS.md](AGENTS.md) for setup, checks and conventions. It applies to humans too.

## License

MIT
