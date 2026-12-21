"""Command-line interface.

kerfplan plan --stock 6000 --piece 1200x10 --piece 850x25 --kerf 3
kerfplan plan --stock 6000 --pieces-csv order.csv --lang pt-BR
kerfplan bound --stock 6000 --piece 1200x10 --kerf 3
kerfplan sheets --sheet 2750x1850 --panel 700x550x8:side --panel 700x396x8:door:grain --kerf 4 --trim 10
kerfplan mcp
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from kerfplan.algorithms import lower_bound
from kerfplan.i18n import LANGUAGES, Messages, resolve_language
from kerfplan.planner import Piece, Plan, Stock, plan_cuts
from kerfplan.sheets import Panel, SheetPlan, lower_bound_sheets, plan_sheets


class InputError(ValueError):
    """Invalid command-line input."""


def parse_length_spec(spec: str) -> tuple[int, int | None, str]:
    """Parse 'LENGTH', 'LENGTHxQTY' or 'LENGTHxQTY:label' into (length, qty, label)."""
    text, _, label = spec.partition(":")
    length_text, sep, qty_text = text.lower().partition("x")
    try:
        length = int(length_text)
        qty = int(qty_text) if sep else None
    except ValueError as exc:
        raise InputError(f"invalid size {spec!r}; expected LENGTH or LENGTHxQTY, e.g. 1200x10") from exc
    if length <= 0 or (qty is not None and qty <= 0):
        raise InputError(f"invalid size {spec!r}; length and quantity must be positive")
    return length, qty, label


def read_pieces_csv(path: Path) -> list[Piece]:
    """Read pieces from a CSV with columns length, quantity and an optional label.

    The delimiter (comma or semicolon) is detected, and a header row is optional.
    """
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    delimiter = ";" if lines and ";" in lines[0] else ","
    pieces = []
    for row in csv.reader(lines, delimiter=delimiter):
        if len(row) < 2 or not row[0].strip():
            continue
        try:
            length = int(float(row[0].replace(",", ".")))
            qty = int(row[1])
        except ValueError:
            continue  # header row
        pieces.append(Piece(length, qty, row[2].strip() if len(row) > 2 else ""))
    return pieces


def format_pieces(pieces: Sequence[int]) -> str:
    return " + ".join(f"{w}×{c}" if c > 1 else f"{w}" for w, c in Counter(pieces).items())


def render_plan(plan: Plan, msg: Messages) -> str:
    total = sum(p.count for p in plan.patterns)
    summary = ", ".join(f"{count} × {name}" for name, count in plan.bars_used.items())
    lines = [
        msg.t("title", bars=msg.count(total, "bar"), efficiency=msg.percent(plan.efficiency_pct)),
        msg.t("bars_used", summary=summary),
        msg.t(
            "waste", scrap=msg.mm(plan.scrap_mm), reusable=msg.mm(plan.reusable_mm), kerf=msg.mm(plan.kerf_mm)
        ),
    ]
    if plan.lower_bound is not None:
        gap = total - plan.lower_bound
        key = "bound_optimal" if gap == 0 else "bound_gap"
        lines.append(msg.t(key, bound=msg.count(plan.lower_bound, "bar"), gap=gap))
    lines.append("")
    lines.append(
        msg.t(
            "header",
            count=msg.t("col_count"),
            stock=msg.t("col_stock"),
            cuts=msg.t("col_cuts"),
            leftover=msg.t("col_leftover"),
        )
    )
    for p in plan.patterns:
        mark = msg.t("reusable_mark") if p.reusable else ""
        lines.append(f"{p.count:>4}×  {p.stock_label:<14} {format_pieces(p.pieces):<46} {p.leftover}{mark}")
    return "\n".join(lines)


def plan_to_csv(plan: Plan, msg: Messages) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=msg.csv_delimiter, lineterminator="\n")
    writer.writerow(msg.t("csv_header").split(msg.csv_delimiter))
    for p in plan.patterns:
        writer.writerow(
            [
                p.count,
                p.stock_label,
                " + ".join(map(str, p.pieces)),
                p.leftover,
                msg.t("yes") if p.reusable else msg.t("no"),
            ]
        )
    return buf.getvalue()


def parse_sheet_spec(spec: str) -> tuple[int, int]:
    """Parse 'WIDTHxHEIGHT' into (width, height)."""
    parts = spec.lower().split("x")
    try:
        width, height = (int(v) for v in parts)
    except ValueError as exc:
        raise InputError(f"invalid sheet {spec!r}; expected WIDTHxHEIGHT, e.g. 2750x1850") from exc
    if width <= 0 or height <= 0:
        raise InputError(f"invalid sheet {spec!r}; width and height must be positive")
    return width, height


def parse_panel_spec(spec: str) -> Panel:
    """Parse 'WxH', 'WxHxQTY', 'WxHxQTY:label' or 'WxHxQTY:label:grain' (grain = no rotation)."""
    size, _, rest = spec.partition(":")
    label, _, flag = rest.partition(":")
    parts = size.lower().split("x")
    try:
        numbers = [int(v) for v in parts]
    except ValueError as exc:
        raise InputError(f"invalid panel {spec!r}; expected WIDTHxHEIGHTxQTY, e.g. 700x550x4") from exc
    if len(numbers) not in (2, 3) or min(numbers) <= 0:
        raise InputError(f"invalid panel {spec!r}; expected positive WIDTHxHEIGHTxQTY, e.g. 700x550x4")
    if flag and flag.lower() != "grain":
        raise InputError(f"invalid panel {spec!r}; the only flag after the label is 'grain'")
    qty = numbers[2] if len(numbers) == 3 else 1
    return Panel(numbers[0], numbers[1], qty, label, rotate=not flag)


def read_panels_csv(path: Path) -> list[Panel]:
    """Read panels from a CSV with columns width, height, quantity, optional label and an
    optional grain column (yes/sim/1/true = keep the orientation). Header row optional."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    delimiter = ";" if lines and ";" in lines[0] else ","
    panels = []
    for row in csv.reader(lines, delimiter=delimiter):
        if len(row) < 3 or not row[0].strip():
            continue
        try:
            width, height, qty = (int(float(v.replace(",", "."))) for v in row[:3])
        except ValueError:
            continue  # header row
        label = row[3].strip() if len(row) > 3 else ""
        grain = len(row) > 4 and row[4].strip().lower() in {"yes", "sim", "1", "true", "grain"}
        panels.append(Panel(width, height, qty, label, rotate=not grain))
    return panels


