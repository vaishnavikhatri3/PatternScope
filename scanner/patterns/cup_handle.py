"""Cup & Handle detector (William O'Neil's classic base).

          left rim                    right rim  ← pivot / buy point = right-rim high
            ___                          ___  /
           /   \\                        /   \\/  ← handle: small dip on falling volume
          /     \\                      /
         /       \\____________________/        ← cup: a rounded "U" bottom
  prior uptrend

How it works, step by step (only past data is used at every point, so the same code backtests):
 1. Find swing highs (pivots). Every pair of swing highs (L, R) is a candidate cup.
 2. The cup between them must be 3 weeks to 1 year long, 12-50% deep, U-shaped, and
    no bar inside may rise above the rims.
 3. Walk forward from the right rim. The handle is the dip that follows. It must stay
    shallow (2-15%) and in the upper half of the cup, and last 1-5 weeks.
 4. The first close above the right rim after a valid handle is the breakout.
"""
import numpy as np

from config import CUP
from scanner.indicators import pivot_highs, to_date


def _score(m):
    s = 40
    s += 15 if 0.15 <= m["depth"] <= 0.35 else 5
    s += min(15, int((m["roundness"] - 0.45) * 60)) if m["roundness"] > 0.45 else 0
    if m["handle_depth"] is not None:
        s += 10 if 0.04 <= m["handle_depth"] <= 0.12 else 4
    if m["handle_vol_ratio"] is not None and m["handle_vol_ratio"] < 0.9:
        s += 10
    if m["prior_gain"] is not None and m["prior_gain"] >= 0.30:
        s += 5
    if m.get("breakout_vol_mult") and m["breakout_vol_mult"] >= CUP["breakout_vol_mult"]:
        s += 10
    return max(0, min(100, s))


