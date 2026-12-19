"""Recalculate the Excel model outside Excel and compare it to the Python engine."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import formulas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from config import OUTPUTS, TARGET  # noqa: E402


def main() -> int:
    path = OUTPUTS / f"{TARGET}_valuation_model.xlsx"
    model = formulas.ExcelModel().loads(str(path)).finish()
    sol = model.calculate()

    def cell(sheet: str, ref: str) -> float:
        for k, v in sol.items():
            if k.upper().endswith(f"[{path.name.upper()}]{sheet.upper()}'!{ref}"):
                return float(v.value[0, 0])
        raise KeyError(f"{sheet}!{ref}")

    meta = json.loads((OUTPUTS / "meta.json").read_text())
    checks = {
        "WACC": (cell("Assumptions", "B30"), meta["wacc"]["wacc"]),
        "Enterprise value (Gordon)": (cell("DCF", "B20"), meta["dcf_gordon"]["enterprise_value"]),
        "Per share (Gordon)": (cell("DCF", "B22"), meta["dcf_gordon"]["per_share"]),
        "Per share (exit multiple)": (cell("DCF", "B28"), meta["dcf_exit"]["per_share"]),
        "Accretion / dilution": (cell("Accretion_Dilution", "B28"), meta["deal"]["accretion"]),
        "Break-even synergies": (cell("Accretion_Dilution", "B29"), meta["deal"]["breakeven_synergies"]),
    }
    ok = True
    for name, (xl, py) in checks.items():
        rel = abs(xl - py) / max(abs(py), 1e-12)
        status = "OK" if rel < 1e-6 else "MISMATCH"
        ok &= status == "OK"
        print(f"{name:28s} excel={xl:,.6f} python={py:,.6f} {status}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
