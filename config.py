"""Central settings for PatternScope. Change numbers here to tune the scanner."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "patternscope.db"

# ---- Data -----------------------------------------------------------------
HISTORY_PERIOD = "5y"          # daily history per stock (Yahoo accepts 1y, 2y, 5y, 10y, max)
DOWNLOAD_CHUNK = 40            # tickers per yfinance request
NEW_LISTING_MONTHS = 24        # "new" universe = listed on NSE in the last N months
EXTRA_SYMBOLS = ["DIFFNKG"]    # always scanned, even if older than the window
BENCHMARK = "^NSEI"            # Nifty 50, used for relative strength

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# ---- Cup & Handle ---------------------------------------------------------
CUP = dict(
    pivot_order=5,          # a swing high must be the highest bar 5 days each side
    min_cup_len=15,         # cup must take at least 3 weeks (trading days)
    max_cup_len=250,        # and at most ~1 year
    min_depth=0.12,         # cup depth 12% ...
    max_depth=0.50,         # ... to 50% (new listings swing harder than old stocks)
    rim_low=0.88,           # right rim must reach at least 88% of the left rim
    rim_high=1.05,          # and not more than 5% above it
    min_roundness=0.45,     # share of cup days spent in the lower 40% of the cup (U, not V)
    min_prior_gain=0.15,    # prior uptrend into the left rim (skipped if no history)
    min_handle_len=5,       # handle: 1 to 5 weeks
    max_handle_len=25,
    min_handle_depth=0.02,
    max_handle_depth=0.15,  # a handle deeper than 15% is a new base, not a handle
    breakout_vol_mult=1.4,  # breakout volume vs 50-day average
)

# ---- IPO base -------------------------------------------------------------
IPO = dict(
    max_age_days=365,       # only stocks listed in the last year form an "IPO base"
    min_base_len=15,        # at least 3 weeks of sideways action after the listing high
    max_depth=0.50,
    near_pivot=0.06,        # within 6% of the base high = "near pivot"
    max_dist=0.15,          # further than 15% below the base high = not a setup yet
    breakout_vol_mult=1.4,
)

# ---- VCP ------------------------------------------------------------------
VCP = dict(
    lookback=160,
    zigzag_pct=0.05,
    max_first_depth=0.40,
    max_last_depth=0.12,
    shrink=0.85,            # each pullback must be <= 85% of the previous one
    near_pivot=0.05,
)

# ---- Bull flag ------------------------------------------------------------
FLAG = dict(
    min_pole_gain=0.20,
    max_pole_len=15,
    min_flag_len=4,
    max_flag_len=20,
    max_retrace=0.50,
)

# ---- Backtest -------------------------------------------------------------
# Early-listing setups (first weeks after an IPO), see scanner/patterns/early.py
EARLY = dict(
    fw_days=3,            # "first week" pivot = highest high of the first 3 trading days
    fw_window=40,         # the breakout must come within 40 trading days of listing
    below_days=5,         # issue-price reclaim: at least 5 closes below the IPO price first
    below_window=20,      # ...counted over the last 20 days for a setup still forming
    reclaim_window=250,   # only in the first year
    ld_window=10,         # listing-day-high breakout must come within 10 trading days
    vol_mult=1.4,         # breakout volume vs the average since listing (day 1 left out)
    near_pivot=0.05,
    max_dist=0.15,
)

# Decision check (scanner/edge.py): IPO + company facts → conviction and position size
EDGE = dict(
    unlock_wait_days=14,          # an unlock within 14 calendar days ...
    wait_unlocks=["anchor90"],    # ... means Wait only for the unlock the backtest showed hurts (90-day anchor)
    weights=dict(track=1, unlock_held=1, profit=1, debt=1),
    track_good=0.02,              # a setup type averaging >= +2% per trade (full plan) gets +1, below 0% gets -1
    min_trades=30,                # ...only when it has at least 30 past trades
    high_at=2, avoid_at=-3,
    size_mult={"High": 1.0, "Normal": 0.75, "Low": 0.5, "Wait": 0.0, "Avoid": 0.0},
)

BACKTEST = dict(
    stop_pct=0.08,          # never risk more than 8% (classic 7-8% rule)
    target_pct=0.20,        # take profit at +20%
    max_hold=60,            # exit after 60 trading days if neither is hit
)

# ---- Trade plan (entry / exit rules shown for every setup) ----------------
PLAN = dict(
    buy_zone=0.05,          # buy only between the pivot and 5% above it (don't chase)
    stop_max=0.08,          # stop loss never more than 8% below the entry
    t1=0.20,                # target 1: +20% -> sell half, move stop to entry
    partial=0.5,            # share of the position sold at target 1
    trail_ma=20,            # rest: sell when a day closes below the 20-day average
    time_stop_days=40,      # if after 40 trading days ...
    time_stop_gain=0.05,    # ... the trade is up less than 5% (and T1 not hit), exit
    max_hold=120,           # backtest: close any trade still open after 120 days
    vol_mult=1.4,           # breakout day volume must be >= 1.4x the 50-day average
    risk_pct=1.0,           # default: risk 1% of capital per trade
    max_position_pct=25,    # default: never put more than 25% of capital in one stock
)
