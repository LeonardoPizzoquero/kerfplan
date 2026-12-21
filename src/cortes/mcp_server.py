"""MCP server: lets an AI agent build cutting plans for a user (e.g. a small
metal or furniture shop asking "how do I cut this order with the least waste?")."""

from __future__ import annotations

from typing_extensions import TypedDict  # pydantic needs this on Python < 3.12

from mcp.server import MCPServer

from cortes.algorithms import lower_bound as _lb
from cortes.planner import Piece, Stock, plan_cuts as _plan

mcp = MCPServer("cortes")


class StockIn(TypedDict, total=False):
    length: int
    qty: int | None
    label: str


class PieceIn(TypedDict, total=False):
    length: int
    qty: int
    label: str


@mcp.tool(structured_output=True)
def plan_cuts(stocks: list[StockIn], pieces: list[PieceIn], kerf: int = 0, min_leftover: int = 0) -> dict:
    """Build a 1D cutting plan (bars, tubes, profiles, timber, rolls by width). All lengths in mm, integers.

    stocks: bar sizes available. qty null/omitted = unlimited (new bars to buy);
            a number = limited inventory, e.g. offcuts on the rack (used first when equally good).
    pieces: what must be cut: length, qty, optional label.
    kerf: saw blade width in mm. min_leftover: leftovers at least this long are reusable, not scrap.

    Returns patterns (bar, pieces, how many times, leftover), bars used per size, scrap,
    reusable leftovers, efficiency %, and for a single unlimited bar size a proven lower bound
    on the number of bars (if bars used == lower_bound the plan is optimal)."""
    st = [Stock(int(s["length"]), s.get("qty"), s.get("label", "")) for s in stocks]
    pc = [Piece(int(p["length"]), int(p["qty"]), p.get("label", "")) for p in pieces]
    return _plan(st, pc, kerf=kerf, min_leftover=min_leftover).to_dict()


@mcp.tool(structured_output=True)
def minimum_bars(bar_length: int, pieces: list[PieceIn], kerf: int = 0) -> dict:
    """Proven lower bound on how many bars of one size any plan needs. Useful to quote
    material before planning, or to judge how good a plan from elsewhere is."""
    items = [(int(p["length"]), int(p["qty"])) for p in pieces]
    return {"lower_bound": _lb(bar_length, kerf, items)}


def run() -> None:
    mcp.run()


if __name__ == "__main__":
    run()
