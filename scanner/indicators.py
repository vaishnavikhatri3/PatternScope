"""Small building blocks shared by the pattern detectors."""
import numpy as np
import pandas as pd


def sma(series, n):
    return series.rolling(n, min_periods=n).mean()


def pivot_highs(high, order):
    """Index i is a swing high if high[i] is the highest bar within `order` bars on each side.
    The last `order` bars can never be pivots: they are not confirmed yet (no look-ahead)."""
    h = np.asarray(high, dtype=float)
    out = []
    for i in range(order, len(h) - order):
        window = h[i - order:i + order + 1]
        if h[i] == window.max() and np.argmax(window) == order:
            out.append(i)
    return out


def zigzag(high, low, pct):
    """Alternating swing points that are at least `pct` apart. Returns [(index, price, 'H'|'L')]."""
    h, l = np.asarray(high, float), np.asarray(low, float)
    pts, trend, hi_i, lo_i = [], None, 0, 0
    for i in range(1, len(h)):
        if trend is None:
            if h[i] > h[hi_i]:
                hi_i = i
            if l[i] < l[lo_i]:
                lo_i = i
            if hi_i > lo_i and h[hi_i] >= l[lo_i] * (1 + pct):
                pts.append((lo_i, l[lo_i], "L"))
                trend = "up"
            elif lo_i > hi_i and l[lo_i] <= h[hi_i] * (1 - pct):
                pts.append((hi_i, h[hi_i], "H"))
                trend = "down"
        elif trend == "up":
            if h[i] >= h[hi_i]:
                hi_i = i
            elif l[i] <= h[hi_i] * (1 - pct):
                pts.append((hi_i, h[hi_i], "H"))
                trend, lo_i = "down", i
        else:
            if l[i] <= l[lo_i]:
                lo_i = i
            elif h[i] >= l[lo_i] * (1 + pct):
                pts.append((lo_i, l[lo_i], "L"))
                trend, hi_i = "up", i
    return pts


def avg_traded_value_cr(df, n=20):
    """Average daily traded value (close x volume) in crore rupees."""
    tv = (df["close"] * df["volume"]).tail(n)
    return float(tv.mean() / 1e7) if len(tv) else 0.0


def pct_change(series, n):
    if len(series) <= n:
        return None
    return float(series.iloc[-1] / series.iloc[-1 - n] - 1)


def trend_info(df):
    c = df["close"]
    s50, s200 = sma(c, 50), sma(c, 200)
    hi52 = df["high"].tail(250).max()
    info = {
        "close": round(float(c.iloc[-1]), 2),
        "chg_1d": pct_change(c, 1),
        "chg_1m": pct_change(c, 21),
        "chg_3m": pct_change(c, 63),
        "chg_6m": pct_change(c, 126),
        "sma50": None if np.isnan(s50.iloc[-1]) else round(float(s50.iloc[-1]), 2),
        "sma200": None if np.isnan(s200.iloc[-1]) else round(float(s200.iloc[-1]), 2),
        "from_high": float(c.iloc[-1] / hi52 - 1),
        "bars": len(df),
    }
    info["above_50"] = info["sma50"] is not None and info["close"] > info["sma50"]
    info["above_200"] = info["sma200"] is not None and info["close"] > info["sma200"]
    return info


def to_date(df, i):
    """Daily bars → 'YYYY-MM-DD'. Intraday bars (they have a clock time) → seconds, India time shown as-is on the chart."""
    ts = df.index[int(i)]
    if ts.hour or ts.minute:
        return int(ts.value // 10**9)
    return ts.strftime("%Y-%m-%d")


def series_points(df, col):
    s = df[col].dropna()
    return [{"time": d.strftime("%Y-%m-%d"), "value": round(float(v), 2)} for d, v in s.items()]


def candles(df):
    return [{"time": d.strftime("%Y-%m-%d"), "open": round(r.open, 2), "high": round(r.high, 2),
             "low": round(r.low, 2), "close": round(r.close, 2), "volume": float(r.volume)}
            for d, r in df.iterrows()]


__all__ = ["sma", "pivot_highs", "zigzag", "avg_traded_value_cr", "trend_info", "to_date",
           "series_points", "candles", "pct_change", "pd"]
