import json
from pathlib import Path

import pytest

from kerfplan.cli import InputError, main, parse_length_spec, read_pieces_csv
from kerfplan.i18n import Messages, resolve_language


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
    ],
)
def test_errors_exit_with_code_2(capsys: pytest.CaptureFixture[str], argv: list[str]) -> None:
    code, _, err = run(capsys, *argv)
    assert code == 2
    assert err.startswith("error:")
