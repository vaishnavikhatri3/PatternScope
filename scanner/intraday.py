"""Other timeframes: 1-minute, 5-minute, 15-minute, 1-hour and weekly charts, with the same chart patterns.

Data
  1m / 5m / 15m / 1h   Yahoo Finance intraday bars (last 5 / 30 / 60 / 730 days), cached for a short time.
                       Free data: usually a few minutes behind the live price.
  1W                   built from the daily prices already in the database.

Patterns
  Cup & Handle, VCP and Bull Flag are plain chart shapes, so they are scanned on every timeframe.
  IPO Base and the early-listing setups depend on the listing date, so they stay on the daily chart.

  A 25%-deep cup makes sense on a daily chart, not on a 5-minute chart. Price moves grow roughly with the
  square root of time, so every percentage rule is multiplied by  f = sqrt(bar minutes / 375)
  (375 minutes = one NSE trading day):  1m ≈ 0.05 · 5m ≈ 0.12 · 15m = 0.20 · 1h ≈ 0.40 · 1W = 1 (daily rules).
  Rules counted in bars (how long a cup must take) stay the same.
"""
import math
import time
from copy import deepcopy

import numpy as np
import pandas as pd

from config import CUP, FLAG, PLAN, VCP
from scanner import db
from scanner.indicators import sma
from scanner.patterns.cup_handle import find_cup_handles
from scanner.patterns.flag import find_flag
from scanner.patterns.vcp import find_vcp
from scanner.tradeplan import make_plan

DAY_MIN = 375
TF = {  # key: (yahoo interval, days of history, minutes per bar, cache seconds, label)
    "1m": ("1m", 6, 1, 60, "1 minute"),          # Yahoo limits: 1m ≤ 8 days, 5m/15m ≤ 60 days, 1h ≤ 730 days
    "5m": ("5m", 30, 5, 120, "5 minutes"),
    "15m": ("15m", 57, 15, 300, "15 minutes"),
    "1h": ("60m", 725, 60, 900, "1 hour"),
    "1w": (None, None, None, 0, "1 week"),
}
INTRADAY = ("1m", "5m", "15m", "1h")
RECENT_BARS = 10
_cache = {}


def scale(tf):
    return 1.0 if tf == "1w" else math.sqrt(TF[tf][2] / DAY_MIN)


def params(tf):
    """Pattern rules for this timeframe: percentages scaled, bar counts unchanged."""
    f = scale(tf)
    cup, vcp, flag = deepcopy(CUP), deepcopy(VCP), deepcopy(FLAG)
    for k in ("min_depth", "max_depth", "min_prior_gain", "min_handle_depth", "max_handle_depth"):
        cup[k] *= f
    cup["rim_low"] = 1 - (1 - CUP["rim_low"]) * f
    cup["rim_high"] = 1 + (CUP["rim_high"] - 1) * f
    for k in ("zigzag_pct", "max_first_depth", "max_last_depth", "near_pivot"):
        vcp[k] *= f
    flag["min_pole_gain"] *= f
    return cup, vcp, flag, f


