"""Illustrative accretion / dilution: acquirer buys target with a cash/stock mix funded by new debt."""
from __future__ import annotations

import pandas as pd


def accretion_dilution(acq_price: float, acq_shares: float, acq_ni: float, tgt_price: float, tgt_shares: float,
                       tgt_ni: float, premium: float, stock_mix: float, synergies: float, debt_rate: float,
                       tax_rate: float, synergy_phase: float = 0.5) -> dict:
    offer_price = tgt_price * (1 + premium)
    purchase_equity = offer_price * tgt_shares
    stock_paid = purchase_equity * stock_mix
    cash_paid = purchase_equity - stock_paid
    new_shares = stock_paid / acq_price
    after_tax_interest = cash_paid * debt_rate * (1 - tax_rate)
    after_tax_syn = synergies * synergy_phase * (1 - tax_rate)
    pf_ni = acq_ni + tgt_ni + after_tax_syn - after_tax_interest
    pf_shares = acq_shares + new_shares
    standalone_eps = acq_ni / acq_shares
    pf_eps = pf_ni / pf_shares
    # Pre-tax synergies needed for zero accretion: solve pf_eps == standalone_eps
    needed_after_tax = standalone_eps * pf_shares - (acq_ni + tgt_ni - after_tax_interest)
    breakeven_syn = max(needed_after_tax, 0.0) / ((1 - tax_rate) * synergy_phase)
    return dict(offer_price=offer_price, purchase_equity=purchase_equity, cash_paid=cash_paid,
                stock_paid=stock_paid, new_shares=new_shares, standalone_eps=standalone_eps, pro_forma_eps=pf_eps,
                accretion=pf_eps / standalone_eps - 1, breakeven_synergies=breakeven_syn,
                implied_offer_pe=offer_price / (tgt_ni / tgt_shares), acquirer_pe=acq_price / standalone_eps)


def accretion_grid(base: dict, premiums: list[float], mixes: list[float]) -> pd.DataFrame:
    grid = {}
    for mix in mixes:
        grid[f"{mix:.0%} stock"] = [accretion_dilution(**{**base, "premium": p, "stock_mix": mix})["accretion"]
                                    for p in premiums]
    out = pd.DataFrame(grid, index=[f"{p:.0%} premium" for p in premiums])
    return out
