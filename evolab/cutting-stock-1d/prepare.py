"""Deterministic instance generator.

Families:
  shop      orders like a metalwork/frame shop: few piece types, many repeats, 6 m bars, 3 mm kerf
  uniform   many distinct pieces, uniformly sized (classic Falkenauer-style), no kerf
  large     pieces between 1/4 and 3/5 of the bar: hard to pair well
  triplets  (holdout only) pieces built in triples that fill a bar exactly; optimum = n/3.
            Greedy heuristics typically miss it. Measures generalization.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path
from typing import Any

BAR_LENGTH = 6000
Instance = dict[str, Any]


def _instance(kerf: int, lengths: Counter[int], **extra: Any) -> Instance:
    items = sorted(([length, qty] for length, qty in lengths.items()), reverse=True)
    return {"bar_length": BAR_LENGTH, "kerf": kerf, "items": items, **extra}


def shop(seed: int) -> Instance:
    rng = random.Random(seed)
    lengths = rng.sample(range(200, 2600, 5), rng.randint(8, 25))
    quantities = [1, 2, 4, 6, 8, 10, 12, 20, 30, 40]
    return _instance(3, Counter({length: rng.choice(quantities) for length in lengths}))


def uniform(seed: int) -> Instance:
    rng = random.Random(seed)
    return _instance(0, Counter(rng.randint(300, 3000) for _ in range(rng.randint(120, 250))))


def large(seed: int) -> Instance:
    rng = random.Random(seed)
    return _instance(2, Counter(rng.randint(1500, 3600) for _ in range(rng.randint(80, 160))))


def triplets(seed: int) -> Instance:
    rng = random.Random(seed)
    lengths: Counter[int] = Counter()
    n_pieces = rng.choice([60, 90, 120])
    for _ in range(n_pieces // 3):
        while True:
            first, second = rng.randint(1500, 2999), rng.randint(1500, 2999)
            third = BAR_LENGTH - first - second
            if 1500 <= third <= 2999:
                break
        lengths.update([first, second, third])
    return _instance(0, lengths, optimum=n_pieces // 3)


GENERATORS = {"shop": shop, "uniform": uniform, "large": large, "triplets": triplets}
SPLITS = {
    "dev": [("shop", 1), ("shop", 2), ("shop", 3), ("shop", 4), ("uniform", 5), ("uniform", 6),
            ("uniform", 7), ("large", 8), ("large", 9), ("large", 10)],
    "holdout": [("shop", 101), ("shop", 102), ("uniform", 103), ("uniform", 104), ("large", 105),
                ("large", 106), ("triplets", 107), ("triplets", 108), ("triplets", 109)],
}  # fmt: skip


def prepare(data_dir: Path) -> None:
    for split, specs in SPLITS.items():
        split_dir = Path(data_dir) / split
        split_dir.mkdir(parents=True, exist_ok=True)
        for family, seed in specs:
            instance = GENERATORS[family](seed)
            (split_dir / f"{family}-{seed}.json").write_text(json.dumps(instance), encoding="utf-8")
