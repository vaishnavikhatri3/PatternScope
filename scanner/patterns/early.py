"""Early-listing setups: catching the first run of a new IPO (like ₹200 → ₹350), before an IPO base can form.

FIRST-WEEK HIGH breakout                       ISSUE-PRICE reclaim
  the highest price of the first 3 days          a stock that fell BELOW its IPO price
  is the pivot. The first close above it          (everyone who got shares is losing) and
  (on day 4 or later, within ~8 weeks)            then closes back ABOVE it. Sellers who
  means the listing-day sellers are done          wanted out at break-even are gone.
  and fresh buyers are in control.

        ┌ first-3-day high ─────────── ▲ close above = buy      issue ──────────▲ reclaim = buy
        │ ╲    ╱╲                                                        ╲__╱╲_╱
        │  ╲__╱  ╲_╱                                                     (below issue price)

LISTING-DAY HIGH breakout: first close above the day-1 high within 10 days. Started as a backtest-only
test; it did best of all setups (+3.6% per trade over 157 trades), so it is now shown as a signal too.
Volume is compared with the average since listing, leaving out the listing day itself
(day 1 always has huge volume, so a 50-day average would be meaningless this early).
"""
import numpy as np

from config import EARLY
from scanner.indicators import to_date
from scanner.patterns.ipo_base import _listing_ok


def _vol_mult(v, t):
    base = v[1:t]
    m = float(np.mean(base)) if len(base) else 0.0
    return float(v[t] / m) if m > 0 else None


def _make(df, typ, label, status, pivot, pivot_i, low_i, t, vm, notes, p):
    l, c = df["low"].to_numpy(float), df["close"].to_numpy(float)
    stop = float(l[low_i])
    score = 50 + (15 if vm and vm >= p["vol_mult"] else 0)
    res = dict(type=typ, label=label, status=status, pivot=round(float(pivot), 2), stop=round(stop, 2),
               points=[{"time": to_date(df, pivot_i), "price": round(float(pivot), 2), "label": "Pivot"},
                       {"time": to_date(df, low_i), "price": round(stop, 2), "label": "Low"}],
               metrics=dict(breakout_vol_mult=vm, days_since_listing=int(t),
                            depth=float((pivot - stop) / pivot) if pivot else None),
               notes=notes, end_index=int(t))
    if status == "breakout":
        res.update(breakout_index=int(t), breakout_date=to_date(df, t), breakout_price=round(float(c[t]), 2))
        res["points"].append({"time": to_date(df, t), "price": round(float(c[t]), 2), "label": "Breakout"})
        notes.append(f"Breakout on {(vm or 0):.1f}x the average volume since listing"
                     + (" (confirmed)" if vm and vm >= p["vol_mult"] else " (weak volume)"))
    res["score"] = int(min(100, score))
    return res


def first_week_high(df, listing_date, p=EARLY, include_current=True):
    if len(df) < p["fw_days"] + 1 or not _listing_ok(df, listing_date):
        return []
    h, l, c, v = (df[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
    k = p["fw_days"]
    piv_i = int(np.argmax(h[:k]))
    piv = h[piv_i]
    last = min(len(df), p["fw_window"])
    for t in range(k, last):
        if c[t] > piv:
            low_i = 1 + int(np.argmin(l[1:t])) if t > 1 else 0
            vm = _vol_mult(v, t)
            notes = [f"Highest price of the first {k} trading days: ₹{piv:,.2f}",
                     f"Closed above it on trading day {t + 1} after listing"]
            return [_make(df, "first_week", "First-week high", "breakout", piv, piv_i, low_i, t, vm, notes, p)]
    n = len(df)
    if include_current and n < p["fw_window"]:
        low_i = 1 + int(np.argmin(l[1:])) if n > 1 else 0
        dist = (piv - c[-1]) / piv
        if dist <= p["max_dist"] and c[-1] > l[low_i]:
            st = "near_pivot" if dist <= p["near_pivot"] else "in_base"
            notes = [f"Highest price of the first {k} trading days: ₹{piv:,.2f}",
                     f"Price is {dist:.1%} below it, {n} trading days after listing"]
            return [_make(df, "first_week", "First-week high", st, piv, piv_i, low_i, n - 1, None, notes, p)]
    return []


def issue_reclaim(df, listing_date, issue_price, p=EARLY, include_current=True):
    if not issue_price or len(df) < p["below_days"] + 2 or not _listing_ok(df, listing_date):
        return []
    h, l, c, v = (df[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
    ip = float(issue_price)
    out, below = [], 0
    last = min(len(df), p["reclaim_window"])
    for t in range(1, last):
        if c[t - 1] < ip:
            below += 1
        if c[t] > ip and c[t - 1] <= ip and below >= p["below_days"]:
            start = max(0, t - below - 5)
            low_i = start + int(np.argmin(l[start:t]))
            vm = _vol_mult(v, t)
            notes = [f"Closed below the IPO price ₹{ip:,.2f} on {below} days",
                     f"Lowest point ₹{l[low_i]:,.2f} ({l[low_i] / ip - 1:.0%} under the IPO price)",
                     "Back above the IPO price: the break-even sellers are mostly gone"]
            out.append(_make(df, "issue_reclaim", "Issue-price reclaim", "breakout", ip, low_i, low_i, t, vm, notes, p))
            below = 0
    if include_current:
        n = len(df)
        recent_below = int((c[-p["below_window"]:] < ip).sum())
        if c[-1] <= ip and recent_below >= p["below_days"] and n <= p["reclaim_window"]:
            dist = (ip - c[-1]) / ip
            start = max(0, n - p["below_window"])
            low_i = start + int(np.argmin(l[start:]))
            if dist <= p["max_dist"]:
                st = "near_pivot" if dist <= p["near_pivot"] else "in_base"
                notes = [f"Below the IPO price ₹{ip:,.2f} on {recent_below} of the last {p['below_window']} days",
                         f"Price is {dist:.1%} under it. A close back above ₹{ip:,.2f} on good volume is the signal"]
                out.append(_make(df, "issue_reclaim", "Issue-price reclaim", st, ip, low_i, low_i, n - 1, None, notes, p))
    return out


def listing_day_high(df, listing_date, p=EARLY, include_current=True):
    """First close above the listing-day high within 10 trading days."""
    if len(df) < 2 or not _listing_ok(df, listing_date):
        return []
    h, l, c, v = (df[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
    win = p["ld_window"]
    for t in range(1, min(len(df), win)):
        if c[t] > h[0]:
            low_i = int(np.argmin(l[:t]))
            notes = [f"Listing-day high ₹{h[0]:,.2f}", f"Closed above it on trading day {t + 1}"]
            return [_make(df, "listing_high", "Listing-day high", "breakout", h[0], 0, low_i, t, _vol_mult(v, t), notes, p)]
    n = len(df)
    if include_current and n < win:
        low_i = int(np.argmin(l))
        dist = (h[0] - c[-1]) / h[0]
        if dist <= p["max_dist"]:
            st = "near_pivot" if dist <= p["near_pivot"] else "in_base"
            notes = [f"Listing-day high ₹{h[0]:,.2f}; price is {dist:.1%} below it",
                     f"Day {n} of {win}: a close above ₹{h[0]:,.2f} is the signal"]
            return [_make(df, "listing_high", "Listing-day high", st, h[0], 0, low_i, n - 1, None, notes, p)]
    return []
