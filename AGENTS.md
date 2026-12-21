# AGENTS.md

Guidance for AI coding agents (and humans) working **on** this repository.
To **use** kerfplan as a tool, read [`llms.txt`](llms.txt) and the
[skill](skills/kerfplan/SKILL.md) instead.

## Project in one paragraph

kerfplan builds 1D cutting plans (bars, tubes, profiles) with the fewest bars,
handling saw kerf, offcuts in stock, reusable leftovers and several bar sizes.
It ships as a stdlib-only Python library, a CLI and an MCP server. Its default
solver was improved with [evolab](https://github.com/LeonardoPizzoquero/evolab);
the evolab problem lives in `evolab/cutting-stock-1d/`.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[mcp,dev]"
```

On Windows, if the repository path is very long, create the virtualenv in a
short path: some DLLs fail to load from long paths.

## Checks (all must pass before a commit)

| Command | What it checks |
|---|---|
| `ruff check .` | lint (pycodestyle, pyflakes, isort, bugbear, pyupgrade, naming, pylint subset) |
| `ruff format --check .` | formatting (run `ruff format .` to fix) |
| `mypy` | strict type checking of `src/kerfplan` |
| `pytest --cov` | tests; fails below 90% coverage |
| `python benchmarks/run.py` | solver quality table; run after any solver change |
| `python benchmarks/sheets.py` | 2D quality table; run after any change to `sheets.py` |
| `cd web && npm ci && npm run format:check && npm run lint && npm run typecheck && npm test && npm run build` | the web app; `npm test` includes the parity tests against the Python solvers |

CI runs lint and types on Python 3.13, and tests on Linux and Windows with Python 3.11 and
3.13, and on macOS with Python 3.13 only (hosted macOS runners queue for long).

## Layout

| Path | Contents |
|---|---|
| `src/kerfplan/algorithms.py` | solvers (`ffd`, `bfd`, `pattern_greedy`, `portfolio`, `best_of`), `best_fill` (exact bitset DP), `lower_bound` (material + Martello–Toth L2), `improve` (local search) |
| `src/kerfplan/planner.py` | shop-floor planner: several stocks, offcuts, kerf, reusable leftovers |
| `src/kerfplan/sheets.py` | 2D sheets: guillotine packing heuristics, local search, lower bound, guillotine checker, largest offcut |
| `src/kerfplan/cli.py` | CLI (`plan`, `bound`, `mcp`), `--json` everywhere |
| `src/kerfplan/i18n.py` | every user-facing CLI string, in `en` and `pt-BR` |
| `src/kerfplan/mcp_server.py` | MCP tools `plan_cuts` and `minimum_bars` |
| `evolab/cutting-stock-1d/` | evolab problem (evaluator, generator, FFD baseline) |
| `examples/evolab/` | evolved candidates, as submitted to evolab |
| `benchmarks/run.py`, `benchmarks/sheets.py` | reproducible results tables (1D and 2D) for the README |
| `tests/` | one test module per source module, plus `test_integrations.py` (MCP, evolab evaluator) |
| `web/` | static site (Vite, React, TypeScript) for bars and sheets: `src/solver/` ports `algorithms.py`, `planner.py` and `sheets.py` (plus the shelf baseline of `benchmarks/sheets.py`), including CPython's random generator for the local searches; `DESIGN.md` holds the visual tokens |
| `web/scripts/parity_fixtures.py` | writes `web/src/solver/__fixtures__/parity.json` from the Python library; CI regenerates it and fails on any difference |

## Conventions

- **English only in code**: identifiers, comments, docstrings, commit messages,
  CLI flags and default output. Portuguese exists only as a translation in
  `i18n.py` (selected with `--lang pt-BR` or `KERFPLAN_LANG`) and in `README.pt-BR.md`.
- **No user-facing string outside `i18n.py`.** Add new messages to every language.
- **Library code stays stdlib-only.** `mcp` is an optional extra imported lazily by the CLI.
- **Types:** full annotations; `mypy --strict` must pass. Prefer small pure functions.
- **Solvers must cut exactly the order.** Tests check the multiset of pieces and
  the kerf for every solver; keep it that way for new ones.
- **Measure, don't guess:** a solver change needs `benchmarks/run.py` numbers, and the
  README table is updated when they move.
- New heuristics are tried as evolab candidates first, then folded into `algorithms.py`.
- **The web solver must stay identical to the Python one.** Change `algorithms.py`, `planner.py`,
  `sheets.py` or `shelf_ffdh` in `benchmarks/sheets.py` and the TypeScript port in `web/src/solver/`
  (`algorithms.ts`, `planner.ts`, `sheets.ts`) together, run `python web/scripts/parity_fixtures.py`,
  and commit the regenerated fixtures; `npm test` must pass.
- In the web app, every user-facing string lives in `web/src/i18n.ts`, in `en` and `pt-BR`.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/)
  (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`).

## Definition of done

1. All checks in the table above pass locally.
2. New behaviour has tests; bug fixes have a regression test.
3. Docs updated: README (both languages, if user-facing), `llms.txt` and the skill
   if the CLI or MCP surface changed.