def find_cup_handles(df, p=CUP):
    """Return every cup & handle in df: breakouts (past and recent) and the one still forming."""
    n = len(df)
    k = p["pivot_order"]
    if n < p["min_cup_len"] + p["min_handle_len"] + k:
        return []
    o, h, l, c, v = (df[x].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
    vol50 = df["volume"].rolling(50, min_periods=10).mean().to_numpy(float)
    piv = pivot_highs(h, k)
    found = {}

    for R in piv:
        cup = None
        for L in piv:                      # earliest valid left rim = the widest cup
            span = R - L
            if span > p["max_cup_len"]:
                continue
            if span < p["min_cup_len"]:
                break
            Lh, Rh = h[L], h[R]
            if not (p["rim_low"] <= Rh / Lh <= p["rim_high"]):
                continue
            if h[L + 1:R].max() > max(Lh, Rh):
                continue
            B = L + 1 + int(np.argmin(l[L + 1:R]))
            Bl = l[B]
            depth = (Lh - Bl) / Lh
            if not (p["min_depth"] <= depth <= p["max_depth"]):
                continue
            pos = (B - L) / span
            if not (0.2 <= pos <= 0.8):
                continue
            top = min(Lh, Rh)
            roundness = float(np.mean(c[L:R + 1] <= Bl + 0.4 * (top - Bl)))
            if roundness < p["min_roundness"]:
                continue
            prior_gain = None
            if L >= 40:
                start = max(0, L - 90)
                prior_gain = float(c[L] / l[start:L].min() - 1)
                if prior_gain < p["min_prior_gain"]:
                    continue
            cup = dict(L=L, B=B, R=R, depth=float(depth), roundness=roundness,
                       prior_gain=prior_gain, mid=Bl + 0.5 * (top - Bl))
            break
        if not cup:
            continue

        Rh = h[R]
        status, t_end, hl_i = "handle_building", n - 1, None
        breakout_vol = None
        for t in range(R + 1, n):
            if c[t] > Rh:
                handle_len = t - R - 1
                if handle_len < p["min_handle_len"] or hl_i is None:
                    status = "no_handle"
                else:
                    hd = (Rh - l[hl_i]) / Rh
                    status = "breakout" if hd >= p["min_handle_depth"] else "no_handle"
                    if t < R + k:
                        status = "no_handle"     # right rim not yet confirmed as a pivot
                    breakout_vol = float(v[t] / vol50[t - 1]) if vol50[t - 1] > 0 else None
                t_end = t
                break
            if hl_i is None or l[t] < l[hl_i]:
                hl_i = t
            if (Rh - l[hl_i]) / Rh > p["max_handle_depth"] or l[hl_i] < cup["mid"]:
                status, t_end = "failed", t
                break
            if t - R > p["max_handle_len"]:
                status, t_end = "expired", t
                break
        if status in ("no_handle", "failed", "expired"):
            continue
        if status == "handle_building":
            handle_len = n - 1 - R
            if hl_i is not None and handle_len >= p["min_handle_len"] and \
                    (Rh - l[hl_i]) / Rh >= p["min_handle_depth"]:
                status = "forming"
        if n - 1 < R + k:                  # right rim must be a confirmed pivot
            continue

        L, B = cup["L"], cup["B"]
        hd = None if hl_i is None else float((Rh - l[hl_i]) / Rh)
        cup_vol = v[L:R + 1].mean()
        h_end = t_end if status == "breakout" else n
        handle_vol = v[R + 1:h_end].mean() if h_end > R + 1 else None
        m = dict(depth=cup["depth"], roundness=cup["roundness"], prior_gain=cup["prior_gain"],
                 cup_len=int(R - L), handle_len=int((t_end if status == "breakout" else n) - R - 1),
                 handle_depth=hd,
                 handle_vol_ratio=None if handle_vol is None or cup_vol == 0 else float(handle_vol / cup_vol),
                 breakout_vol_mult=breakout_vol)
        stop = l[hl_i] if hl_i is not None else Bl
        pts = [{"time": to_date(df, L), "price": round(h[L], 2), "label": "Left rim"},
               {"time": to_date(df, B), "price": round(l[B], 2), "label": "Cup bottom"},
               {"time": to_date(df, R), "price": round(Rh, 2), "label": "Right rim"}]
        if hl_i is not None:
            pts.append({"time": to_date(df, hl_i), "price": round(l[hl_i], 2), "label": "Handle low"})
        notes = [f"Cup {m['cup_len']} days long, {m['depth']:.0%} deep",
                 f"U-shape score {m['roundness']:.0%} (time spent near the bottom)"]
        if m["prior_gain"] is None:
            notes.append("Not enough history before the cup to check the prior uptrend (new listing)")
        else:
            notes.append(f"Prior uptrend into the left rim: +{m['prior_gain']:.0%}")
        if hd is not None:
            notes.append(f"Handle {m['handle_len']} days, {hd:.1%} deep")
        if m["handle_vol_ratio"] is not None:
            notes.append(f"Handle volume is {m['handle_vol_ratio']:.0%} of cup volume"
                         + (" (drying up: good)" if m["handle_vol_ratio"] < 0.9 else " (not drying up)"))
        res = dict(type="cup_handle", label="Cup & Handle", status=status,
                   pivot=round(float(Rh), 2), stop=round(float(stop), 2),
                   points=pts, metrics=m, notes=notes, end_index=int(t_end))
        if status == "breakout":
            res["breakout_index"] = int(t_end)
            res["breakout_date"] = to_date(df, t_end)
            res["breakout_price"] = round(float(c[t_end]), 2)
            pts.append({"time": to_date(df, t_end), "price": round(float(c[t_end]), 2), "label": "Breakout"})
            vm = breakout_vol or 0
            notes.append(f"Breakout on {vm:.1f}x average volume"
                         + (" (confirmed)" if vm >= p["breakout_vol_mult"] else " (weak volume: be careful)"))
        res["score"] = _score(m)
        key = t_end if status == "breakout" else "current"
        if key not in found or res["score"] > found[key]["score"]:
            found[key] = res
    return sorted(found.values(), key=lambda r: r["end_index"])
