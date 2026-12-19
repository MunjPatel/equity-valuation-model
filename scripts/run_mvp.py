"""Pull 10-K data from SEC EDGAR, value the target (DCF + comps), run accretion/dilution, export the Excel model."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from comps import comps_table, implied_prices, peer_stats
from config import (ACQUIRER, DATA, G_GRID, NEW_DEBT_RATE, OFFER_PREMIUM, OUTPUTS, PEERS, PREMIUM_GRID,
                    RUN_RATE_SYNERGIES, STOCK_MIX, STOCK_MIX_GRID, TARGET, TAX_RATE, WACC_STEPS)
from dcf import build_inputs, projections, sensitivity, value, wacc
from edgar import annual_financials
from excel_model import build_workbook
from market import price_snapshot, regression_beta, weekly_prices
from merger import accretion_dilution, accretion_grid


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (DATA / "financials").mkdir(parents=True, exist_ok=True)
    tickers = [TARGET] + PEERS
    fin = {t: annual_financials(t) for t in tickers}
    for t, df in fin.items():
        df.to_csv(DATA / "financials" / f"{t}.csv")
    px = weekly_prices(tickers)
    snaps = {t: price_snapshot(px, t) for t in tickers}
    beta = regression_beta(px, TARGET)

    comps = comps_table(fin, snaps)
    stats = peer_stats(comps, PEERS)
    tgt_hist = fin[TARGET]
    shares = tgt_hist.attrs["shares_outstanding"]
    price = snaps[TARGET]["price"]
    exit_mult = float(stats.at["median", "ev_ebitda"])

    inp = build_inputs(tgt_hist, beta["adjusted_beta"], price, shares, exit_mult)
    w = wacc(inp)
    proj = projections(inp)
    gordon = value(inp, method="gordon")
    exit_v = value(inp, method="exit")
    sens = sensitivity(inp, WACC_STEPS, G_GRID)

    net_debt = inp.total_debt - inp.cash
    implied = implied_prices(comps.loc[TARGET], stats, net_debt, shares)
    implied.loc["DCF (WACC +/-1%, g 2-4%)"] = [sens.values.min(), gordon["per_share"], sens.values.max()]
    implied.loc["DCF exit multiple (peer EV/EBITDA IQR)"] = [
        value(_with_mult(inp, stats.at["25th", "ev_ebitda"]), method="exit")["per_share"],
        exit_v["per_share"],
        value(_with_mult(inp, stats.at["75th", "ev_ebitda"]), method="exit")["per_share"],
    ]
    implied.loc["52-week trading range"] = [snaps[TARGET]["low_52w"], price, snaps[TARGET]["high_52w"]]

    acq = fin[ACQUIRER]
    merger_inputs = dict(
        acq_price=snaps[ACQUIRER]["price"], acq_shares=float(acq["diluted_shares"].iloc[-1]),
        acq_ni=float(acq["net_income"].iloc[-1]), tgt_price=price, tgt_shares=float(tgt_hist["diluted_shares"].iloc[-1]),
        tgt_ni=float(tgt_hist["net_income"].iloc[-1]), premium=OFFER_PREMIUM, stock_mix=STOCK_MIX,
        synergies=RUN_RATE_SYNERGIES, debt_rate=NEW_DEBT_RATE, tax_rate=TAX_RATE, synergy_phase=0.5,
    )
    deal = accretion_dilution(**merger_inputs)
    grid = accretion_grid(merger_inputs, PREMIUM_GRID, STOCK_MIX_GRID)

    build_workbook(OUTPUTS / f"{TARGET}_valuation_model.xlsx", inp=inp, ticker=TARGET, hist=tgt_hist, comps=comps,
                   sens=sens, merger_inputs=merger_inputs, python_check=gordon)

    comps.to_csv(OUTPUTS / "comps.csv")
    stats.to_csv(OUTPUTS / "peer_stats.csv")
    proj.to_csv(OUTPUTS / "dcf_projections.csv")
    sens.to_csv(OUTPUTS / "dcf_sensitivity.csv")
    implied.to_csv(OUTPUTS / "football_field.csv")
    grid.to_csv(OUTPUTS / "accretion_grid.csv")

    meta = dict(target=TARGET, peers=PEERS, acquirer=ACQUIRER, price=snaps[TARGET], beta=beta, wacc=w,
                dcf_gordon=gordon, dcf_exit=exit_v, deal=deal, assumptions_notes=inp.notes,
                data_notes={t: fin[t].attrs["notes"] for t in tickers},
                inputs=dict(growth=inp.growth, ebit_margin=inp.ebit_margin, da_pct=inp.da_pct,
                            capex_pct=inp.capex_pct, base_revenue=inp.base_revenue, shares=shares,
                            total_debt=inp.total_debt, cash=inp.cash, exit_multiple=exit_mult))
    (OUTPUTS / "meta.json").write_text(json.dumps(meta, indent=2, default=float), encoding="utf-8")

    _football_field(implied, price, OUTPUTS / "football_field.png")
    _memo(meta, comps, stats, implied, grid)
    print(implied.round(2).to_string())
    print(f"WACC {w['wacc']:.2%} | DCF ${gordon['per_share']:.2f} vs price ${price:.2f} | "
          f"accretion {deal['accretion']:.2%}")


def _with_mult(inp, mult):
    from dataclasses import replace
    return replace(inp, exit_multiple=float(mult))


def _football_field(implied: pd.DataFrame, price: float, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 6.75))
    fig.patch.set_facecolor("#0f1419")
    ax.set_facecolor("#1a2332")
    rows = implied.iloc[::-1]
    for i, (name, r) in enumerate(rows.iterrows()):
        ax.barh(i, r["high"] - r["low"], left=r["low"], color="#2dd4bf", alpha=0.85, height=0.55)
        ax.plot([r["mid"]], [i], "o", color="#0f1419")
        ax.text(r["high"] + 3, i, f"${r['low']:.0f} - ${r['high']:.0f}", va="center", color="#e7ecf3", fontsize=9)
    ax.axvline(price, color="#f59e0b", ls="--", lw=1.2)
    ax.text(price, len(rows) - 0.4, f" Price ${price:.0f}", color="#f59e0b")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows.index, color="#e7ecf3")
    ax.tick_params(colors="#e7ecf3")
    for s in ax.spines.values():
        s.set_color("#243044")
    ax.set_title(f"{TARGET} valuation football field ($/share)", color="#e7ecf3", fontsize=14)
    fig.tight_layout()
    fig.savefig(path, dpi=100, facecolor=fig.get_facecolor())


def _memo(meta: dict, comps: pd.DataFrame, stats: pd.DataFrame, implied: pd.DataFrame, grid: pd.DataFrame) -> None:
    g, e, w, d, p = meta["dcf_gordon"], meta["dcf_exit"], meta["wacc"], meta["deal"], meta["price"]
    up = g["per_share"] / p["price"] - 1
    memo = f"""# Valuation memo: {TARGET} (Paycom Software)

