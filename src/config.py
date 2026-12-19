"""Inputs for the HCM / payroll software valuation (target: Paycom)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
OUTPUTS = ROOT / "outputs"

SEC_USER_AGENT = "Munj Patel mp7432@nyu.edu"

TARGET = "PAYC"
PEERS = ["PCTY", "ADP", "PAYX", "WDAY"]
ACQUIRER = "ADP"
BENCHMARK = "SPY"

# Market / capital-structure assumptions (editable in the Excel model too)
RISK_FREE = 0.0425
EQUITY_RISK_PREMIUM = 0.055
PRE_TAX_COST_OF_DEBT = 0.055
TAX_RATE = 0.24

# Projection assumptions
PROJECTION_YEARS = 5
TERMINAL_GROWTH = 0.030
GROWTH_FLOOR = 0.05  # year-5 growth after linear fade
MARGIN_STEP = 0.005  # annual EBIT margin expansion
MARGIN_CAP = 0.38
NWC_PCT_OF_INCREMENTAL_REVENUE = 0.02

# Sensitivity grids
WACC_STEPS = [-0.01, -0.005, 0.0, 0.005, 0.01]
G_GRID = [0.020, 0.025, 0.030, 0.035, 0.040]

# Merger (illustrative ADP acquisition of PAYC)
OFFER_PREMIUM = 0.30
STOCK_MIX = 0.50
RUN_RATE_SYNERGIES = 100_000_000.0
NEW_DEBT_RATE = 0.055
PREMIUM_GRID = [0.10, 0.20, 0.30, 0.40, 0.50]
STOCK_MIX_GRID = [0.0, 0.25, 0.50, 0.75, 1.0]
