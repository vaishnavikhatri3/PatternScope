"""IPO base: the first sideways range a newly listed stock builds after its listing-time high.

  listing high (pivot) ──►  ┌───────────────────────┐ ──► breakout = first close above it
                            │  at least 3 weeks of  │
                            │  sideways movement    │
                            └───────────────────────┘
Fresh listings have no old sellers sitting at higher prices ("overhead supply"),
so a clean breakout from the first base can move fast. The same is true in reverse:
thin trading makes them easy to push around, so always read the risk score with it.
"""
from datetime import datetime

import numpy as np

from config import IPO
from scanner.indicators import to_date


def _listing_ok(df, listing_date):
    """True when our price history really starts at the listing (not cut off by the download window)."""
    if not listing_date:
        return False
    ld = datetime.strptime(listing_date, "%Y-%m-%d")
    return abs((df.index[0].to_pydatetime() - ld).days) <= 10


def ipo_base_events(df, listing_date, p=IPO):
    """All IPO-base breakouts in the history, plus the current base (if any)."""
    if len(df) < p["min_base_len"] + 2 or not _listing_ok(df, listing_date):
        return []
    h, l, c, v = (df[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
    vol50 = df["volume"].rolling(50, min_periods=5).mean().to_numpy(float)
    first = df.index[0]
    out = []
    run_hi = 0                                    # index of the highest high so far
    for t in range(1, len(df)):
        age = (df.index[t] - first).days
        if age > p["max_age_days"]:
            break
        if h[t - 1] >= h[run_hi]:
            run_hi = t - 1
        base_len = t - run_hi
        if c[t] > h[run_hi] and base_len >= p["min_base_len"]:
            low_i = run_hi + int(np.argmin(l[run_hi:t]))
            depth = (h[run_hi] - l[low_i]) / h[run_hi]
            if depth <= p["max_depth"]:
                vm = float(v[t] / vol50[t - 1]) if vol50[t - 1] > 0 else None
                out.append(_pattern(df, run_hi, low_i, t, "breakout", depth, base_len, vm, p))
    # current base still open?
    n = len(df)
    age = (df.index[-1] - first).days
    hi = int(np.argmax(h))
    base_len = n - 1 - hi
    if age <= p["max_age_days"] and base_len >= p["min_base_len"]:
        low_i = hi + int(np.argmin(l[hi:]))
        depth = (h[hi] - l[low_i]) / h[hi]
        dist = (h[hi] - c[-1]) / h[hi]
        if depth <= p["max_depth"] and dist <= p["max_dist"]:
            status = "near_pivot" if dist <= p["near_pivot"] else "in_base"
            out.append(_pattern(df, hi, low_i, n - 1, status, depth, base_len, None, p))
    return out


def _pattern(df, hi, low_i, t, status, depth, base_len, vm, p):
    h, l, c = df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float)
    tight = float(np.std(c[max(hi, t - 10):t + 1]) / np.mean(c[max(hi, t - 10):t + 1]))
    notes = [f"Base {base_len} days long after the high of {h[hi]:.2f}",
             f"Base depth {depth:.0%}" + (" (shallow: strong)" if depth <= 0.25 else " (deep: weaker)"),
             f"Last 10 days price spread {tight:.1%}" + (" (tight)" if tight < 0.04 else "")]
    score = 50 + (15 if depth <= 0.25 else 5) + (10 if tight < 0.04 else 0) + (5 if base_len >= 25 else 0)
    res = dict(type="ipo_base", label="IPO Base", status=status,
               pivot=round(float(h[hi]), 2), stop=round(float(l[low_i]), 2),
               points=[{"time": to_date(df, hi), "price": round(float(h[hi]), 2), "label": "Base high"},
                       {"time": to_date(df, low_i), "price": round(float(l[low_i]), 2), "label": "Base low"}],
               metrics=dict(depth=float(depth), base_len=int(base_len), tightness=tight,
                            breakout_vol_mult=vm),
               notes=notes, end_index=int(t))
    if status == "breakout":
        score += 15 if vm and vm >= p["breakout_vol_mult"] else 0
        res.update(breakout_index=int(t), breakout_date=to_date(df, t), breakout_price=round(float(c[t]), 2))
        res["points"].append({"time": to_date(df, t), "price": round(float(c[t]), 2), "label": "Breakout"})
        notes.append(f"Breakout on {(vm or 0):.1f}x average volume"
                     + (" (confirmed)" if vm and vm >= p["breakout_vol_mult"] else " (weak volume)"))
    res["score"] = int(min(100, score))
    return res
