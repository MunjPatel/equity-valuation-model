import json
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dcf import DCFInputs, projections, sensitivity, value, wacc  # noqa: E402
from merger import accretion_dilution  # noqa: E402


def toy() -> DCFInputs:
    return DCFInputs(base_revenue=1000.0, growth=[0.10] * 5, ebit_margin=[0.20] * 5, tax_rate=0.25, da_pct=0.05,
                     capex_pct=0.05, nwc_pct_incremental=0.0, beta=1.0, risk_free=0.04, erp=0.05,
                     pre_tax_cost_of_debt=0.05, market_cap=2000.0, total_debt=0.0, cash=100.0, shares=10.0,
                     terminal_growth=0.03, exit_multiple=12.0, base_year=2025)


def test_unlevered_fcf_equals_nopat_when_da_offsets_capex():
    p = projections(toy())
    assert (p["ufcf"] - p["nopat"]).abs().max() < 1e-9


def test_wacc_all_equity_is_cost_of_equity():
    assert wacc(toy())["wacc"] == pytest.approx(0.09)


def test_gordon_value_hand_calc():
    inp = toy()
    p = projections(inp)
    w, g = 0.09, 0.03
    pv = sum(f / (1 + w) ** (k + 0.5) for k, f in enumerate(p["ufcf"]))
    tv = p["ufcf"].iloc[-1] * (1 + g) / (w - g)
    ev = pv + tv / (1 + w) ** 5
    assert value(inp)["per_share"] == pytest.approx((ev + 100.0) / 10.0)


def test_value_falls_with_wacc_and_rises_with_growth():
    s = sensitivity(toy(), [-0.01, 0.0, 0.01], [0.02, 0.03])
    assert (s.diff().dropna() < 0).all().all()  # down the WACC axis
    assert (s.diff(axis=1).dropna(axis=1) > 0).all().all()  # across terminal growth


def test_exit_multiple_method_uses_ebitda():
    inp = replace(toy(), exit_multiple=10.0)
    v = value(inp, method="exit")
    assert v["terminal_value"] == pytest.approx(projections(inp)["ebitda"].iloc[-1] * 10.0)


def test_breakeven_synergies_give_zero_accretion():
    base = dict(acq_price=100.0, acq_shares=100.0, acq_ni=500.0, tgt_price=50.0, tgt_shares=20.0, tgt_ni=40.0,
                premium=0.3, stock_mix=0.5, synergies=0.0, debt_rate=0.05, tax_rate=0.25)
    be = accretion_dilution(**base)["breakeven_synergies"]
    assert accretion_dilution(**{**base, "synergies": be})["accretion"] == pytest.approx(0.0, abs=1e-12)


def test_all_stock_deal_at_higher_pe_is_dilutive():
    r = accretion_dilution(acq_price=100.0, acq_shares=100.0, acq_ni=500.0, tgt_price=50.0, tgt_shares=20.0,
                           tgt_ni=20.0, premium=0.3, stock_mix=1.0, synergies=0.0, debt_rate=0.05, tax_rate=0.25)
    assert r["implied_offer_pe"] > r["acquirer_pe"] and r["accretion"] < 0


def test_committed_outputs_are_consistent():
    meta = json.loads((ROOT / "outputs" / "meta.json").read_text())
    comps = pd.read_csv(ROOT / "outputs" / "comps.csv", index_col=0)
    ev = comps["market_cap"] + comps["debt"] - comps["cash"]
    assert (ev - comps["enterprise_value"]).abs().max() < 1.0
    assert meta["dcf_gordon"]["enterprise_value"] == pytest.approx(
        meta["dcf_gordon"]["pv_fcf"] + meta["dcf_gordon"]["pv_terminal"])


def test_sec_financials_are_sane():
    for t in ["PAYC", "PCTY", "ADP", "PAYX", "WDAY"]:
        df = pd.read_csv(ROOT / "data" / "financials" / f"{t}.csv", index_col=0)
        assert (df["revenue"] > 0).all()
        assert df["revenue"].is_monotonic_increasing or t == "WDAY"
        assert df["ebitda"].iloc[-1] > 0