def load(con, symbol, tf):
    if tf == "1w":
        d = db.load_prices(con, symbol)
        if d.empty:
            return d
        w = d.resample("W-MON", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
        return w
    key = (symbol, tf)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < TF[tf][3]:
        return hit[1]
    import yfinance as yf
    iv, days = TF[tf][0], TF[tf][1]
    start = (pd.Timestamp.utcnow() - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    raw = yf.Ticker(symbol + ".NS").history(start=start, interval=iv, auto_adjust=False)
    if raw is None or raw.empty:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    df.index = df.index.tz_convert("Asia/Kolkata").tz_localize(None)     # India clock time
    df = df[df["high"] > 0]
    _cache[key] = (time.time(), df)
    return df


def bar_time(ts):
    return int(ts.value // 10**9) if (ts.hour or ts.minute) else ts.strftime("%Y-%m-%d")


_BT = {"mtime": None, "data": None}


def bt_results():
    """Latest intraday backtest (data/intraday_backtest.json), re-read when the file changes."""
    from config import DATA_DIR
    f = DATA_DIR / "intraday_backtest.json"
    if not f.exists():
        return None
    m = f.stat().st_mtime
    if m != _BT["mtime"]:
        import json
        _BT.update(mtime=m, data=json.loads(f.read_text(encoding="utf-8")))
    return _BT["data"]


def tested_line(p, tf):
    b = bt_results()
    g = (b or {}).get("groups", {}).get(f"{tf}|{p['type']}")
    if not g or g["trades"] < 20:
        return ("Not backtested on this timeframe (too little data): treat it as practice / paper trading." if tf == "1m"
                else "Too few past trades on this timeframe to judge: treat it as practice / paper trading.")
    verdict = ("It made money on average." if g["avg_net"] > 0.001 else
               "It LOST money on average after costs: paper-trade only." if g["avg_net"] < 0 else
               "It roughly broke even after costs: no real edge.")
    return (f"Backtest of {p['label']} on {TF[tf][4]} candles ({b['stocks']} liquid stocks): {g['trades']} trades, "
            f"{g['win_rate']:.0%} won, {g['avg_net']:+.2%} per trade after costs. {verdict}")


def intraday_plan(p, df, tf, f):
    """Plan for intraday patterns: stop at the pattern low (capped), targets at 2R and 3R, out by the close."""
    c = float(df["close"].iloc[-1])
    pivot = p["pivot"]
    cap = PLAN["stop_max"] * f
    stop = round(max(p["stop"], pivot * (1 - cap)), 2)
    risk = pivot - stop if pivot > stop else pivot * cap
    t1, t2 = round(pivot + 2 * risk, 2), round(pivot + 3 * risk, 2)
    zone_hi = round(pivot * (1 + PLAN["buy_zone"] * f), 2)
    vol = float(df["volume"].tail(50).mean())
    need = int(vol * PLAN["vol_mult"])
    if (p["status"] == "breakout" and c <= stop) or (p["status"] != "breakout" and c < p["stop"]):
        action, msg = "FAILED", f"Price ₹{c:,.2f} broke the stop/pattern low. Setup failed: do not buy."
    elif c > zone_hi:
        action, msg = "EXTENDED", f"Price ₹{c:,.2f} is already {c / pivot - 1:.1%} above the buy point. Don't chase: wait for the next setup."
    elif c >= pivot:
        action, msg = "BUY_ZONE", f"Price is in the buy zone ₹{pivot:,.2f}–₹{zone_hi:,.2f}. Buy only if this {TF[tf][4]} bar closes above ₹{pivot:,.2f}."
    elif (pivot - c) / pivot <= 0.05 * f:
        action, msg = "GET_READY", f"Close to the buy point ₹{pivot:,.2f}. Buy when a {TF[tf][4]} bar CLOSES above it on volume above {need:,}."
    else:
        action, msg = "WATCH", f"Still {(pivot - c) / pivot:.1%} below the buy point ₹{pivot:,.2f}. Nothing to do yet."
    warns = [tested_line(p, tf)]
    if (pivot - stop) / pivot < 0.005:
        warns.insert(0, f"The stop is only {(pivot - stop) / pivot:.2%} away. Brokerage, taxes and slippage cost about 0.1–0.2% per trade, "
                        f"so they eat most of the profit here. Beginners should skip setups this tight (try 15m or 1H).")
    rules = [f"Stop loss ₹{stop:,.2f} ({stop / pivot - 1:.2%}): place it with the buy order.",
             f"Target 1 ₹{t1:,.2f} (2x the risk): sell half, move the stop to your buy price.",
             f"Target 2 ₹{t2:,.2f} (3x the risk): sell the rest."]
    if tf != "1h":
        rules.append("Intraday: exit whatever is left by 3:15 pm. Don't carry an intraday trade overnight.")
    else:
        rules.append("1-hour setups can last 1–5 days. If nothing happens in 3 days, exit.")
    return {"action": action, "action_label": {"BUY_ZONE": "Buy zone", "GET_READY": "Get ready", "WATCH": "Watch",
                                                "EXTENDED": "Extended – don't chase", "FAILED": "Failed – avoid"}[action],
            "message": msg, "pivot": pivot, "zone_low": pivot, "zone_high": zone_hi, "entry": pivot,
            "stop": stop, "stop_pct": round(stop / pivot - 1, 4), "t1": t1, "t2": t2,
            "t2_pct": round(t2 / pivot - 1, 4), "rr": 2.0, "need_volume": need, "avg_volume": int(vol),
            "exit_rules": rules, "warnings": warns,
            "intraday": True}


def analyse_tf(con, symbol, tf):
    df = load(con, symbol, tf)
    if len(df) < 2:
        return {"tf": tf, "label": TF[tf][4], "error": "No data on this timeframe.", "candles": []}
    cup, vcp, flag, f = params(tf)
    n = len(df)
    pats = []
    for p in find_cup_handles(df, cup):
        if p["status"] == "breakout":
            if p["breakout_index"] < n - RECENT_BARS:
                continue
            after = df["low"].iloc[p["breakout_index"] + 1:]
            if len(after) and after.min() <= p["stop"]:
                continue
        pats.append(p)
    pats += find_vcp(df, vcp) + find_flag(df, flag)
    past = [p for p in find_cup_handles(df, cup) if p["status"] == "breakout"]
    unit = "weeks" if tf == "1w" else "bars"
    for p in pats + past:
        p["notes"] = [x.replace(" days", " " + unit).replace("-day", "-" + unit.rstrip("s")).replace("day ", unit.rstrip("s") + " ")
                      for x in p["notes"]]
    for p in pats:
        p["plan"] = make_plan(p, df) if tf == "1w" else intraday_plan(p, df, tf, f)
        p.pop("end_index", None)
        p.pop("breakout_index", None)
    for p in past:
        p.pop("end_index", None)
        p.pop("breakout_index", None)
    s50, s200 = sma(df["close"], 50), sma(df["close"], 200)
    line = lambda s: [{"time": bar_time(t), "value": round(float(v), 2)} for t, v in s.dropna().items()]
    return {
        "tf": tf, "label": TF[tf][4], "scale": round(f, 3), "bars": n,
        "first": str(df.index[0]), "last": str(df.index[-1]),
        "candles": [{"time": bar_time(t), "open": round(r.open, 2), "high": round(r.high, 2), "low": round(r.low, 2),
                     "close": round(r.close, 2), "volume": float(r.volume)} for t, r in df.iterrows()],
        "sma50": line(s50), "sma200": line(s200),
        "patterns": pats, "history": past,
        "rules": {"cup_depth": [round(cup["min_depth"], 4), round(cup["max_depth"], 4)],
                  "flag_pole": round(flag["min_pole_gain"], 4), "vcp_last": round(vcp["max_last_depth"], 4)},
        "note": ("Yahoo intraday data, usually a few minutes behind the live price." if tf in INTRADAY
                 else "Weekly bars built from the daily prices."),
    }


__all__ = ["analyse_tf", "TF", "np"]
