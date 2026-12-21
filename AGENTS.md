# AGENTS.md

For agents working **on** this repository. To **use** cortes, see `llms.txt` and `skills/cortes/SKILL.md`.

## Setup and checks

```bash
pip install -e ".[mcp,dev]"
pytest -q                     # ~6 s
python benchmarks/run.py      # results table for the README
```

## Layout

- `src/cortes/algorithms.py`: core solvers (`ffd`, `bfd`, `pattern_greedy`, `portfolio`, `best_of`), `best_fill` (exact bitset DP), `lower_bound` (L1 + Martello–Toth L2), `improve` (local search)
- `src/cortes/planner.py`: shop-floor planner (several stocks, offcuts, kerf, reusable leftovers)
- `src/cortes/cli.py`: CLI, Portuguese output with English aliases, `--json`
- `src/cortes/mcp_server.py`: MCP tools
- `evolab/cutting-stock-1d/`: evolab problem used to evolve the solver (`EVOLAB_PROBLEMS=./evolab`)
- `examples/evolab/`: candidates from the evolution run

## Rules

- Library code stays stdlib-only. `mcp` is an optional extra.
- Every solver must return exactly the pieces ordered. Tests check the multiset and the kerf.
- Any change to a solver: run `benchmarks/run.py` and update the README table if the numbers move.
- New heuristics should be tried as evolab candidates first, then folded into `algorithms.py`.
