"""Trading comparables and implied valuation ranges."""
from __future__ import annotations

import pandas as pd


def comps_table(fin: dict[str, pd.DataFrame], snaps: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for t, hist in fin.items():
        last = hist.iloc[-1]
        prev = hist.iloc[-2]
        price = snaps[t]["price"]
        shares = hist.attrs["shares_outstanding"]
        mcap = price * shares
        debt = float(last["total_debt"] or 0.0)
        ev = mcap + debt - float(last["cash"])
        rows.append(dict(
            ticker=t, company=hist.attrs["name"], fiscal_year_end=str(hist.index[-1].date()), price=price,
            market_cap=mcap, debt=debt, cash=float(last["cash"]), enterprise_value=ev, revenue=last["revenue"],
            revenue_growth=last["revenue"] / prev["revenue"] - 1, ebitda_margin=last["ebitda"] / last["revenue"],
            ebitda=last["ebitda"], adj_ebitda=last["adj_ebitda"], ev_revenue=ev / last["revenue"], ev_ebitda=ev / last["ebitda"],
            ev_adj_ebitda=ev / last["adj_ebitda"], pe=price / last["diluted_eps"],
        ))
    return pd.DataFrame(rows).set_index("ticker")


def peer_stats(comps: pd.DataFrame, peers: list[str]) -> pd.DataFrame:
    cols = ["ev_revenue", "ev_ebitda", "ev_adj_ebitda", "pe", "revenue_growth", "ebitda_margin"]
    p = comps.loc[peers, cols]
    return pd.DataFrame({"25th": p.quantile(0.25), "median": p.median(), "75th": p.quantile(0.75), "mean": p.mean()}).T


def implied_prices(target: pd.Series, stats: pd.DataFrame, net_debt: float, shares: float) -> pd.DataFrame:
    rows = []
    metric_for = {"ev_revenue": "revenue", "ev_ebitda": "ebitda", "ev_adj_ebitda": "adj_ebitda"}
    for mult, base_col in metric_for.items():
        base = target[base_col]
        vals = {q: (stats.at[q, mult] * base - net_debt) / shares for q in ["25th", "median", "75th"]}
        rows.append(dict(method=f"Peer {mult.replace('_', ' ').upper()}", low=vals["25th"], mid=vals["median"],
                         high=vals["75th"]))
    eps = target["price"] / target["pe"]
    rows.append(dict(method="Peer P/E", low=stats.at["25th", "pe"] * eps, mid=stats.at["median", "pe"] * eps,
                     high=stats.at["75th", "pe"] * eps))
    return pd.DataFrame(rows).set_index("method")
