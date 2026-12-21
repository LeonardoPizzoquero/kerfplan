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

HERE = Path(__file__).parent
WORKER = HERE / "solve_worker.py"
MAX_SECONDS = 5.0

ALLOWED_IMPORTS = {
    "collections", "itertools", "heapq", "math", "bisect", "functools", "operator",
    "random", "typing", "dataclasses", "array", "time", "__future__",
}
BANNED_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars",
                "__builtins__", "breakpoint", "input"}


def static_check(source: str) -> str | None:
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return f"syntax error: {e}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for m in mods:
                if m.split(".")[0] not in ALLOWED_IMPORTS:
                    return f"import of {m!r} is not allowed (allowed: {', '.join(sorted(ALLOWED_IMPORTS))})"
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            return f"use of {node.id!r} is not allowed"
        elif isinstance(node, ast.Attribute):
            a = node.attr
            if a.startswith("__") and a.endswith("__") and a not in {"__init__", "__name__"}:
                return f"attribute access {a!r} is not allowed"
    if "solve" not in {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}:
        return "missing top-level function solve(L, kerf, items)"
    return None


def lower_bound(inst: dict) -> int:
    L, kerf, items = inst["L"], inst["kerf"], inst["items"]
    cap = L + kerf
    sizes = [w + kerf for w, q in items for _ in range(q)]
    l1 = math.ceil(sum(sizes) / cap)
    return max(l1, _l2(cap, sizes), inst.get("optimum", 0))


def evaluate(candidate: str, data_dir: str, split: str, workdir: str) -> dict:
    source = Path(candidate).read_text(encoding="utf-8")
    problem = static_check(source)
    if problem:
        return {"valid": False, "feedback": f"static check failed: {problem}"}
    inst_dir = Path(data_dir) / split
    proc = subprocess.run([sys.executable, "-I", str(WORKER), candidate, str(inst_dir)],
                          capture_output=True, text=True, cwd=workdir, timeout=220)
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT ")]
    if not lines:
        return {"valid": False, "feedback": f"solve() crashed:\n{proc.stderr[-1500:]}"}
    results = json.loads(lines[-1][7:])

    per, ratios, fams = {}, [], {}
    for f in sorted(inst_dir.glob("*.json")):
        inst = json.loads(f.read_text(encoding="utf-8"))
        r = results.get(f.stem)
        if r is None:
            return {"valid": False, "feedback": f"no result for {f.stem}"}
        L, kerf = inst["L"], inst["kerf"]
        for i, bar in enumerate(r["bars"]):
            if not bar or sum(bar) + (len(bar) - 1) * kerf > L:
                return {"valid": False, "feedback": f"{f.stem}: bar {i} is empty or overfull ({bar}, L={L}, kerf={kerf})"}
        cut = Counter(w for b in r["bars"] for w in b)
        want = Counter({w: q for w, q in inst["items"]})
        if cut != want:
            diff = {w: cut[w] - want[w] for w in set(cut) | set(want) if cut[w] != want[w]}
            return {"valid": False, "feedback": f"{f.stem}: pieces cut != pieces ordered (cut minus ordered: {dict(list(diff.items())[:5])})"}
        if r["seconds"] > MAX_SECONDS:
            return {"valid": False, "feedback": f"{f.stem}: took {r['seconds']:.1f}s (max {MAX_SECONDS}s per instance)"}
        lb = lower_bound(inst)
        ratio = len(r["bars"]) / lb
        ratios.append(ratio)
        fam = f.stem.split("-")[0]
        fams.setdefault(fam, []).append(ratio)
        per[f.stem] = {"bars": len(r["bars"]), "lower_bound": lb, "excess": len(r["bars"]) - lb,
                       "seconds": round(r["seconds"], 3)}

    score = sum(ratios) / len(ratios)
    excess = sum(m["excess"] for m in per.values())
    lines = [f"score {score:.5f} (1.0 = optimal everywhere); {excess} bars above the lower bound in total"]
    for fam, rs in fams.items():
        lines.append(f"  {fam:<9} mean ratio {sum(rs) / len(rs):.4f}")
    for name, m in per.items():
        if m["excess"]:
            lines.append(f"  {name:<13} {m['bars']} bars vs bound {m['lower_bound']} (+{m['excess']})")
    return {"valid": True, "score": round(score, 6), "metrics": {"instances": per, "excess_bars": excess},
            "feedback": "\n".join(lines)}


def _l2(cap: int, sizes: list[int]) -> int:
    """Martello-Toth L2 bound on bins for item sizes (already including kerf) and capacity cap."""
    if not sizes:
        return 0
    total_best = 0
    ks = sorted({0} | {s for s in sizes if 2 * s <= cap})
    for k in ks:
        j1 = [s for s in sizes if s > cap - k]
        j2 = [s for s in sizes if cap - k >= s > cap / 2]
        j3 = [s for s in sizes if cap / 2 >= s >= k]
        spare = len(j2) * cap - sum(j2)
        extra = max(0, math.ceil((sum(j3) - spare) / cap))
        total_best = max(total_best, len(j1) + len(j2) + extra)
    return total_best
