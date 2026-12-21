"""Evaluator for cutting-stock-1d.

Gates: static check, every bar fits (with kerf), pieces cut == pieces ordered
(exact multiset), at most MAX_SECONDS per instance.
Score (minimize) = mean over instances of bars_used / lower_bound, where the
lower bound is max(material bound, Martello-Toth L2 bound, known optimum).
1.0 means provably optimal on every instance.
"""

from __future__ import annotations

import ast
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
WORKER = HERE / "solve_worker.py"
MAX_SECONDS = 5.0
WORKER_TIMEOUT_S = 220

ALLOWED_IMPORTS = {
    "collections", "itertools", "heapq", "math", "bisect", "functools", "operator",
    "random", "typing", "dataclasses", "array", "time", "__future__",
}  # fmt: skip
BANNED_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars",
    "__builtins__", "breakpoint", "input",
}  # fmt: skip
ALLOWED_DUNDERS = {"__init__", "__name__"}


def static_check(source: str) -> str | None:
    """Return why the candidate source is rejected, or None if it passes."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return f"syntax error: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            modules = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for module in modules:
                if module.split(".")[0] not in ALLOWED_IMPORTS:
                    allowed = ", ".join(sorted(ALLOWED_IMPORTS))
                    return f"import of {module!r} is not allowed (allowed: {allowed})"
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            return f"use of {node.id!r} is not allowed"
        elif isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("__") and attr.endswith("__") and attr not in ALLOWED_DUNDERS:
                return f"attribute access {attr!r} is not allowed"
    if "solve" not in {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}:
        return "missing top-level function solve(bar_length, kerf, items)"
    return None


def _martello_toth_l2(capacity: int, sizes: list[int]) -> int:
    best = 0
    half = capacity / 2
    for k in sorted({0} | {s for s in sizes if s <= half}):
        large = [s for s in sizes if s > capacity - k]
        medium = [s for s in sizes if capacity - k >= s > half]
        small = [s for s in sizes if half >= s >= k]
        spare = len(medium) * capacity - sum(medium)
        best = max(best, len(large) + len(medium) + max(0, math.ceil((sum(small) - spare) / capacity)))
    return best


def lower_bound(instance: dict[str, Any]) -> int:
    kerf = instance["kerf"]
    capacity = instance["bar_length"] + kerf
    sizes = [length + kerf for length, qty in instance["items"] for _ in range(qty)]
    material = math.ceil(sum(sizes) / capacity)
    return max(material, _martello_toth_l2(capacity, sizes), instance.get("optimum", 0))


def _check_instance(name: str, instance: dict[str, Any], result: dict[str, Any]) -> str | None:
    bar_length, kerf = instance["bar_length"], instance["kerf"]
    for i, bar in enumerate(result["bars"]):
        if not bar or sum(bar) + (len(bar) - 1) * kerf > bar_length:
            return f"{name}: bar {i} is empty or overfull ({bar}, bar_length={bar_length}, kerf={kerf})"
    cut = Counter(piece for bar in result["bars"] for piece in bar)
    ordered = Counter(dict(instance["items"]))
    if cut != ordered:
        diff = {k: cut[k] - ordered[k] for k in set(cut) | set(ordered) if cut[k] != ordered[k]}
        sample = dict(list(diff.items())[:5])
        return f"{name}: pieces cut != pieces ordered (cut minus ordered: {sample})"
    if result["seconds"] > MAX_SECONDS:
        return f"{name}: took {result['seconds']:.1f}s (max {MAX_SECONDS}s per instance)"
    return None


def evaluate(candidate: str, data_dir: str, split: str, workdir: str) -> dict[str, Any]:
    source = Path(candidate).read_text(encoding="utf-8")
    rejection = static_check(source)
    if rejection:
        return {"valid": False, "feedback": f"static check failed: {rejection}"}
    instance_dir = Path(data_dir) / split
    proc = subprocess.run(
        [sys.executable, "-I", str(WORKER), candidate, str(instance_dir)],
        capture_output=True, text=True, cwd=workdir, timeout=WORKER_TIMEOUT_S, check=False,
    )  # fmt: skip
    lines = [line for line in proc.stdout.splitlines() if line.startswith("RESULT ")]
    if not lines:
        return {"valid": False, "feedback": f"solve() crashed:\n{proc.stderr[-1500:]}"}
    results = json.loads(lines[-1].removeprefix("RESULT "))

    per_instance: dict[str, dict[str, Any]] = {}
    ratios_by_family: dict[str, list[float]] = {}
    for path in sorted(instance_dir.glob("*.json")):
        instance = json.loads(path.read_text(encoding="utf-8"))
        result = results.get(path.stem)
        if result is None:
            return {"valid": False, "feedback": f"no result for {path.stem}"}
        problem = _check_instance(path.stem, instance, result)
        if problem:
            return {"valid": False, "feedback": problem}
        bound = lower_bound(instance)
        bars = len(result["bars"])
        ratios_by_family.setdefault(path.stem.split("-")[0], []).append(bars / bound)
        per_instance[path.stem] = {
            "bars": bars,
            "lower_bound": bound,
            "excess": bars - bound,
            "seconds": round(result["seconds"], 3),
        }

    ratios = [r for rs in ratios_by_family.values() for r in rs]
    score = sum(ratios) / len(ratios)
    excess = sum(m["excess"] for m in per_instance.values())
    feedback = [f"score {score:.5f} (1.0 = optimal everywhere); {excess} bars above the lower bound in total"]
    feedback += [f"  {fam:<9} mean ratio {sum(rs) / len(rs):.4f}" for fam, rs in ratios_by_family.items()]
    feedback += [
        f"  {name:<13} {m['bars']} bars vs bound {m['lower_bound']} (+{m['excess']})"
        for name, m in per_instance.items()
        if m["excess"]
    ]
    return {
        "valid": True,
        "score": round(score, 6),
        "metrics": {"instances": per_instance, "excess_bars": excess},
        "feedback": "\n".join(feedback),
    }
