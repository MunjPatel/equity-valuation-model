"""SEC EDGAR XBRL company-facts extraction into annual (10-K) financial statements."""
from __future__ import annotations

import json
import time

import pandas as pd
import requests

from config import RAW, SEC_USER_AGENT

HEADERS = {"User-Agent": SEC_USER_AGENT}

FLOW_TAGS = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
    "operating_income": ["OperatingIncomeLoss"],
    "pretax_income": [
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
    ],
    "income_tax": ["IncomeTaxExpenseBenefit"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "d_and_a": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                "DepreciationAmortizationAndAccretionNet"],
    "depreciation_only": ["Depreciation"],
    "other_amortization": ["OtherDepreciationAndAmortization"],
    "interest_expense": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex_ppe": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
    "capex_software": ["PaymentsToDevelopSoftware", "PaymentsForSoftware", "PaymentsToAcquireIntangibleAssets"],
}
INSTANT_TAGS = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue"],
    "total_debt": ["LongTermDebt", "DebtInstrumentCarryingAmount"],
    "debt_noncurrent": ["LongTermDebtNoncurrent"],
    "debt_current": ["LongTermDebtCurrent", "DebtCurrent"],
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "equity": ["StockholdersEquity"],
}
SHARE_TAGS = {"diluted_shares": ["WeightedAverageNumberOfDilutedSharesOutstanding"]}
EPS_TAGS = {"diluted_eps": ["EarningsPerShareDiluted"]}


def ticker_to_cik() -> dict[str, int]:
    cache = RAW / "company_tickers.json"
    if not cache.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=HEADERS, timeout=30)
        r.raise_for_status()
        cache.write_bytes(r.content)
    data = json.loads(cache.read_text())
    return {v["ticker"]: int(v["cik_str"]) for v in data.values()}


def company_facts(ticker: str) -> dict:
    cache = RAW / f"{ticker}.json"
    if not cache.exists():
        cik = ticker_to_cik()[ticker]
        r = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", headers=HEADERS, timeout=60)
        r.raise_for_status()
        cache.write_bytes(r.content)
        time.sleep(0.2)
    return json.loads(cache.read_text())


def _annual(facts: dict, tags: list[str], unit: str, flow: bool) -> pd.Series:
    """First tag with 10-K data wins; flows require ~12-month duration. Indexed by fiscal year-end date."""
    gaap = facts["facts"].get("us-gaap", {})
    best = pd.Series(dtype=float)
    for tag in tags:
        if tag not in gaap or unit not in gaap[tag]["units"]:
            continue
        df = pd.DataFrame(gaap[tag]["units"][unit])
        df = df[df["form"].isin(["10-K", "10-K/A"])]
        if df.empty:
            continue
        df["end"] = pd.to_datetime(df["end"])
        if flow:
            if "start" not in df:
                continue
            dur = (df["end"] - pd.to_datetime(df["start"])).dt.days
            df = df[(dur > 350) & (dur < 380)]
        df = df.sort_values("filed").drop_duplicates("end", keep="last")
        s = df.set_index("end")["val"].astype(float).sort_index()
        # Prefer the tag with the most recent coverage; fill gaps from later tags.
        if best.empty or s.index.max() > best.index.max():
            best = s.combine_first(best) if not best.empty else s
        else:
            best = best.combine_first(s)
    return best


def shares_outstanding(facts: dict) -> float:
    dei = facts["facts"].get("dei", {})
    obs = dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    df = pd.DataFrame(obs)
    df["end"] = pd.to_datetime(df["end"])
    latest = df[df["end"] == df["end"].max()]
    return float(latest["val"].sum())  # sum across share classes on the latest cover date


def annual_financials(ticker: str, years: int = 5) -> pd.DataFrame:
    facts = company_facts(ticker)
    cols = {}
    for k, tags in FLOW_TAGS.items():
        cols[k] = _annual(facts, tags, "USD", flow=True)
    for k, tags in INSTANT_TAGS.items():
        cols[k] = _annual(facts, tags, "USD", flow=False)
    for k, tags in SHARE_TAGS.items():
        cols[k] = _annual(facts, tags, "shares", flow=True)
    for k, tags in EPS_TAGS.items():
        cols[k] = _annual(facts, tags, "USD/shares", flow=True)
    df = pd.DataFrame(cols)
    fy_ends = cols["revenue"].index
    df = df.reindex(fy_ends).sort_index().tail(years)
    # Filers that skip a standard line: rebuild it from components and record that we did.
    notes = []
    if df["d_and_a"].isna().any():
        rebuilt = df[["depreciation_only", "other_amortization"]].sum(axis=1, min_count=1)
        if rebuilt.notna().any():
            df["d_and_a"] = df["d_and_a"].fillna(rebuilt)
            notes.append("D&A = Depreciation + OtherDepreciationAndAmortization")
    if df["operating_income"].isna().any():
        rebuilt = df["pretax_income"] + df["interest_expense"].fillna(0)
        df["operating_income"] = df["operating_income"].fillna(rebuilt)
        notes.append("EBIT = pre-tax income + interest expense (no OperatingIncomeLoss tag)")
    df["capex"] = df[["capex_ppe", "capex_software"]].fillna(0).sum(axis=1)
    if df["total_debt"].isna().all():
        df["total_debt"] = df[["debt_noncurrent", "debt_current"]].fillna(0).sum(axis=1)
    df["total_debt"] = df["total_debt"].fillna(df[["debt_noncurrent", "debt_current"]].fillna(0).sum(axis=1))
    df["ebitda"] = df["operating_income"] + df["d_and_a"]
    df["adj_ebitda"] = df["ebitda"] + df["sbc"].fillna(0)
    df["fcf"] = df["cfo"] - df["capex"]
    df["effective_tax_rate"] = df["income_tax"] / df["pretax_income"]
    df.index.name = "fiscal_year_end"
    df.attrs["shares_outstanding"] = shares_outstanding(facts)
    df.attrs["name"] = facts.get("entityName", ticker)
    df.attrs["notes"] = notes
    return df
