"""VCP - Volatility Contraction Pattern (Mark Minervini).

   pullback 1: -25%   pullback 2: -12%   pullback 3: -5%   → breakout
   \\/\\        /\\  /\\        /\\/\\        /‾‾‾
       \\/\\  /    \\/    \\/\\  /    \\/  ‾‾‾‾
Each dip is smaller than the one before and volume shrinks: sellers are running out.
"""
import numpy as np

from config import VCP
from scanner.indicators import sma, to_date, zigzag


def find_vcp(df, p=VCP):
    n = len(df)
    if n < 60:
        return []
    d = df.tail(p["lookback"])
    off = n - len(d)
    h, l, c, v = (d[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
    pts = zigzag(h, l, p["zigzag_pct"])
    # Start at the highest swing high of the window: the base begins there.
    highs = [x for x in pts if x[2] == "H"]
    if not highs:
        return []
    start = max(highs, key=lambda x: x[1])
    seq = [x for x in pts if x[0] >= start[0]]
    contractions = []
    for a, b in zip(seq, seq[1:]):
        if a[2] == "H" and b[2] == "L":
            contractions.append((a[0], b[0], (a[1] - b[1]) / a[1]))
    # open leg after the last swing point
    last_i = seq[-1][0] if seq else start[0]
    if seq and seq[-1][2] == "L":
        hi_i = last_i + int(np.argmax(h[last_i:]))
        if hi_i < len(h) - 1:
            lo_i = hi_i + int(np.argmin(l[hi_i:]))
            contractions.append((hi_i, lo_i, (h[hi_i] - l[lo_i]) / h[hi_i]))
    elif seq and seq[-1][2] == "H" and not contractions:
        lo_i = last_i + int(np.argmin(l[last_i:]))
        contractions.append((last_i, lo_i, (h[last_i] - l[lo_i]) / h[last_i]))
    if len(contractions) < 2:
        return []
    depths = [x[2] for x in contractions]
    if depths[0] > p["max_first_depth"] or depths[-1] > p["max_last_depth"]:
        return []
    if any(b > a * p["shrink"] for a, b in zip(depths, depths[1:])):
        return []
    if any(h[x[0]] > start[1] * 1.02 for x in contractions[1:]):
        return []
    # trend template: stock must already be in an uptrend
    s50 = sma(df["close"], 50).iloc[-1]
    if np.isnan(s50) or df["close"].iloc[-1] < s50:
        return []
    pivot = h[contractions[-1][0]]
    vol_dry = float(v[-10:].mean() / v[-50:].mean()) if v[-50:].mean() > 0 else None
    dist = (pivot - c[-1]) / pivot
    if dist < 0:
        status = "breakout" if c[-1] > pivot and dist > -0.05 else None
    else:
        status = "near_pivot" if dist <= p["near_pivot"] else "forming"
    if not status:
        return []
    notes = ["Pullbacks: " + " → ".join(f"{x:.1%}" if x < 0.1 else f"{x:.0%}" for x in depths),
             f"{len(depths)} contractions, each smaller than the last"]
    if vol_dry is not None:
        notes.append(f"Last 10 days volume is {vol_dry:.0%} of the 50-day average"
                     + (" (drying up: good)" if vol_dry < 0.8 else ""))
    score = 50 + 10 * min(3, len(depths) - 1) + (10 if vol_dry and vol_dry < 0.8 else 0) \
        + (10 if depths[-1] < 0.06 else 0)
    points = []
    for a, b, _ in contractions:
        points.append({"time": to_date(df, off + a), "price": round(float(h[a]), 2), "label": "Swing high"})
        points.append({"time": to_date(df, off + b), "price": round(float(l[b]), 2), "label": "Swing low"})
    return [dict(type="vcp", label="VCP", status=status, pivot=round(float(pivot), 2),
                 stop=round(float(l[contractions[-1][1]]), 2), points=points,
                 metrics=dict(depths=depths, vol_dry=vol_dry), notes=notes,
                 score=int(min(100, score)), end_index=n - 1)]
