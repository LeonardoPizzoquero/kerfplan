"""MCP server: lets an AI agent build cutting plans for a user, e.g. a small
metal or furniture shop asking "how do I cut this order with the least waste?"."""

from __future__ import annotations

from typing import Any, NotRequired

from mcp.server import MCPServer
from typing_extensions import TypedDict  # pydantic rejects typing.TypedDict on Python < 3.12

from kerfplan.algorithms import lower_bound
from kerfplan.planner import Piece, Stock
from kerfplan.planner import plan_cuts as build_plan
from kerfplan.sheets import Panel, lower_bound_sheets, plan_sheets

mcp = MCPServer("kerfplan")


class StockInput(TypedDict):
    length: int
    qty: NotRequired[int | None]
    label: NotRequired[str]


class PieceInput(TypedDict):
    length: int
    qty: int
    label: NotRequired[str]


@mcp.tool(structured_output=True)
def plan_cuts(
    stocks: list[StockInput], pieces: list[PieceInput], kerf: int = 0, min_leftover: int = 0
) -> dict[str, Any]:
    """Build a 1D cutting plan (bars, tubes, profiles, timber, rolls by width). Lengths are integers in mm.

    stocks: bar sizes available. qty null/omitted = unlimited (new bars to buy);
            a number = limited inventory, e.g. offcuts on the rack (used first when equally good).
    pieces: what must be cut: length, qty, optional label.
    kerf: saw blade width in mm. min_leftover: leftovers at least this long are reusable, not scrap.

    Returns the patterns (bar, pieces, how many times, leftover), bars used per size, scrap,
    reusable leftovers, efficiency %, and for a single unlimited bar size a proven lower bound
    on the number of bars (bars used == lower_bound means the plan is optimal)."""
    stock_list = [Stock(s["length"], s.get("qty"), s.get("label", "")) for s in stocks]
    piece_list = [Piece(p["length"], p["qty"], p.get("label", "")) for p in pieces]
    return build_plan(stock_list, piece_list, kerf=kerf, min_leftover=min_leftover).to_dict()


@mcp.tool(structured_output=True)
def minimum_bars(bar_length: int, pieces: list[PieceInput], kerf: int = 0) -> dict[str, int]:
    """Proven lower bound on how many bars of one size any plan needs. Useful to quote
    material before planning, or to judge a plan made elsewhere."""
    order = [(p["length"], p["qty"]) for p in pieces]
    return {"lower_bound": lower_bound(bar_length, kerf, order)}


class PanelInput(TypedDict):
    width: int
    height: int
    qty: int
    label: NotRequired[str]
    rotate: NotRequired[bool]


def _panels(panels: list[PanelInput]) -> list[Panel]:
    return [
        Panel(p["width"], p["height"], p["qty"], p.get("label", ""), p.get("rotate", True)) for p in panels
    ]


@mcp.tool(structured_output=True)
def plan_sheet_cuts(
    sheet_width: int, sheet_height: int, panels: list[PanelInput], kerf: int = 0, trim: int = 0
) -> dict[str, Any]:
    """Build a 2D cutting plan for sheets (MDF, plywood, steel, glass) with guillotine cuts,
    as on a panel saw. Sizes are integers in mm.

    panels: what must be cut: width, height, qty, optional label, and rotate=false when the
            grain (or a pattern) fixes the panel's orientation.
    kerf: saw blade width in mm. trim: edge cut off every side of a sheet (damaged edges).

    Returns each distinct sheet layout (panel positions from the sheet corner, how many sheets
    are cut that way, the largest offcut left), sheets used, a proven lower bound on sheets
    (sheets_used == lower_bound means optimal) and efficiency %."""
    return plan_sheets(sheet_width, sheet_height, _panels(panels), kerf=kerf, trim=trim).to_dict()


@mcp.tool(structured_output=True)
def minimum_sheets(
    sheet_width: int, sheet_height: int, panels: list[PanelInput], kerf: int = 0, trim: int = 0
) -> dict[str, int]:
    """Proven lower bound on how many sheets any plan needs, to quote material before planning."""
    return {
        "lower_bound": lower_bound_sheets(sheet_width, sheet_height, _panels(panels), kerf=kerf, trim=trim)
    }


def run() -> None:
    mcp.run()


if __name__ == "__main__":
    run()
