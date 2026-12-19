"""Streamlit dashboard: HCM software valuation (DCF + comps + accretion/dilution) with live DCF levers."""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "shared"))
from config import G_GRID, TARGET, WACC_STEPS  # noqa: E402
from dcf import DCFInputs, projections, sensitivity, value, wacc  # noqa: E402
from plot_theme import COLORS, apply_plotly_theme  # noqa: E402

OUT = ROOT / "outputs"
st.set_page_config(page_title="Equity Valuation Model", page_icon="📈", layout="wide")
st.markdown(f"<style>.stApp {{background-color:{COLORS['bg']}; color:{COLORS['text']};}}</style>",
            unsafe_allow_html=True)


@st.cache_data
def load():
    meta = json.loads((OUT / "meta.json").read_text())
    return dict(
        meta=meta, comps=pd.read_csv(OUT / "comps.csv", index_col=0), stats=pd.read_csv(OUT / "peer_stats.csv", index_col=0),
        ff=pd.read_csv(OUT / "football_field.csv", index_col=0), grid=pd.read_csv(OUT / "accretion_grid.csv", index_col=0),
        hist=pd.read_csv(ROOT / "data" / "financials" / f"{TARGET}.csv", index_col=0),
    )


d = load()
m = d["meta"]
i = m["inputs"]
base = DCFInputs(
    base_revenue=i["base_revenue"], growth=i["growth"], ebit_margin=i["ebit_margin"], tax_rate=0.24,
    da_pct=i["da_pct"], capex_pct=i["capex_pct"], nwc_pct_incremental=0.02, beta=m["beta"]["adjusted_beta"],
    risk_free=0.0425, erp=0.055, pre_tax_cost_of_debt=0.055, market_cap=m["price"]["price"] * i["shares"],
    total_debt=i["total_debt"], cash=i["cash"], shares=i["shares"], terminal_growth=0.03,
    exit_multiple=i["exit_multiple"], base_year=int(str(d["hist"].index[-1])[:4]),
)

st.title(f"📈 {TARGET} Valuation: DCF, Trading Comps & Accretion/Dilution")
st.caption(f"Data: SEC EDGAR 10-K XBRL · prices as of {m['price']['as_of']} · peers: {', '.join(m['peers'])}")

with st.sidebar:
    st.header("DCF levers")
    dg = st.slider("Revenue growth shift (pp / yr)", -5.0, 5.0, 0.0, 0.5) / 100
    dm = st.slider("EBIT margin shift (pp)", -5.0, 5.0, 0.0, 0.5) / 100
    g = st.slider("Terminal growth", 1.0, 4.5, 3.0, 0.25) / 100
    erp = st.slider("Equity risk premium", 4.0, 7.0, 5.5, 0.25) / 100

inp = replace(base, growth=[x + dg for x in base.growth], ebit_margin=[x + dm for x in base.ebit_margin],
              terminal_growth=g, erp=erp)
w = wacc(inp)
v = value(inp)
ve = value(inp, method="exit")
price = m["price"]["price"]

c = st.columns(5)
c[0].metric("Share price", f"${price:,.2f}")
c[1].metric("DCF (Gordon)", f"${v['per_share']:,.2f}", f"{v['per_share'] / price - 1:+.1%}")
c[2].metric("DCF (exit multiple)", f"${ve['per_share']:,.2f}", f"{ve['per_share'] / price - 1:+.1%}")
c[3].metric("WACC", f"{w['wacc']:.2%}", f"beta {inp.beta:.2f}")
c[4].metric("ADP deal EPS impact", f"{m['deal']['accretion']:+.2%}")

t = st.tabs(["Football field", "DCF", "Comps", "Accretion / dilution", "Historicals"])
with t[0]:
    ff = d["ff"].copy()
    fig = go.Figure()
    for name, r in ff.iloc[::-1].iterrows():
        fig.add_bar(y=[name], x=[r["high"] - r["low"]], base=[r["low"]], orientation="h",
                    marker_color=COLORS["accent"], showlegend=False,
                    hovertemplate=f"{name}: ${r['low']:.0f} - ${r['high']:.0f}<extra></extra>")
    fig.add_vline(x=price, line_dash="dash", line_color=COLORS["warn"], annotation_text=f"Price ${price:.0f}")
    fig.update_layout(title="Valuation range by method ($/share)", height=460)
    st.plotly_chart(apply_plotly_theme(fig), use_container_width=True)
    st.dataframe(ff.style.format("${:,.2f}"), use_container_width=True)

