# Valuation memo: PAYC (Paycom Software)

**Question.** What is Paycom worth on fundamentals versus peers, and would an ADP acquisition at a 30% premium
add to or take away from ADP's EPS?

All financials come from 10-K XBRL filings on SEC EDGAR; prices are weekly closes as of 2026-12-14.

## Valuation

- **WACC 9.22%:** cost of equity 9.22% (Blume-adjusted beta
  0.90 from 104 weekly returns vs SPY); Paycom carries no debt.
- **DCF (Gordon, g = 3.0%):** $179.90/share (-26.0% vs $243.00);
  terminal value is 76% of EV; implied exit multiple 8.2x EBITDA.
- **DCF (exit at peer median 18.1x EBITDA):** $337.57/share.
- **Peers (PCTY, ADP, PAYX, WDAY):** median EV/EBITDA 18.1x,
  EV/Revenue 5.5x, P/E 32.0x.
  Paycom trades at 14.2x EBITDA and 30.1x earnings.

| Method | Low | Mid | High |
|---|---|---|---|
| Peer EV REVENUE | $237 | $259 | $277 |
| Peer EV EBITDA | $289 | $306 | $353 |
| Peer EV ADJ EBITDA | $270 | $276 | $293 |
| Peer P/E | $218 | $259 | $344 |
| DCF (WACC +/-1%, g 2-4%) | $142 | $180 | $254 |
| DCF exit multiple (peer EV/EBITDA IQR) | $321 | $338 | $382 |
| 52-week trading range | $113 | $243 | $274 |

## Illustrative ADP acquisition (30% premium, 50% stock, $100M run-rate synergies, 50% in year 1)

- Offer $315.90/share (equity value $17.7B,
  39.1x Paycom earnings vs ADP at 28.4x).
- Year-1 EPS impact: **-4.04%**; pre-tax synergies needed to break even:
  $603M.
- Dilutive mainly because of the multiple gap: the offer values Paycom at
  39.1x earnings, above ADP's own
  28.4x, so each new share or dollar of debt buys less
  earnings than ADP already has. More debt funding (cost 5.5% pre-tax) reduces dilution; the full
  premium x stock-mix grid is in `outputs/accretion_grid.csv`.

## Judgment calls and limitations

- Stock-based comp is treated as a real expense (GAAP EBIT is not adjusted back), which is conservative for software names.
- Peer fiscal years differ (ADP/PCTY June, PAYX May, WDAY January); multiples use each company's latest 10-K, not calendarized LTM.
- ADP reports no operating-income tag, so EBIT is rebuilt as pre-tax income plus interest expense; Workday's D&A is rebuilt from
  components. Every rebuild is logged in `meta.json`.
- Payroll processors hold large client-fund balances; those are excluded from cash and net debt.
