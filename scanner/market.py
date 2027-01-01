"""Overall market direction (Nifty 50). Most breakouts fail when the market itself is falling."""
import numpy as np

from config import BENCHMARK
from scanner import db
from scanner.indicators import sma


def market_series(con):
    """Per-day flag: True when Nifty closed above its 50-day average (used by the backtest)."""
    df = db.load_prices(con, BENCHMARK)
    if df.empty:
        return None
    return df["close"] > sma(df["close"], 50)


def market_status(con):
    df = db.load_prices(con, BENCHMARK)
    if len(df) < 200:
        return {"status": "Unknown", "ok": True, "message": "No Nifty data yet: run a scan."}
    c = df["close"]
    s50, s200 = sma(c, 50).iloc[-1], sma(c, 200).iloc[-1]
    last = float(c.iloc[-1])
    if last > s50 and s50 > s200:
        st, ok, msg = "Uptrend", True, "Nifty is above its 50- and 200-day averages: good time for breakouts."
    elif last > s50:
        st, ok, msg = "Recovering", True, "Nifty is above its 50-day average but the long-term trend is weak: trade normal size, be selective."
    elif last > s200:
        st, ok, msg = "Pullback", False, "Nifty is below its 50-day average: many breakouts fail now. Trade half size or wait."
    else:
        st, ok, msg = "Downtrend", False, "Nifty is below its 50- and 200-day averages: avoid new buys, protect capital."
    return {"status": st, "ok": ok, "message": msg, "close": round(last, 2),
            "sma50": round(float(s50), 2), "sma200": round(float(s200), 2),
            "chg_1m": float(c.iloc[-1] / c.iloc[-22] - 1) if len(c) > 22 else None,
            "date": df.index[-1].strftime("%Y-%m-%d")}


__all__ = ["market_series", "market_status", "np"]