with t[1]:
    p = projections(inp)
    st.dataframe(p.drop(columns="period").style.format({c: "{:,.0f}" for c in p.columns if c not in
                                                        ("growth", "ebit_margin")} | {"growth": "{:.1%}",
                                                                                      "ebit_margin": "{:.1%}"}),
                 use_container_width=True)
    st.markdown(f"Terminal value is **{v['tv_share_of_ev']:.0%}** of EV; the Gordon value implies "
                f"**{v['implied_exit_multiple']:.1f}x** terminal EBITDA vs peer median {inp.exit_multiple:.1f}x.")
    sens = sensitivity(inp, WACC_STEPS, G_GRID)
    fig = px.imshow(sens.values, x=list(sens.columns), y=list(sens.index), text_auto=".0f",
                    color_continuous_scale="Teal", labels=dict(x="Terminal growth", y="WACC", color="$/share"))
    fig.update_layout(title="Value per share: WACC x terminal growth")
    st.plotly_chart(apply_plotly_theme(fig), use_container_width=True)
    for n in m["assumptions_notes"]:
        st.caption("• " + n)

with t[2]:
    cols = ["company", "fiscal_year_end", "price", "market_cap", "enterprise_value", "revenue_growth", "ebitda_margin",
            "ev_revenue", "ev_ebitda", "ev_adj_ebitda", "pe"]
    st.dataframe(d["comps"][cols].style.format({"price": "${:.2f}", "market_cap": "${:,.0f}",
                                                "enterprise_value": "${:,.0f}", "revenue_growth": "{:.1%}",
                                                "ebitda_margin": "{:.1%}", "ev_revenue": "{:.1f}x",
                                                "ev_ebitda": "{:.1f}x", "ev_adj_ebitda": "{:.1f}x", "pe": "{:.1f}x"}),
                 use_container_width=True)
    st.dataframe(d["stats"].style.format("{:.2f}"), use_container_width=True)
    fig = px.scatter(d["comps"].reset_index(), x="revenue_growth", y="ev_revenue", text="ticker",
                     title="EV/Revenue vs revenue growth")
    fig.update_traces(marker=dict(size=14, color=COLORS["accent2"]), textposition="top center")
    st.plotly_chart(apply_plotly_theme(fig), use_container_width=True)

with t[3]:
    dl = m["deal"]
    st.markdown(f"ADP acquires {TARGET} at a 30% premium (${dl['offer_price']:.2f}/share, "
                f"{dl['implied_offer_pe']:.1f}x earnings vs ADP's {dl['acquirer_pe']:.1f}x), 50% stock / 50% debt: "
                f"year-1 EPS **{dl['accretion']:+.2%}**; break-even pre-tax synergies "
                f"**${dl['breakeven_synergies'] / 1e6:,.0f}M**.")
    grid = d["grid"]
    fig = px.imshow(grid.values * 100, x=list(grid.columns), y=list(grid.index), text_auto=".1f",
                    color_continuous_scale="RdYlGn", labels=dict(color="EPS %"))
    fig.update_layout(title="Accretion / (dilution) %: premium x stock mix")
    st.plotly_chart(apply_plotly_theme(fig), use_container_width=True)

with t[4]:
    h = d["hist"][["revenue", "operating_income", "ebitda", "adj_ebitda", "net_income", "diluted_eps", "fcf"]]
    st.dataframe(h.T.style.format("{:,.2f}"), use_container_width=True)
    dl_path = OUT / f"{TARGET}_valuation_model.xlsx"
    if dl_path.exists():
        st.download_button("Download formula-driven Excel model", dl_path.read_bytes(), file_name=dl_path.name)
