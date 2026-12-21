import asyncio
import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROBLEM = ROOT / "evolab" / "cutting-stock-1d"


def load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mcp_tools() -> None:
    pytest.importorskip("mcp")
    from mcp import Client

    from kerfplan.mcp_server import mcp

    async def run() -> None:
        async with Client(mcp) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            assert {"plan_cuts", "minimum_bars"} <= names
            res = await client.call_tool(
                "plan_cuts", {"stocks": [{"length": 6000}], "pieces": [{"length": 2000, "qty": 6}], "kerf": 0}
            )
            assert res.structured_content["bars_used"] == {"6000": 2}

    asyncio.run(run())


def test_evolab_evaluator_accepts_baseline_and_rejects_cheats(tmp_path: Path) -> None:
    prep = load_module("prep", PROBLEM / "prepare.py")
    ev = load_module("ev", PROBLEM / "evaluator.py")
    prep.prepare(tmp_path)
    ok = ev.evaluate(str(PROBLEM / "baseline.py"), str(tmp_path), "dev", str(tmp_path))
    assert ok["valid"]
    assert ok["score"] >= 1.0
    cheat = tmp_path / "cheat.py"
    cheat.write_text(
        "def solve(bar_length, kerf, items):\n    return [[w] for w, q in items]\n"
    )  # drops quantities
    bad = ev.evaluate(str(cheat), str(tmp_path), "dev", str(tmp_path))
    assert not bad["valid"]
    assert "pieces cut != pieces ordered" in bad["feedback"]
    assert ev.static_check("import os\ndef solve(L, k, i): return []\n")
