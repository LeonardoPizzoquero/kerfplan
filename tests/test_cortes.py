import asyncio
import importlib.util
import itertools
import json
import random
from collections import Counter
from pathlib import Path

import pytest

from cortes import SOLVERS, Piece, Stock, best_fill, lower_bound, plan_cuts
from cortes.algorithms import bar_fits
from cortes.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[1]
PROBLEM = ROOT / "evolab" / "cutting-stock-1d"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _random_items(rng, n_types=8):
    return [(rng.randint(150, 3200), rng.randint(1, 12)) for _ in range(n_types)]


def test_best_fill_is_exact_against_brute_force():
    rng = random.Random(1)
    for _ in range(30):
        cap, kerf = rng.randint(800, 3000), rng.choice([0, 3])
        demand = Counter({rng.randint(100, 900): rng.randint(1, 3) for _ in range(4)})
        got = best_fill(cap, kerf, demand)
        used = sum((w + kerf) * c for w, c in got.items())
        best = 0
        ws = list(demand)
        for counts in itertools.product(*[range(demand[w] + 1) for w in ws]):
            s = sum((w + kerf) * c for w, c in zip(ws, counts))
            if s <= cap:
                best = max(best, s)
        assert used == best and used <= cap


@pytest.mark.parametrize("solver", list(SOLVERS))
def test_solvers_return_exact_valid_plans(solver):
    rng = random.Random(7)
    for _ in range(5):
        items = _random_items(rng)
        kerf = rng.choice([0, 3])
        bars = SOLVERS[solver](6000, kerf, items)
        assert all(bar_fits(6000, kerf, b) for b in bars)
        want = Counter()
        for w, q in items:
            want[w] += q
        assert Counter(w for b in bars for w in b) == want
        assert len(bars) >= lower_bound(6000, kerf, items)


def test_best_never_worse_than_ffd():
    rng = random.Random(3)
    for _ in range(5):
        items = _random_items(rng, 15)
        assert len(SOLVERS["best"](6000, 3, items)) <= len(SOLVERS["ffd"](6000, 3, items))


def test_planner_uses_offcuts_and_flags_reusable_leftovers():
    plan = plan_cuts([Stock(6000), Stock(2400, qty=2, label="retalho")],
                     [Piece(2300, 2), Piece(1000, 5)], kerf=3, min_leftover=500)
    assert plan.bars_used.get("retalho") == 2
    assert all(p.reusable == (p.leftover >= 500) for p in plan.patterns)
    assert plan.pieces_mm == 2300 * 2 + 1000 * 5


def test_planner_rejects_piece_longer_than_bars():
    with pytest.raises(ValueError):
        plan_cuts([Stock(3000)], [Piece(3500, 1)])


def test_cli_json(capsys):
    assert cli_main(["plano", "--barra", "6000", "--peca", "1200x10", "--peca", "850x25", "--serra", "3", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["lower_bound"] <= sum(p["count"] for p in data["patterns"])


def test_mcp_tools():
    pytest.importorskip("mcp")
    from mcp import Client

    from cortes.mcp_server import mcp

    async def run():
        async with Client(mcp) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            assert {"plan_cuts", "minimum_bars"} <= names
            res = await client.call_tool("plan_cuts", {
                "stocks": [{"length": 6000}], "pieces": [{"length": 2000, "qty": 6}], "kerf": 0})
            assert res.structured_content["bars_used"] == {"6000": 2}

    asyncio.run(run())


def test_evolab_evaluator_accepts_baseline_and_rejects_cheats(tmp_path):
    prep = _load("prep", PROBLEM / "prepare.py")
    ev = _load("ev", PROBLEM / "evaluator.py")
    prep.prepare(tmp_path)
    ok = ev.evaluate(str(PROBLEM / "baseline.py"), str(tmp_path), "dev", str(tmp_path))
    assert ok["valid"] and ok["score"] >= 1.0
    cheat = tmp_path / "cheat.py"
    cheat.write_text("def solve(L, kerf, items):\n    return [[w] for w, q in items]\n")  # drops quantities
    bad = ev.evaluate(str(cheat), str(tmp_path), "dev", str(tmp_path))
    assert not bad["valid"] and "pieces cut != pieces ordered" in bad["feedback"]
    assert ev.static_check("import os\ndef solve(L, k, i): return []\n")
