"""Bull flag: a sharp run-up (the pole) followed by a short, gentle pullback (the flag).

        |\\/\\
        |  \\/\\   ← flag: drifts down or sideways, volume falls
        |
        |        ← pole: +20% or more in a few days, on big volume
"""
import numpy as np

from config import FLAG
from scanner.indicators import to_date


def find_flag(df, p=FLAG):
    n = len(df)
    if n < p["max_pole_len"] + p["min_flag_len"] + 5:
        return []
    h, l, c, v = (df[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
    window = p["max_flag_len"] + 1
    top = n - window + int(np.argmax(h[n - window:n - p["min_flag_len"]]))
    flag_len = n - 1 - top
    base_i = max(0, top - p["max_pole_len"])
    bot = base_i + int(np.argmin(l[base_i:top + 1]))
    if bot >= top:
        return []
    gain = h[top] / l[bot] - 1
    if gain < p["min_pole_gain"]:
        return []
    flag_low = l[top + 1:].min()
    retrace = (h[top] - flag_low) / (h[top] - l[bot])
    if retrace > p["max_retrace"]:
        return []
    if h[top + 1:].max() > h[top] * 1.01 and c[-1] <= h[top]:
        return []
    pole_vol, flag_vol = v[bot:top + 1].mean(), v[top + 1:].mean()
    vol_ratio = float(flag_vol / pole_vol) if pole_vol > 0 else None
    status = "breakout" if c[-1] > h[top] else "forming"
    notes = [f"Pole: +{gain:.0%} in {top - bot} days",
             f"Flag: {flag_len} days, gave back {retrace:.0%} of the pole"]
    if vol_ratio is not None:
        notes.append(f"Flag volume is {vol_ratio:.0%} of pole volume" + (" (good)" if vol_ratio < 0.7 else ""))
    score = 50 + (15 if retrace < 0.38 else 5) + (15 if vol_ratio and vol_ratio < 0.7 else 0)
    return [dict(type="flag", label="Bull Flag", status=status, pivot=round(float(h[top]), 2),
                 stop=round(float(flag_low), 2),
                 points=[{"time": to_date(df, bot), "price": round(float(l[bot]), 2), "label": "Pole start"},
                         {"time": to_date(df, top), "price": round(float(h[top]), 2), "label": "Pole top"},
                         {"time": to_date(df, top + 1 + int(np.argmin(l[top + 1:]))),
                          "price": round(float(flag_low), 2), "label": "Flag low"}],
                 metrics=dict(pole_gain=float(gain), retrace=float(retrace), vol_ratio=vol_ratio),
                 notes=notes, score=int(min(100, score)), end_index=n - 1)]
