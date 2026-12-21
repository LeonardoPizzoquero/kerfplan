"""Baseline: First Fit Decreasing, the heuristic most shop software uses."""


def solve(bar_length: int, kerf: int, items: list[tuple[int, int]]) -> list[list[int]]:
    capacity = bar_length + kerf
    pieces = sorted((length for length, qty in items for _ in range(qty)), reverse=True)
    bars: list[list[int]] = []
    free: list[int] = []
    for piece in pieces:
        need = piece + kerf
        for i, room in enumerate(free):
            if room >= need:
                bars[i].append(piece)
                free[i] -= need
                break
        else:
            bars.append([piece])
            free.append(capacity - need)
    return bars
