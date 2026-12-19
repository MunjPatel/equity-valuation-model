# Equity Valuation Model: Paycom (HCM / Payroll Software)

End-to-end public-equity valuation built from **SEC EDGAR 10-K XBRL data**: historical financial statements,
a 5-year unlevered **DCF** (Gordon-growth and exit-multiple terminal values), **trading comps** against
Paylocity, ADP, Paychex and Workday, a **football field**, and an illustrative **ADP acquisition accretion/dilution**
analysis. It exports a **formula-driven Excel model**: change any blue input and the DCF, comps multiples, and merger math recalculate in Excel.

## Results (prices as of Dec 14, 2026)

| | |
|---|---|
| WACC | 9.22% (Blume-adjusted beta 0.90 from 104 weekly returns vs SPY; no debt) |
| DCF, Gordon growth (g = 3%) | **$179.90** vs $243.00 price; terminal value is 76% of EV |
| DCF, exit at peer median 18.1x EBITDA | **$337.57** |
| Peer medians | 18.1x EV/EBITDA · 5.5x EV/Revenue · 32.0x P/E (Paycom: 14.2x · 5.2x · 30.1x) |
| ADP buys PAYC (30% premium, 50% stock) | **-4.0% year-1 EPS dilution**; break-even pre-tax synergies of about $603M |

**Takeaway.** The Gordon DCF implies only 8.2x terminal EBITDA, less than half the peer median. At $243 the market
is pricing Paycom's growth to stay well above my 5% fade by year 5. Paycom also trades at a discount to peers on
EV/EBITDA despite similar margins. The deal is dilutive because the offer (39.1x earnings) is above ADP's own 28.4x.

## Excel model (`outputs/PAYC_valuation_model.xlsx`)

`Assumptions` (blue inputs, WACC build) → `DCF` (live formulas, mid-year convention) → `Sensitivity` (WACC × g) →
`Comps` (live multiples + quartiles) → `Accretion_Dilution` (live formulas) → `Historicals` (10-K data).
`scripts/verify_excel.py` recalculates the workbook outside Excel and confirms it matches the Python engine on WACC,
EV, both per-share values, accretion, and break-even synergies.

## Quick start

```bash
pip install -r requirements.txt
python scripts/run_mvp.py        # pulls EDGAR + prices (cached), writes outputs/
python scripts/verify_excel.py   # Excel formulas == Python engine
streamlit run app/dashboard.py   # live DCF levers, football field, comps, deal grid
pytest tests -q
```

## Judgment calls

- Stock-based comp is treated as a real cost; GAAP EBIT is not adjusted back.
- Payroll processors' client-fund balances are excluded from cash and net debt.
- Peer fiscal years differ, and multiples use each company's latest 10-K rather than calendarized LTM.
- XBRL gaps are rebuilt transparently: ADP has no operating-income tag, so EBIT is pre-tax income plus interest, and Workday's D&A is rebuilt from components. Each rebuild is logged in `outputs/meta.json`.