**Question.** What is Paycom worth on fundamentals versus peers, and would an ADP acquisition at a 30% premium
add to or take away from ADP's EPS?

All financials come from 10-K XBRL filings on SEC EDGAR; prices are weekly closes as of {p['as_of']}.

## Valuation

- **WACC {w['wacc']:.2%}:** cost of equity {w['cost_of_equity']:.2%} (Blume-adjusted beta
  {meta['beta']['adjusted_beta']:.2f} from {meta['beta']['observations']} weekly returns vs SPY); Paycom carries no debt.
- **DCF (Gordon, g = {g['terminal_growth']:.1%}):** ${g['per_share']:.2f}/share ({up:+.1%} vs ${p['price']:.2f});
  terminal value is {g['tv_share_of_ev']:.0%} of EV; implied exit multiple {g['implied_exit_multiple']:.1f}x EBITDA.
- **DCF (exit at peer median {meta['inputs']['exit_multiple']:.1f}x EBITDA):** ${e['per_share']:.2f}/share.
- **Peers ({', '.join(meta['peers'])}):** median EV/EBITDA {stats.at['median', 'ev_ebitda']:.1f}x,
  EV/Revenue {stats.at['median', 'ev_revenue']:.1f}x, P/E {stats.at['median', 'pe']:.1f}x.
  Paycom trades at {comps.at[TARGET, 'ev_ebitda']:.1f}x EBITDA and {comps.at[TARGET, 'pe']:.1f}x earnings.

| Method | Low | Mid | High |
|---|---|---|---|
""" + "\n".join(f"| {k} | ${r.low:.0f} | ${r.mid:.0f} | ${r.high:.0f} |" for k, r in implied.iterrows()) + f"""

## Illustrative ADP acquisition (30% premium, 50% stock, $100M run-rate synergies, 50% in year 1)

- Offer ${d['offer_price']:.2f}/share (equity value ${d['purchase_equity'] / 1e9:.1f}B,
  {d['implied_offer_pe']:.1f}x Paycom earnings vs ADP at {d['acquirer_pe']:.1f}x).
- Year-1 EPS impact: **{d['accretion']:+.2%}**; pre-tax synergies needed to break even:
  ${d['breakeven_synergies'] / 1e6:,.0f}M.
- {"Dilutive" if d['accretion'] < 0 else "Accretive"} mainly because of the multiple gap: the offer values Paycom at
  {d['implied_offer_pe']:.1f}x earnings, {"above" if d['implied_offer_pe'] > d['acquirer_pe'] else "below"} ADP's own
  {d['acquirer_pe']:.1f}x, so each new share or dollar of debt buys {"less" if d['implied_offer_pe'] > d['acquirer_pe'] else "more"}
  earnings than ADP already has. More debt funding (cost {NEW_DEBT_RATE:.1%} pre-tax) reduces dilution; the full
  premium x stock-mix grid is in `outputs/accretion_grid.csv`.

## Judgment calls and limitations

- Stock-based comp is treated as a real expense (GAAP EBIT is not adjusted back), which is conservative for software names.
- Peer fiscal years differ (ADP/PCTY June, PAYX May, WDAY January); multiples use each company's latest 10-K, not calendarized LTM.
- ADP reports no operating-income tag, so EBIT is rebuilt as pre-tax income plus interest expense; Workday's D&A is rebuilt from
  components. Every rebuild is logged in `meta.json`.
- Payroll processors hold large client-fund balances; those are excluded from cash and net debt.
"""
    (OUTPUTS / "RESEARCH_MEMO.md").write_text(memo, encoding="utf-8")


if __name__ == "__main__":
    main()
