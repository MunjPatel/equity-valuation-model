"""Unlevered DCF with mid-year discounting, Gordon-growth and exit-multiple terminal values, and sensitivities."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from config import (EQUITY_RISK_PREMIUM, GROWTH_FLOOR, MARGIN_CAP, MARGIN_STEP, NWC_PCT_OF_INCREMENTAL_REVENUE,
                    PRE_TAX_COST_OF_DEBT, PROJECTION_YEARS, RISK_FREE, TAX_RATE, TERMINAL_GROWTH)


@dataclass
class DCFInputs:
    base_revenue: float
    growth: list[float]
    ebit_margin: list[float]
    tax_rate: float
    da_pct: float
    capex_pct: float
    nwc_pct_incremental: float
    beta: float
    risk_free: float
    erp: float
    pre_tax_cost_of_debt: float
    market_cap: float
    total_debt: float
    cash: float
    shares: float
    terminal_growth: float
    exit_multiple: float
    base_year: int
    notes: list[str] = field(default_factory=list)


def build_inputs(hist: pd.DataFrame, beta: float, price: float, shares: float, exit_multiple: float) -> DCFInputs:
    last = hist.iloc[-1]
    rev = hist["revenue"]
    cagr = (rev.iloc[-1] / rev.iloc[-3]) ** 0.5 - 1  # trailing 2-year CAGR
    g0 = min(cagr, 0.15)
    growth = list(np.linspace(g0, GROWTH_FLOOR, PROJECTION_YEARS))
    m0 = float(last["operating_income"] / last["revenue"])
    margins = [min(m0 + MARGIN_STEP * (i + 1), MARGIN_CAP) for i in range(PROJECTION_YEARS)]
    recent = hist.tail(3)
    da_pct = float((recent["d_and_a"] / recent["revenue"]).mean())
    capex_pct = float((recent["capex"] / recent["revenue"]).mean())
    return DCFInputs(
        base_revenue=float(last["revenue"]), growth=growth, ebit_margin=margins, tax_rate=TAX_RATE,
        da_pct=da_pct, capex_pct=capex_pct, nwc_pct_incremental=NWC_PCT_OF_INCREMENTAL_REVENUE,
        beta=beta, risk_free=RISK_FREE, erp=EQUITY_RISK_PREMIUM, pre_tax_cost_of_debt=PRE_TAX_COST_OF_DEBT,
        market_cap=price * shares, total_debt=float(last["total_debt"] or 0.0), cash=float(last["cash"]),
        shares=shares, terminal_growth=TERMINAL_GROWTH, exit_multiple=exit_multiple,
        base_year=int(hist.index[-1].year),
        notes=[f"Year-1 growth = trailing 2y revenue CAGR {cagr:.1%} (capped 15%), fading to {GROWTH_FLOOR:.0%}",
               f"EBIT margin starts at last FY GAAP {m0:.1%} (+{MARGIN_STEP:.1%}/yr, cap {MARGIN_CAP:.0%})",
               "SBC is treated as a real cost: GAAP EBIT is not adjusted back for stock comp"],
    )


def wacc(inp: DCFInputs) -> dict:
    ke = inp.risk_free + inp.beta * inp.erp
    kd = inp.pre_tax_cost_of_debt * (1 - inp.tax_rate)
    v = inp.market_cap + inp.total_debt
    we, wd = inp.market_cap / v, inp.total_debt / v
    return dict(cost_of_equity=ke, after_tax_cost_of_debt=kd, weight_equity=we, weight_debt=wd, wacc=we * ke + wd * kd)


def projections(inp: DCFInputs) -> pd.DataFrame:
    rows, rev_prev = [], inp.base_revenue
    for i in range(PROJECTION_YEARS):
        rev = rev_prev * (1 + inp.growth[i])
        ebit = rev * inp.ebit_margin[i]
        nopat = ebit * (1 - inp.tax_rate)
        da = rev * inp.da_pct
        capex = rev * inp.capex_pct
        dnwc = (rev - rev_prev) * inp.nwc_pct_incremental
        rows.append(dict(year=inp.base_year + i + 1, revenue=rev, growth=inp.growth[i], ebit=ebit,
                         ebit_margin=inp.ebit_margin[i], nopat=nopat, d_and_a=da, capex=capex, change_nwc=dnwc,
                         ufcf=nopat + da - capex - dnwc, ebitda=ebit + da, period=i + 0.5))
        rev_prev = rev
    return pd.DataFrame(rows).set_index("year")


def value(inp: DCFInputs, w: float | None = None, g: float | None = None, method: str = "gordon") -> dict:
    w = wacc(inp)["wacc"] if w is None else w
    g = inp.terminal_growth if g is None else g
    p = projections(inp)
    df = 1 / (1 + w) ** p["period"]
    pv_fcf = float((p["ufcf"] * df).sum())
    n = len(p)
    if method == "gordon":
        tv = p["ufcf"].iloc[-1] * (1 + g) / (w - g)
    else:
        tv = p["ebitda"].iloc[-1] * inp.exit_multiple
    pv_tv = tv / (1 + w) ** n  # terminal value at end of year N
    ev = pv_fcf + pv_tv
    equity = ev - inp.total_debt + inp.cash
    per_share = equity / inp.shares
    implied_g = (tv * w - p["ufcf"].iloc[-1]) / (tv + p["ufcf"].iloc[-1])
    implied_multiple = tv / p["ebitda"].iloc[-1]
    return dict(wacc=w, terminal_growth=g, pv_fcf=pv_fcf, terminal_value=tv, pv_terminal=pv_tv,
                enterprise_value=ev, equity_value=equity, per_share=per_share, tv_share_of_ev=pv_tv / ev,
                implied_perpetual_growth=implied_g, implied_exit_multiple=implied_multiple)


def sensitivity(inp: DCFInputs, wacc_steps: list[float], g_grid: list[float]) -> pd.DataFrame:
    base = wacc(inp)["wacc"]
    grid = {}
    for dw in wacc_steps:
        w = base + dw
        grid[f"{w:.2%}"] = [value(inp, w=w, g=g)["per_share"] for g in g_grid]
    out = pd.DataFrame(grid, index=[f"{g:.1%}" for g in g_grid]).T
    out.index.name = "WACC \\ g"
    return out
