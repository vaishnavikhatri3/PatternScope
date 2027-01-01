from scanner.patterns.cup_handle import find_cup_handles
from scanner.patterns.early import first_week_high, issue_reclaim, listing_day_high
from scanner.patterns.flag import find_flag
from scanner.patterns.ipo_base import ipo_base_events
from scanner.patterns.vcp import find_vcp

RECENT_BREAKOUT_BARS = 10   # a breakout older than this is history, not a current setup


def early_patterns(df, listing_date, issue_price=None, include_current=True):
    return listing_day_high(df, listing_date, include_current=include_current) + \
        first_week_high(df, listing_date, include_current=include_current) + \
        issue_reclaim(df, listing_date, issue_price, include_current=include_current)


def current_patterns(df, listing_date, issue_price=None):
    """Setups that matter today: forming patterns and breakouts in the last few days."""
    n = len(df)
    out = []
    for p in find_cup_handles(df) + ipo_base_events(df, listing_date) + early_patterns(df, listing_date, issue_price):
        if p["status"] == "breakout":
            if p["breakout_index"] < n - RECENT_BREAKOUT_BARS:
                continue
            after = df["low"].iloc[p["breakout_index"] + 1:]
            if len(after) and after.min() <= max(p["stop"], p["breakout_price"] * 0.92):
                continue                    # breakout already failed: the stop was hit
        out.append(p)
    out += find_vcp(df) + find_flag(df)
    for p in out:
        p["age"] = n - 1 - p["end_index"]
    return out


def history_patterns(df, listing_date, issue_price=None, test=False):
    """All past breakouts (test is kept for older callers; every setup is now a live signal)."""
    extra = [p for p in early_patterns(df, listing_date, issue_price, include_current=False) if p["status"] == "breakout"]
    return _history_base(df, listing_date) + extra


def _history_base(df, listing_date):
    """Every past breakout, for chart markers and the backtest."""
    return [p for p in find_cup_handles(df) + ipo_base_events(df, listing_date) if p["status"] == "breakout"]
