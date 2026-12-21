"""Baseline: First Fit Decreasing, the heuristic most shop software uses."""


def solve(L, kerf, items):
    cap = L + kerf
    pieces = sorted((w for w, q in items for _ in range(q)), reverse=True)
    bars, free = [], []
    for w in pieces:
        need = w + kerf
        for i, f in enumerate(free):
            if f >= need:
                bars[i].append(w)
                free[i] -= need
                break
        else:
            bars.append([w])
            free.append(cap - need)
    return bars
