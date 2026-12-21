import json
from pathlib import Path

import pytest

from kerfplan.cli import (
    InputError,
    main,
    parse_length_spec,
    parse_panel_spec,
    parse_sheet_spec,
    read_pieces_csv,
)
from kerfplan.i18n import Messages, resolve_language
from kerfplan.sheets import Panel


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("6000", (6000, None, "")),
        ("1200x10", (1200, 10, "")),
        ("1200X10:post", (1200, 10, "post")),
    ],
)
def test_parse_length_spec(spec: str, expected: tuple[int, int | None, str]) -> None:
    assert parse_length_spec(spec) == expected


@pytest.mark.parametrize("spec", ["abc", "12x", "0x3", "100x0", "-5"])
def test_parse_length_spec_rejects_bad_input(spec: str) -> None:
    with pytest.raises(InputError):
        parse_length_spec(spec)


def test_plan_text_output_in_english(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(
        capsys, "plan", "--stock", "6000", "--piece", "1200x10", "--piece", "850x25", "--kerf", "3"
    )
    assert code == 0
    assert out.startswith("Cutting plan:")
    assert "Proven minimum" in out


def test_plan_text_output_in_portuguese(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "plan", "--stock", "6000", "--piece", "2500x3", "--lang", "pt-BR")
    assert code == 0
    assert out.startswith("Plano de corte:")
    assert "Barras usadas" in out


def test_language_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KERFPLAN_LANG", "pt-BR")
    assert resolve_language(None) == "pt-BR"
    assert resolve_language("en") == "en"


def test_number_formatting_per_language() -> None:
    assert Messages("en").mm(1970) == "1,970 mm"
    assert Messages("pt-BR").mm(1970) == "1.970 mm"
    assert Messages("pt-BR").percent(95.61) == "95,6%"
    with pytest.raises(ValueError, match="unsupported language"):
        Messages("fr")


def test_plan_json_output(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "plan", "--stock", "6000", "--piece", "1200x10", "--json")
    data = json.loads(out)
    assert code == 0
    assert data["lower_bound"] <= sum(p["count"] for p in data["patterns"])


def test_offcuts_and_reusable_leftovers(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(
        capsys, "plan", "--stock", "6000", "--offcut", "2400x2", "--piece", "2300x2", "--piece", "430x1",
        "--min-leftover", "300", "--json",
    )  # fmt: skip
    data = json.loads(out)
    assert code == 0
    assert data["bars_used"].get("offcut 2400") == 2


def test_csv_in_and_out(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    order = tmp_path / "order.csv"
    order.write_text("length;quantity;label\n1200;10;post\n850;5;rail\n", encoding="utf-8")
    assert [(p.length, p.qty, p.label) for p in read_pieces_csv(order)] == [
        (1200, 10, "post"),
        (850, 5, "rail"),
    ]

    out_csv = tmp_path / "plan.csv"
    code, _, _ = run(capsys, "plan", "--stock", "6000", "--pieces-csv", str(order), "--csv-out", str(out_csv))
    assert code == 0
    lines = out_csv.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "count,stock,cuts_mm,leftover_mm,reusable"
    assert len(lines) > 1


def test_bound_command(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "bound", "--stock", "6000", "--piece", "2000x6", "--json")
    assert code == 0
    assert json.loads(out) == {"stock_length": 6000, "lower_bound": 2}


@pytest.mark.parametrize(
    "argv",
    [
        ["plan", "--stock", "6000"],
        ["plan", "--stock", "3000", "--piece", "3500x1"],
        ["plan", "--stock", "6000", "--piece", "nonsense"],
        ["bound", "--stock", "6000"],
        ["sheets", "--sheet", "2750x1850"],
        ["sheets", "--sheet", "2750", "--panel", "100x100x1"],
        ["sheets", "--sheet", "1000x500", "--panel", "1200x100x1"],
        ["sheets", "--sheet", "1000x500", "--panel", "100x100x1:a:sideways"],
        ["sheet-bound", "--sheet", "1000x500"],
    ],
)
def test_errors_exit_with_code_2(capsys: pytest.CaptureFixture[str], argv: list[str]) -> None:
    code, _, err = run(capsys, *argv)
    assert code == 2
    assert err.startswith("error:")


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("700x550", Panel(700, 550, 1)),
        ("700x550x8", Panel(700, 550, 8)),
        ("700x550x8:side", Panel(700, 550, 8, "side")),
        ("700X396x4:door:grain", Panel(700, 396, 4, "door", rotate=False)),
    ],
)
def test_parse_panel_spec(spec: str, expected: Panel) -> None:
    assert parse_panel_spec(spec) == expected


@pytest.mark.parametrize("spec", ["700", "axb", "700x0x1", "1x2x3x4", "700x550x1:x:flip"])
def test_parse_panel_spec_rejects_bad_input(spec: str) -> None:
    with pytest.raises(InputError):
        parse_panel_spec(spec)


def test_parse_sheet_spec() -> None:
    assert parse_sheet_spec("2750x1850") == (2750, 1850)
    for bad in ("2750", "0x10", "ax1"):
        with pytest.raises(InputError):
            parse_sheet_spec(bad)


def test_sheets_text_output_in_both_languages(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["sheets", "--sheet", "2000x1000", "--panel", "1000x500x5:q"]
    code, out, _ = run(capsys, *args)
    assert code == 0
    assert "2 sheets of 2000×1000 mm" in out
    assert "this plan is optimal" in out
    assert "1000×500 (q) ×4" in out
    code, out, _ = run(capsys, *args, "--lang", "pt-BR")
    assert "2 chapas de 2000×1000 mm" in out
    assert "maior retalho: 1500×1000" in out


def test_sheets_json_csv_and_grain(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    order = tmp_path / "panels.csv"
    order.write_text("largura;altura;qtd;nome;veio\n1000;400;3;l;sim\n", encoding="utf-8")
    out_csv = tmp_path / "plan.csv"
    code, out, _ = run(
        capsys,
        "sheets",
        "--sheet",
        "1200x1000",
        "--panels-csv",
        str(order),
        "--json",
        "--csv-out",
        str(out_csv),
    )
    assert code == 0
    plan = json.loads(out)
    assert plan["sheets_used"] == 2  # grain-locked: two per sheet, not three
    assert all(not p["rotated"] for layout in plan["layouts"] for p in layout["placements"])
    rows = out_csv.read_text(encoding="utf-8").splitlines()
    assert rows[0] == "layout,sheets,x_mm,y_mm,width_mm,height_mm,rotated,label"
    assert len(rows) == 1 + 3
    code, out, _ = run(
        capsys, "sheets", "--sheet", "1200x1000", "--panel", "1000x400x3", "--no-rotate", "--json"
    )
    assert json.loads(out)["sheets_used"] == 2


def test_sheet_bound_command(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "sheet-bound", "--sheet", "2000x1000", "--panel", "1100x600x3", "--json")
    assert code == 0
    assert json.loads(out) == {"sheet_width": 2000, "sheet_height": 1000, "lower_bound": 3}
    code, out, _ = run(
        capsys, "sheet-bound", "--sheet", "2000x1000", "--panel", "1100x600x3", "--lang", "pt-BR"
    )
    assert "Mínimo comprovado: 3 chapas de 2000×1000 mm" in out


def test_counts_are_singular_for_one(capsys: pytest.CaptureFixture[str]) -> None:
    _, out, _ = run(capsys, "sheets", "--sheet", "2000x1000", "--panel", "1000x500")
    assert "1 sheet of 2000×1000 mm" in out
    assert "Proven minimum: 1 sheet (" in out
    _, out, _ = run(capsys, "plan", "--stock", "6000", "--piece", "1000x2", "--lang", "pt-BR")
    assert "Plano de corte: 1 barra," in out
    assert "Mínimo comprovado: 1 barra (" in out
    _, out, _ = run(capsys, "bound", "--stock", "6000", "--piece", "1000x2")
    assert "Proven minimum: 1 bar of 6000 mm" in out
    msg = Messages("pt-BR")
    assert (msg.count(1, "sheet"), msg.count(1200, "bar")) == ("1 chapa", "1.200 barras")
