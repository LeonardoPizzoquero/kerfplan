# cutting-stock-1d

Cut ordered pieces from 6 m bars (steel tube, aluminium profile, timber)
using as few bars as possible, with the saw kerf included. Small shops lose
real money here: most of them use First Fit Decreasing or plan by hand.

## Contract

One Python file with:

```python
def solve(bar_length: int, kerf: int, items: list[tuple[int, int]]) -> list[list[int]]:
    """bar_length: bar length (mm). kerf: saw width (mm). items: [(piece length, quantity), ...].
    Return the bars, each a list of piece lengths."""
```

- A bar is valid if `sum(pieces) + (len(pieces) - 1) * kerf <= bar_length`.
- The pieces you cut must match the order **exactly** (same lengths, same quantities).
- At most 5 s per instance. Pure Python, imports limited to
  `collections itertools heapq math bisect functools operator random typing dataclasses array time`.

## Score (lower is better)

`mean over instances of (bars used / lower bound)`. The lower bound is
`max(material bound, Martello-Toth L2 bound, known optimum)`.
A score of **1.0 means provably optimal everywhere**. The feedback lists every
instance where you are above the bound and by how many bars.

## Instances

- **dev:** `shop-*` (frame/metalwork orders, few types with many repeats, kerf 3),
  `uniform-*` (many distinct sizes) and `large-*` (pieces of 1/4 to 3/5 of the bar, hard to pair).
- **holdout:** new instances of those families **plus `triplets-*`**, where pieces come
  in triples that fill a bar exactly. Greedy methods usually miss that optimum.

## Ideas

- Pattern-based: fill one bar optimally (bounded knapsack via bitset DP), repeat the pattern while demand lasts.
- Portfolio: run several heuristics, keep the best per instance.
- Repair the tail: the last bars of greedy plans are the wasteful ones, so re-pack them jointly.
- Local search: swap pieces between bars to empty one bar completely.
- Randomized restarts within the 5 s budget.
