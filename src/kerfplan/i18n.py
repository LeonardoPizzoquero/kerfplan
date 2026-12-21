"""User-facing messages for the CLI, in English (default) and Brazilian Portuguese."""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_LANG = "en"
ENV_VAR = "KERFPLAN_LANG"

MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "bar_one": "bar",
        "bar_other": "bars",
        "sheet_one": "sheet",
        "sheet_other": "sheets",
        "title": "Cutting plan: {bars}, {efficiency} of the material used",
        "bars_used": "  Bars used: {summary}",
        "waste": "  Scrap: {scrap} | reusable leftovers: {reusable} | lost to the saw: {kerf}",
        "bound_optimal": "  Proven minimum: {bound} (this plan is optimal)",
        "bound_gap": "  Proven minimum: {bound} (this plan is at most {gap} above optimal)",
        "header": "{count:>5}  {stock:<14} {cuts:<46} {leftover}",
        "col_count": "Qty",
        "col_stock": "Bar",
        "col_cuts": "Cuts (mm)",
        "col_leftover": "Leftover",
        "reusable_mark": " (keep)",
        "offcut_label": "offcut {length}",
        "minimum_bars": "Proven minimum: {bound} of {length} mm",
        "error_no_pieces": "error: no pieces given; use --piece LENGTHxQTY or --pieces-csv FILE",
        "error": "error: {message}",
        "csv_header": "count,stock,cuts_mm,leftover_mm,reusable",
        "yes": "yes",
        "no": "no",
        "sheets_title": "Cutting plan: {sheets} of {size} mm, {efficiency} of the material used",
        "sheets_bound_optimal": "  Proven minimum: {bound} (this plan is optimal)",
        "sheets_bound_gap": "  Proven minimum: {bound} (this plan is at most {gap} above optimal)",
        "sheets_layout": "{count:>4}×  {panels}",
        "sheets_offcut": "       largest offcut: {offcut}",
        "minimum_sheets": "Proven minimum: {bound} of {size} mm",
        "error_no_panels": "error: no panels given; use --panel WIDTHxHEIGHTxQTY or --panels-csv FILE",
        "sheets_csv_header": "layout,sheets,x_mm,y_mm,width_mm,height_mm,rotated,label",
    },
    "pt-BR": {
        "bar_one": "barra",
        "bar_other": "barras",
        "sheet_one": "chapa",
        "sheet_other": "chapas",
        "title": "Plano de corte: {bars}, aproveitamento de {efficiency}",
        "bars_used": "  Barras usadas: {summary}",
        "waste": "  Sucata: {scrap} | sobras reaproveitáveis: {reusable} | perda na serra: {kerf}",
        "bound_optimal": "  Mínimo comprovado: {bound} (este plano é ótimo)",
        "bound_gap": "  Mínimo comprovado: {bound} (este plano está no máximo {gap} acima do ótimo)",
        "header": "{count:>5}  {stock:<14} {cuts:<46} {leftover}",
        "col_count": "Qtd",
        "col_stock": "Barra",
        "col_cuts": "Cortes (mm)",
        "col_leftover": "Sobra",
        "reusable_mark": " (reaproveitar)",
        "offcut_label": "retalho {length}",
        "minimum_bars": "Mínimo comprovado: {bound} de {length} mm",
        "error_no_pieces": (
            "erro: nenhuma peça informada; use --piece COMPRIMENTOxQTD ou --pieces-csv ARQUIVO"
        ),
        "error": "erro: {message}",
        "csv_header": "quantidade;barra;cortes_mm;sobra_mm;reaproveitar",
        "yes": "sim",
        "no": "nao",
        "sheets_title": "Plano de corte: {sheets} de {size} mm, aproveitamento de {efficiency}",
        "sheets_bound_optimal": "  Mínimo comprovado: {bound} (este plano é ótimo)",
        "sheets_bound_gap": ("  Mínimo comprovado: {bound} (este plano está no máximo {gap} acima do ótimo)"),
        "sheets_layout": "{count:>4}×  {panels}",
        "sheets_offcut": "       maior retalho: {offcut}",
        "minimum_sheets": "Mínimo comprovado: {bound} de {size} mm",
        "error_no_panels": (
            "erro: nenhuma peça informada; use --panel LARGURAxALTURAxQTD ou --panels-csv ARQUIVO"
        ),
        "sheets_csv_header": "plano;chapas;x_mm;y_mm;largura_mm;altura_mm;girada;nome",
    },
}

LANGUAGES = tuple(MESSAGES)


@dataclass(frozen=True)
class Messages:
    """Message catalog plus number formatting for one language."""

    lang: str = DEFAULT_LANG

    def __post_init__(self) -> None:
        if self.lang not in MESSAGES:
            raise ValueError(f"unsupported language {self.lang!r}; choose one of {', '.join(LANGUAGES)}")

    def t(self, key: str, **values: object) -> str:
        return MESSAGES[self.lang][key].format(**values)

    def count(self, n: int, unit: str) -> str:
        """``n`` followed by ``unit`` ("bar" or "sheet") in the right number: 1 bar, 2 bars."""
        return f"{self.number(n)} {MESSAGES[self.lang][f'{unit}_one' if n == 1 else f'{unit}_other']}"

    @property
    def csv_delimiter(self) -> str:
        return ";" if self.lang == "pt-BR" else ","

    def number(self, value: float, decimals: int = 0) -> str:
        text = f"{value:,.{decimals}f}"
        if self.lang == "pt-BR":
            text = text.replace(",", "_").replace(".", ",").replace("_", ".")
        return text

    def mm(self, value: int) -> str:
        return f"{self.number(value)} mm"

    def percent(self, value: float) -> str:
        return f"{self.number(value, 1)}%"


def resolve_language(cli_value: str | None) -> str:
    """CLI flag first, then the KERFPLAN_LANG environment variable, then English."""
    return cli_value or os.environ.get(ENV_VAR) or DEFAULT_LANG
