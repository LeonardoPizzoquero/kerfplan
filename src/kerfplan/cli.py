"""Command-line interface.

kerfplan plan --stock 6000 --piece 1200x10 --piece 850x25 --kerf 3
kerfplan plan --stock 6000 --pieces-csv order.csv --lang pt-BR
kerfplan bound --stock 6000 --piece 1200x10 --kerf 3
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
        msg.t("title", bars=total, efficiency=msg.percent(plan.efficiency_pct)),
        msg.t("bars_used", summary=summary),
        msg.t(
            "waste", scrap=msg.mm(plan.scrap_mm), reusable=msg.mm(plan.reusable_mm), kerf=msg.mm(plan.kerf_mm)
        ),
    ]
    if plan.lower_bound is not None:
        gap = total - plan.lower_bound
        key = "bound_optimal" if gap == 0 else "bound_gap"
        lines.append(msg.t(key, bound=plan.lower_bound, gap=gap))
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
    print(json.dumps(data) if args.json else msg.t("minimum_bars", bound=bound, length=length))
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
        prog="kerfplan", description="Cutting plans for bars, tubes and profiles."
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
