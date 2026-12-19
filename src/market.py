"""Market inputs: prices, 52-week ranges, and regression beta (cached to data/market_prices.csv)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import BENCHMARK, DATA


def weekly_prices(tickers: list[str], refresh: bool = False) -> pd.DataFrame:
    cache = DATA / "market_prices.csv"
    if cache.exists() and not refresh:
        return pd.read_csv(cache, index_col=0, parse_dates=True)
    import yfinance as yf

    px = yf.download(tickers + [BENCHMARK], period="2y", interval="1wk", auto_adjust=True, progress=False)["Close"]
    px = px.dropna(how="all")
    DATA.mkdir(parents=True, exist_ok=True)
    px.to_csv(cache)
    return px


def regression_beta(px: pd.DataFrame, ticker: str) -> dict:
    r = np.log(px[[ticker, BENCHMARK]]).diff().dropna()
    cov = np.cov(r[ticker], r[BENCHMARK], ddof=1)
    raw = cov[0, 1] / cov[1, 1]
    return dict(raw_beta=raw, adjusted_beta=0.67 * raw + 0.33, observations=len(r))


def price_snapshot(px: pd.DataFrame, ticker: str) -> dict:
    s = px[ticker].dropna()
    last_year = s[s.index >= s.index[-1] - pd.Timedelta(days=365)]
    return dict(price=float(s.iloc[-1]), as_of=str(s.index[-1].date()),
                low_52w=float(last_year.min()), high_52w=float(last_year.max()))
