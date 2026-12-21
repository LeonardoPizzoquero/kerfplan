"""Linha de comando / command line.

    cortes plano --barra 6000 --peca 1200x10 --peca 850x25 --serra 3
    cortes plan  --stock 6000 --piece 1200x10 --kerf 3 --json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from cortes.planner import Piece, Plan, Stock, plan_cuts


def _lxq(text: str) -> tuple[int, int | None, str]:
    """'1200x10', '1200x10:montante', '6000' -> (length, qty, label)."""
    label = ""
    if ":" in text:
        text, label = text.split(":", 1)
    if "x" in text.lower():
        a, b = text.lower().split("x", 1)
        return int(a), int(b), label
    return int(text), None, label


def _read_csv(path: str) -> list[Piece]:
    """Columns: comprimento/length, quantidade/qty, [rotulo/label]. Header optional."""
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    delim = ";" if lines and ";" in lines[0] else ","
    rows = list(csv.reader(lines, delimiter=delim))
    pieces = []
    for r in rows:
        if not r or not r[0].strip():
            continue
        try:
            length = int(float(r[0].replace(",", ".")))
        except ValueError:
            continue  # header
        pieces.append(Piece(length, int(r[1]), r[2].strip() if len(r) > 2 else ""))
    return pieces


def _fmt_mm(v: int) -> str:
    return f"{v:,}".replace(",", ".") + " mm"


def _fmt_pieces(pieces: list[int]) -> str:
    return " + ".join(f"{w}×{c}" if c > 1 else f"{w}" for w, c in Counter(pieces).items())


def render(plan: Plan) -> str:
    total = sum(p.count for p in plan.patterns)
    used = ", ".join(f"{n} × {k}" for k, n in plan.bars_used.items())
    out = [
        f"Plano de corte: {total} barras, aproveitamento {plan.efficiency_pct:.1f}%".replace(".", ",", 1),
        f"  Barras usadas: {used}",
        f"  Sucata: {_fmt_mm(plan.scrap_mm)} | sobras reaproveitáveis: {_fmt_mm(plan.reusable_mm)}"
        f" | perda na serra: {_fmt_mm(plan.kerf_mm)}",
    ]
    if plan.lower_bound is not None:
        gap = total - plan.lower_bound
        out.append(f"  Mínimo teórico: {plan.lower_bound} barras"
                   + (" (plano ótimo)" if gap == 0 else f" (no máximo {gap} acima do ótimo)"))
    out.append("")
    out.append(f"{'Qtd':>5}  {'Barra':<12} {'Cortes (mm)':<46} Sobra")
    for p in plan.patterns:
        mark = " (reaproveitar)" if p.reusable else ""
        out.append(f"{p.count:>4}×  {p.stock_label:<12} {_fmt_pieces(p.pieces):<46} {p.leftover}{mark}")
    return "\n".join(out)


def write_csv(plan: Plan, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["repeticoes", "barra", "cortes_mm", "sobra_mm", "reaproveitar"])
        for p in plan.patterns:
            w.writerow([p.count, p.stock_label, " + ".join(map(str, p.pieces)), p.leftover, "sim" if p.reusable else "nao"])


def cmd_plan(args) -> int:
    stocks = []
    for s in args.barra:
        length, qty, label = _lxq(s)
        stocks.append(Stock(length, qty, label or (f"{length}" if qty is None else f"retalho {length}")))
    for s in args.retalho or []:
        length, qty, label = _lxq(s)
        stocks.append(Stock(length, qty or 1, label or f"retalho {length}"))
    pieces = [Piece(*_lxq(p)[:2], _lxq(p)[2]) for p in args.peca or []]
    if args.csv:
        pieces += _read_csv(args.csv)
    if not pieces:
        print("erro: informe peças com --peca 1200x10 ou --csv arquivo.csv", file=sys.stderr)
        return 2
    try:
        plan = plan_cuts(stocks, pieces, kerf=args.serra, min_leftover=args.sobra_min)
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    if args.csv_out:
        write_csv(plan, args.csv_out)
    print(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2) if args.json else render(plan))
    return 0


def cmd_mcp(args) -> int:
    from cortes.mcp_server import run

    run()
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="cortes", description="Planos de corte de barras, tubos e perfis / 1D cutting plans")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plano", aliases=["plan"], help="gerar plano de corte / build a cutting plan")
    p.add_argument("--barra", "--stock", action="append", required=True,
                   help="tamanho da barra em mm (ilimitada), ou CxQ para estoque limitado. Repetível")
    p.add_argument("--retalho", "--offcut", action="append", help="retalho em estoque CxQ (usado primeiro). Repetível")
    p.add_argument("--peca", "--piece", action="append", help="peça CxQ[:rótulo], ex. 1200x10:montante. Repetível")
    p.add_argument("--csv", help="arquivo CSV com comprimento;quantidade;rótulo")
    p.add_argument("--serra", "--kerf", type=int, default=0, help="espessura da serra em mm (padrão 0)")
    p.add_argument("--sobra-min", "--min-leftover", type=int, default=0,
                   help="sobras a partir deste tamanho voltam ao estoque (não são sucata)")
    p.add_argument("--csv-out", help="salvar o plano em CSV para a produção")
    p.add_argument("--json", action="store_true", help="saída JSON (para agentes e integrações)")
    p.set_defaults(fn=cmd_plan)
    sub.add_parser("mcp", help="servidor MCP (stdio)").set_defaults(fn=cmd_mcp)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # accents and × survive Windows pipes
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
