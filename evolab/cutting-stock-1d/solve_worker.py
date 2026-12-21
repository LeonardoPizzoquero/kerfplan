"""python -I solve_worker.py CANDIDATE INSTANCE_DIR -> prints RESULT {json}

Runs the candidate on every instance of one split, in a process of its own.
"""

import importlib.util
import json
import sys
import time
from pathlib import Path


def main() -> None:
    candidate, inst_dir = sys.argv[1:3]
    spec = importlib.util.spec_from_file_location("candidate", candidate)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = {}
    for f in sorted(Path(inst_dir).glob("*.json")):
        inst = json.loads(f.read_text(encoding="utf-8"))
        items = [tuple(x) for x in inst["items"]]
        t0 = time.perf_counter()
        bars = mod.solve(inst["bar_length"], inst["kerf"], items)
        out[f.stem] = {"bars": [list(map(int, b)) for b in bars], "seconds": time.perf_counter() - t0}
    print("RESULT " + json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