def _panel_name(width: int, height: int, label: str) -> str:
    return f"{width}×{height}" + (f" ({label})" if label else "")


def render_sheets(plan: SheetPlan, msg: Messages) -> str:
    size = f"{plan.sheet_width}×{plan.sheet_height}"
    lines = [
        msg.t(
            "sheets_title",
            sheets=msg.count(plan.sheets_used, "sheet"),
            size=size,
            efficiency=msg.percent(plan.efficiency_pct),
        )
    ]
    gap = plan.sheets_used - plan.lower_bound
    key = "sheets_bound_optimal" if gap == 0 else "sheets_bound_gap"
    lines += [msg.t(key, bound=msg.count(plan.lower_bound, "sheet"), gap=gap), ""]
    for layout in plan.layouts:
        counts = Counter(
            _panel_name(*((p.height, p.width) if p.rotated else (p.width, p.height)), p.label)
            for p in layout.placements
        )
        panels = " + ".join(f"{name} ×{n}" if n > 1 else name for name, n in counts.items())
        lines.append(msg.t("sheets_layout", count=layout.count, panels=panels))
        w, h = layout.largest_offcut
        if w and h:
            lines.append(msg.t("sheets_offcut", offcut=f"{w}×{h}"))
    return "\n".join(lines)


def sheets_to_csv(plan: SheetPlan, msg: Messages) -> str:
    """One row per panel position, for the saw operator."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=msg.csv_delimiter, lineterminator="\n")
    writer.writerow(msg.t("sheets_csv_header").split(msg.csv_delimiter))
    for number, layout in enumerate(plan.layouts, start=1):
        for p in layout.placements:
            rotated = msg.t("yes") if p.rotated else msg.t("no")
            writer.writerow([number, layout.count, p.x, p.y, p.width, p.height, rotated, p.label])
    return buf.getvalue()


def _collect_stocks(args: argparse.Namespace, msg: Messages) -> list[Stock]:
    stocks = []
    for spec in args.stock:
        length, qty, label = parse_length_spec(spec)
        stocks.append(Stock(length, qty, label or str(length)))
    for spec in args.offcut or []:
        length, qty, label = parse_length_spec(spec)
        stocks.append(Stock(length, qty or 1, label or msg.t("offcut_label", length=length)))
    return stocks


def _collect_pieces(args: argparse.Namespace) -> list[Piece]:
    pieces = []
    for spec in args.piece or []:
        length, qty, label = parse_length_spec(spec)
        pieces.append(Piece(length, qty or 1, label))
    if args.pieces_csv:
        pieces += read_pieces_csv(Path(args.pieces_csv))
    return pieces


def cmd_plan(args: argparse.Namespace, msg: Messages) -> int:
    pieces = _collect_pieces(args)
    if not pieces:
        print(msg.t("error_no_pieces"), file=sys.stderr)
        return 2
    plan = plan_cuts(_collect_stocks(args, msg), pieces, kerf=args.kerf, min_leftover=args.min_leftover)
    if args.csv_out:
        Path(args.csv_out).write_text(plan_to_csv(plan, msg), encoding="utf-8")
    print(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2) if args.json else render_plan(plan, msg))
    return 0


def cmd_bound(args: argparse.Namespace, msg: Messages) -> int:
    pieces = _collect_pieces(args)
    if not pieces:
        print(msg.t("error_no_pieces"), file=sys.stderr)
        return 2
    length, _, _ = parse_length_spec(args.stock)
    bound = lower_bound(length, args.kerf, [(p.length, p.qty) for p in pieces])
    data = {"stock_length": length, "lower_bound": bound}
    print(
        json.dumps(data) if args.json else msg.t("minimum_bars", bound=msg.count(bound, "bar"), length=length)
    )
    return 0


def _collect_panels(args: argparse.Namespace) -> list[Panel]:
    panels = [parse_panel_spec(spec) for spec in args.panel or []]
    if args.panels_csv:
        panels += read_panels_csv(Path(args.panels_csv))
    if args.no_rotate:
        panels = [Panel(p.width, p.height, p.qty, p.label, rotate=False) for p in panels]
    return panels


def cmd_sheets(args: argparse.Namespace, msg: Messages) -> int:
    panels = _collect_panels(args)
    if not panels:
        print(msg.t("error_no_panels"), file=sys.stderr)
        return 2
    width, height = parse_sheet_spec(args.sheet)
    plan = plan_sheets(width, height, panels, kerf=args.kerf, trim=args.trim)
    if args.csv_out:
        Path(args.csv_out).write_text(sheets_to_csv(plan, msg), encoding="utf-8")
    print(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2) if args.json else render_sheets(plan, msg))
    return 0


def cmd_sheet_bound(args: argparse.Namespace, msg: Messages) -> int:
    panels = _collect_panels(args)
    if not panels:
        print(msg.t("error_no_panels"), file=sys.stderr)
        return 2
    width, height = parse_sheet_spec(args.sheet)
    bound = lower_bound_sheets(width, height, panels, kerf=args.kerf, trim=args.trim)
    data = {"sheet_width": width, "sheet_height": height, "lower_bound": bound}
    print(
        json.dumps(data)
        if args.json
        else msg.t("minimum_sheets", bound=msg.count(bound, "sheet"), size=f"{width}×{height}")
    )
    return 0


def cmd_mcp(args: argparse.Namespace, msg: Messages) -> int:
    from kerfplan.mcp_server import run  # noqa: PLC0415 - mcp is an optional dependency

    run()
    return 0


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--piece",
        action="append",
        metavar="LENxQTY[:LABEL]",
        help="piece to cut, e.g. 1200x10:post (repeatable)",
    )
    p.add_argument(
        "--pieces-csv", metavar="FILE", help="CSV with length, quantity and optional label columns"
    )
    p.add_argument("--kerf", type=int, default=0, help="saw blade width in mm (default: 0)")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--lang", choices=LANGUAGES, help="output language (default: $KERFPLAN_LANG or en)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kerfplan", description="Cutting plans for bars, tubes, profiles and sheets."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="build a cutting plan")
    plan.add_argument(
        "--stock",
        action="append",
        required=True,
        metavar="LEN[xQTY]",
        help="bar length in mm, unlimited; LENxQTY for limited stock (repeatable)",
    )
    plan.add_argument(
        "--offcut",
        action="append",
        metavar="LENxQTY",
        help="offcuts already on the rack, used first when equally good (repeatable)",
    )
    plan.add_argument(
        "--min-leftover",
        type=int,
        default=0,
        help="leftovers at least this long are kept as stock, not counted as scrap",
    )
    plan.add_argument("--csv-out", metavar="FILE", help="also write the plan as CSV for the shop floor")
    _add_common(plan)
    plan.set_defaults(handler=cmd_plan)

    bound = sub.add_parser("bound", help="proven minimum number of bars for an order")
    bound.add_argument("--stock", required=True, metavar="LEN", help="bar length in mm")
    _add_common(bound)
    bound.set_defaults(handler=cmd_bound)

    def add_sheet_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--sheet", required=True, metavar="WxH", help="sheet size in mm, e.g. 2750x1850")
        p.add_argument(
            "--panel",
            action="append",
            metavar="WxHxQTY[:LABEL[:grain]]",
            help="panel to cut, e.g. 700x396x8:door:grain; 'grain' keeps its orientation (repeatable)",
        )
        p.add_argument(
            "--panels-csv", metavar="FILE", help="CSV with width, height, quantity, label and grain columns"
        )
        p.add_argument("--no-rotate", action="store_true", help="keep the orientation of every panel (grain)")
        p.add_argument("--kerf", type=int, default=0, help="saw blade width in mm (default: 0)")
        p.add_argument("--trim", type=int, default=0, help="edge trimmed off every side of a sheet, in mm")
        p.add_argument("--json", action="store_true", help="machine-readable output")
        p.add_argument("--lang", choices=LANGUAGES, help="output language (default: $KERFPLAN_LANG or en)")

    sheets = sub.add_parser("sheets", help="build a 2D cutting plan for sheets (guillotine cuts)")
    add_sheet_args(sheets)
    sheets.add_argument("--csv-out", metavar="FILE", help="also write every panel position as CSV")
    sheets.set_defaults(handler=cmd_sheets)

    sheet_bound = sub.add_parser("sheet-bound", help="proven minimum number of sheets for an order")
    add_sheet_args(sheet_bound)
    sheet_bound.set_defaults(handler=cmd_sheet_bound)

    mcp = sub.add_parser("mcp", help="run the MCP server over stdio")
    mcp.set_defaults(handler=cmd_mcp, lang=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # keep accents and × intact on Windows pipes
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    msg = Messages(resolve_language(args.lang))
    try:
        return int(args.handler(args, msg))
    except (InputError, ValueError) as exc:
        print(msg.t("error", message=exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
