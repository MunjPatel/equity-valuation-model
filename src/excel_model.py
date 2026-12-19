"""Formula-driven Excel model: change an assumption and the DCF, comps, and merger math recalculate in Excel."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from dcf import DCFInputs

BLUE = Font(color="0000FF")  # banker convention: hard-coded inputs in blue
BOLD = Font(bold=True)
HDR = PatternFill("solid", fgColor="1F3A5F")
HDR_FONT = Font(color="FFFFFF", bold=True)
OUT_FILL = PatternFill("solid", fgColor="E8F1FB")
THIN = Border(top=Side(style="thin"))
YEAR_COLS = ["C", "D", "E", "F", "G"]


def _hdr(ws, row: int, labels: list[str], start_col: int = 1) -> None:
    for i, lab in enumerate(labels):
        c = ws.cell(row=row, column=start_col + i, value=lab)
        c.fill, c.font = HDR, HDR_FONT
        c.alignment = Alignment(horizontal="center")


def _input(ws, ref: str, value, fmt: str) -> None:
    ws[ref] = value
    ws[ref].font = BLUE
    ws[ref].number_format = fmt


def build_workbook(path: Path, *, inp: DCFInputs, ticker: str, hist: pd.DataFrame, comps: pd.DataFrame,
                   sens: pd.DataFrame, merger_inputs: dict, python_check: dict) -> None:
    wb = Workbook()

    # ── Assumptions ────────────────────────────────────────────────────────────
    a = wb.active
    a.title = "Assumptions"
    a["A1"] = f"{ticker} DCF assumptions (blue = input)"
    a["A1"].font = Font(bold=True, size=13)
    rows = [
        ("Base-year revenue ($)", inp.base_revenue, "#,##0"),
        ("Tax rate", inp.tax_rate, "0.0%"),
        ("D&A % revenue", inp.da_pct, "0.0%"),
        ("Capex % revenue (PP&E + capitalized software)", inp.capex_pct, "0.0%"),
        ("NWC % of incremental revenue", inp.nwc_pct_incremental, "0.0%"),
        ("Risk-free rate", inp.risk_free, "0.00%"),
        ("Levered beta (Blume-adjusted regression)", inp.beta, "0.00"),
        ("Equity risk premium", inp.erp, "0.00%"),
        ("Pre-tax cost of debt", inp.pre_tax_cost_of_debt, "0.00%"),
        ("Share price ($)", inp.market_cap / inp.shares, "0.00"),
        ("Shares outstanding", inp.shares, "#,##0"),
        ("Total debt ($)", inp.total_debt, "#,##0"),
        ("Cash ($)", inp.cash, "#,##0"),
        ("Terminal growth", inp.terminal_growth, "0.00%"),
        ("Exit EV / EBITDA (peer median)", inp.exit_multiple, "0.0x"),
    ]
    for i, (lab, val, fmt) in enumerate(rows, start=3):
        a[f"A{i}"] = lab
        _input(a, f"B{i}", val, fmt)
    _hdr(a, 20, ["", "Year"] + [str(inp.base_year + k + 1) for k in range(5)])
    a["A21"], a["A22"] = "Revenue growth", "EBIT margin"
    for k, col in enumerate(YEAR_COLS):
        _input(a, f"{col}21", inp.growth[k], "0.0%")
        _input(a, f"{col}22", inp.ebit_margin[k], "0.0%")
    a["A24"] = "Cost of capital"
    a["A24"].font = BOLD
    wacc_rows = [
        ("Market capitalization", "=B12*B13", "#,##0"),
        ("Cost of equity (CAPM)", "=B8+B9*B10", "0.00%"),
        ("After-tax cost of debt", "=B11*(1-B4)", "0.00%"),
        ("Equity weight", "=B25/(B25+B14)", "0.0%"),
        ("Debt weight", "=B14/(B25+B14)", "0.0%"),
        ("WACC", "=B28*B26+B29*B27", "0.00%"),
    ]
    for i, (lab, f, fmt) in enumerate(wacc_rows, start=25):
        a[f"A{i}"], a[f"B{i}"] = lab, f
        a[f"B{i}"].number_format = fmt
    a["B30"].fill, a["B30"].font = OUT_FILL, BOLD
    a.column_dimensions["A"].width = 46
    for col in ["B"] + YEAR_COLS:
        a.column_dimensions[col].width = 16

    # ── DCF ────────────────────────────────────────────────────────────────────
    d = wb.create_sheet("DCF")
    d["A1"] = f"{ticker} unlevered DCF (mid-year convention, $)"
    d["A1"].font = Font(bold=True, size=13)
    _hdr(d, 2, ["", ""] + [str(inp.base_year + k + 1) for k in range(5)])
    labels = ["Revenue", "Growth", "EBIT", "NOPAT", "D&A", "Capex", "Change in NWC", "Unlevered FCF", "EBITDA",
              "Discount period", "Discount factor", "PV of UFCF"]
    for i, lab in enumerate(labels, start=3):
        d[f"A{i}"] = lab
    for k, c in enumerate(YEAR_COLS):
        prev_rev = "Assumptions!$B$3" if k == 0 else f"{YEAR_COLS[k - 1]}3"
        d[f"{c}3"] = f"={prev_rev}*(1+Assumptions!{c}21)"
        d[f"{c}4"] = f"=Assumptions!{c}21"
        d[f"{c}5"] = f"={c}3*Assumptions!{c}22"
        d[f"{c}6"] = f"={c}5*(1-Assumptions!$B$4)"
        d[f"{c}7"] = f"={c}3*Assumptions!$B$5"
        d[f"{c}8"] = f"={c}3*Assumptions!$B$6"
        d[f"{c}9"] = f"=({c}3-{prev_rev})*Assumptions!$B$7"
        d[f"{c}10"] = f"={c}6+{c}7-{c}8-{c}9"
        d[f"{c}11"] = f"={c}5+{c}7"
        d[f"{c}12"] = k + 0.5
        d[f"{c}13"] = f"=1/(1+Assumptions!$B$30)^{c}12"
        d[f"{c}14"] = f"={c}10*{c}13"
        for r in (3, 5, 6, 7, 8, 9, 10, 11, 14):
            d[f"{c}{r}"].number_format = "#,##0"
        d[f"{c}4"].number_format = "0.0%"
        d[f"{c}13"].number_format = "0.0000"
        d[f"{c}10"].border = THIN
    summary = [
        (17, "Sum of PV(UFCF)", "=SUM(C14:G14)", "#,##0"),
        (18, "Terminal value (Gordon growth)", "=G10*(1+Assumptions!B16)/(Assumptions!B30-Assumptions!B16)", "#,##0"),
        (19, "PV of terminal value", "=B18/(1+Assumptions!B30)^5", "#,##0"),
        (20, "Enterprise value", "=B17+B19", "#,##0"),
        (21, "Equity value", "=B20-Assumptions!B14+Assumptions!B15", "#,##0"),
        (22, "Implied value per share ($)", "=B21/Assumptions!B13", "0.00"),
        (23, "Upside / (downside) vs price", "=B22/Assumptions!B12-1", "0.0%"),
        (24, "Terminal value % of EV", "=B19/B20", "0.0%"),
        (26, "Terminal value (exit multiple)", "=G11*Assumptions!B17", "#,##0"),
        (27, "Enterprise value (exit multiple)", "=B17+B26/(1+Assumptions!B30)^5", "#,##0"),
        (28, "Implied value per share, exit multiple ($)", "=(B27-Assumptions!B14+Assumptions!B15)/Assumptions!B13", "0.00"),
        (30, "Python engine check: per share (Gordon)", round(python_check["per_share"], 4), "0.00"),
    ]
    for r, lab, f, fmt in summary:
        d[f"A{r}"], d[f"B{r}"] = lab, f
        d[f"B{r}"].number_format = fmt
    for r in (22, 28):
        d[f"B{r}"].fill, d[f"B{r}"].font = OUT_FILL, BOLD
    d.column_dimensions["A"].width = 44
    for col in ["B"] + YEAR_COLS:
        d.column_dimensions[col].width = 16

    # ── Sensitivity (values from the Python engine) ────────────────────────────
    s = wb.create_sheet("Sensitivity")
    s["A1"] = "Implied value per share: WACC (rows) x terminal growth (columns)"
    s["A1"].font = BOLD
    _hdr(s, 3, [sens.index.name] + list(sens.columns))
    for i, (idx, row) in enumerate(sens.iterrows(), start=4):
        s.cell(row=i, column=1, value=idx).font = BOLD
        for j, v in enumerate(row, start=2):
            s.cell(row=i, column=j, value=round(float(v), 2)).number_format = "0.00"
    s.column_dimensions["A"].width = 14

    # ── Comps (multiples are live formulas) ────────────────────────────────────
    c = wb.create_sheet("Comps")
    cols = ["Ticker", "Company", "FY end", "Price", "Shares", "Debt", "Cash", "Revenue", "EBITDA", "Adj. EBITDA",
            "Diluted EPS", "Market cap", "EV", "EV/Revenue", "EV/EBITDA", "EV/Adj. EBITDA", "P/E"]
    _hdr(c, 1, cols)
    for i, (t, r) in enumerate(comps.iterrows(), start=2):
        shares = r["market_cap"] / r["price"]
        vals = [t, r["company"], r["fiscal_year_end"], r["price"], shares]
        for j, v in enumerate(vals, start=1):
            c.cell(row=i, column=j, value=v)
        c.cell(row=i, column=6, value=float(r["debt"]))
        c.cell(row=i, column=7, value=float(r["cash"]))
        c.cell(row=i, column=8, value=float(r["revenue"]))
        c.cell(row=i, column=9, value=float(r["ebitda"]))
        c.cell(row=i, column=10, value=float(r["adj_ebitda"]))
        c.cell(row=i, column=11, value=float(r["price"] / r["pe"]))
        c[f"L{i}"] = f"=D{i}*E{i}"
        c[f"M{i}"] = f"=L{i}+F{i}-G{i}"
        c[f"N{i}"] = f"=M{i}/H{i}"
        c[f"O{i}"] = f"=M{i}/I{i}"
        c[f"P{i}"] = f"=M{i}/J{i}"
        c[f"Q{i}"] = f"=D{i}/K{i}"
        for col in "DEFGHIJKLM":
            c[f"{col}{i}"].number_format = "#,##0.00" if col in "DK" else "#,##0"
        for col in "NOPQ":
            c[f"{col}{i}"].number_format = "0.0x"
    n = len(comps) + 1
    peer_rows = [i for i, t in enumerate(comps.index, start=2) if t != ticker]
    rng = lambda col: ",".join(f"{col}{r}" for r in peer_rows)  # noqa: E731
    for k, lab in enumerate(["Peer 25th pct", "Peer median", "Peer 75th pct"], start=n + 2):
        q = {0: "QUARTILE({},1)", 1: "MEDIAN({})", 2: "QUARTILE({},3)"}[k - n - 2]
        c[f"B{k}"] = lab
        c[f"B{k}"].font = BOLD
        for col in "NOPQ":
            c[f"{col}{k}"] = "=" + q.format(rng(col))
            c[f"{col}{k}"].number_format = "0.0x"
    for col, w in zip("ABCDEFGHIJKLMNOPQ", [8, 30, 12] + [14] * 14):
        c.column_dimensions[col].width = w

    # ── Merger (accretion / dilution, live formulas) ──────────────────────────
    m = wb.create_sheet("Accretion_Dilution")
    m["A1"] = "Illustrative acquisition: accretion / (dilution) to acquirer EPS"
    m["A1"].font = Font(bold=True, size=13)
    mi = merger_inputs
    inputs = [
        ("Acquirer share price", mi["acq_price"], "0.00"),
        ("Acquirer diluted shares", mi["acq_shares"], "#,##0"),
        ("Acquirer net income", mi["acq_ni"], "#,##0"),
        ("Target share price", mi["tgt_price"], "0.00"),
        ("Target diluted shares", mi["tgt_shares"], "#,##0"),
        ("Target net income", mi["tgt_ni"], "#,##0"),
        ("Offer premium", mi["premium"], "0.0%"),
        ("% consideration in stock", mi["stock_mix"], "0%"),
        ("Run-rate pre-tax synergies", mi["synergies"], "#,##0"),
        ("Year-1 synergy phase-in", mi["synergy_phase"], "0%"),
        ("Rate on new acquisition debt", mi["debt_rate"], "0.00%"),
        ("Tax rate", mi["tax_rate"], "0.0%"),
    ]
    for i, (lab, v, fmt) in enumerate(inputs, start=3):
        m[f"A{i}"] = lab
        _input(m, f"B{i}", v, fmt)
    calcs = [
        (17, "Offer price per share", "=B6*(1+B9)", "0.00"),
        (18, "Equity purchase price", "=B17*B7", "#,##0"),
        (19, "Stock consideration", "=B18*B10", "#,##0"),
        (20, "Cash consideration (debt-funded)", "=B18-B19", "#,##0"),
        (21, "New acquirer shares issued", "=B19/B3", "#,##0"),
        (22, "After-tax interest on new debt", "=B20*B13*(1-B14)", "#,##0"),
        (23, "After-tax synergies (year 1)", "=B11*B12*(1-B14)", "#,##0"),
        (24, "Pro forma net income", "=B5+B8+B23-B22", "#,##0"),
        (25, "Pro forma shares", "=B4+B21", "#,##0"),
        (26, "Standalone acquirer EPS", "=B5/B4", "0.00"),
        (27, "Pro forma EPS", "=B24/B25", "0.00"),
        (28, "Accretion / (dilution)", "=B27/B26-1", "0.0%"),
        (29, "Pre-tax synergies to break even", "=MAX(B26*B25-(B5+B8-B22),0)/((1-B14)*B12)", "#,##0"),
    ]
    for r, lab, f, fmt in calcs:
        m[f"A{r}"], m[f"B{r}"] = lab, f
        m[f"B{r}"].number_format = fmt
    m["B28"].fill, m["B28"].font = OUT_FILL, BOLD
    m.column_dimensions["A"].width = 38
    m.column_dimensions["B"].width = 18

    # ── Historicals ────────────────────────────────────────────────────────────
    h = wb.create_sheet("Historicals")
    cols = ["revenue", "operating_income", "d_and_a", "ebitda", "sbc", "adj_ebitda", "net_income", "diluted_eps",
            "cfo", "capex", "fcf", "cash", "total_debt", "total_assets", "total_liabilities", "equity"]
    _hdr(h, 1, ["Line item ($)"] + [str(x.date()) for x in hist.index])
    for i, col in enumerate(cols, start=2):
        h.cell(row=i, column=1, value=col.replace("_", " ").title())
        for j, v in enumerate(hist[col].values, start=2):
            cell = h.cell(row=i, column=j, value=None if pd.isna(v) else float(v))
            cell.number_format = "0.00" if col == "diluted_eps" else "#,##0"
    h.column_dimensions["A"].width = 22
    for j in range(2, len(hist) + 2):
        h.column_dimensions[get_column_letter(j)].width = 16
    h.cell(row=len(cols) + 3, column=1, value="Source: SEC EDGAR XBRL company facts (10-K)")

    wb.save(path)
