"""Turn a detected pattern into a clear trade plan: when to buy, where the stop is, when to sell.

  ENTRY   Buy only when a day CLOSES above the pivot, on volume >= 1.4x normal,
          and only while the price is within 5% above the pivot (the "buy zone").
  STOP    Below the pattern low, never more than 8% under your entry. No exceptions.
  EXIT 1  At +20% (target 1): sell half, then move the stop on the rest up to your entry
          price, so the trade can no longer lose money.
  EXIT 2  Keep the other half while the price closes above its 20-day average.
          Sell it on the first close below that average, or at target 2 (the pattern's
          measured move: pivot + height of the pattern).
  TIME    If after 40 trading days the trade is up less than 5%, exit: it isn't working.
"""
import numpy as np

from config import PLAN
from scanner.indicators import sma

ACTIONS = {
    "BUY_ZONE": "Buy zone",
    "GET_READY": "Get ready",
    "WATCH": "Watch",
    "EXTENDED": "Extended – don't chase",
    "FAILED": "Failed – avoid",
}


def pattern_height(p):
    prices = [x["price"] for x in p["points"] if x["label"] != "Breakout"]
    return (max(prices) - min(prices)) if prices else 0.0


def levels(p, entry=None, rules=PLAN):
    """Stop and targets for a given entry price (defaults to the pivot)."""
    pivot = p["pivot"]
    entry = entry or pivot
    stop = max(p["stop"], entry * (1 - rules["stop_max"]))
    t1 = entry * (1 + rules["t1"])
    t2 = max(pivot + pattern_height(p), t1 * 1.10)
    return round(stop, 2), round(t1, 2), round(t2, 2)


def make_plan(p, df, risk=None, market=None, rules=PLAN):
    c = float(df["close"].iloc[-1])
    vol50 = float(df["volume"].tail(50).mean())
    pivot = p["pivot"]
    zone_hi = round(pivot * (1 + rules["buy_zone"]), 2)
    stop, t1, t2 = levels(p, None, rules)
    need_vol = int(vol50 * rules["vol_mult"])
    dist = (pivot - c) / pivot

    if p["status"] == "breakout" and c <= stop:
        action = "FAILED"
        msg = f"After the breakout the price fell to ₹{c:,.2f}, at or below the stop ₹{stop:,.2f}. The breakout failed: do not buy."
    elif p["status"] != "breakout" and c < p["stop"]:
        action = "FAILED"
        msg = f"Price ₹{c:,.2f} broke below the pattern low ₹{p['stop']:,.2f}. The pattern is broken: do not buy."
    elif c > zone_hi:
        action = "EXTENDED"
        msg = (f"Price ₹{c:,.2f} is {c / pivot - 1:.1%} above the buy point. Buying now means a wider stop and worse odds. "
               f"Wait for a pullback towards ₹{pivot:,.2f}–₹{zone_hi:,.2f}, or for the next base.")
    elif c >= pivot:
        action = "BUY_ZONE"
        vm = p["metrics"].get("breakout_vol_mult")
        if vm is not None and vm >= rules["vol_mult"]:
            tail = f"Breakout volume was strong ({vm:.1f}x normal). A valid entry: buy near today's close."
        elif vm is not None:
            tail = (f"Breakout volume was weak ({vm:.1f}x normal). Buy only if a day trades above "
                    f"{need_vol:,} shares, or take half size.")
        else:
            tail = f"Check that volume on the breakout day is above {need_vol:,} shares (1.4x normal) before buying."
        msg = f"Price is inside the buy zone ₹{pivot:,.2f}–₹{zone_hi:,.2f}. " + tail
    elif dist <= 0.05:
        action = "GET_READY"
        msg = (f"Only {dist:.1%} below the buy point. Set a price alert at ₹{pivot:,.2f}. "
               f"Buy when a day CLOSES above ₹{pivot:,.2f} with volume above {need_vol:,} shares.")
    else:
        action = "WATCH"
        msg = (f"Still {dist:.1%} below the buy point. Nothing to do yet: keep it on the watchlist and "
               f"wait for the price to come within 5% of ₹{pivot:,.2f}.")

    entry_ref = min(max(c, pivot), zone_hi) if action == "BUY_ZONE" else pivot
    stop_e, t1_e, t2_e = levels(p, entry_ref, rules)
    rr = (t1_e - entry_ref) / (entry_ref - stop_e) if entry_ref > stop_e else None

    warnings = []
    if market and not market.get("ok", True):
        warnings.append(f"Market is in a {market['status'].lower()}: most breakouts fail now. Use half size or wait.")
    if risk and risk["level"] == "High":
        warnings.append("High manipulation risk: the price can be pushed around. Skip it, or use very small size.")
    elif risk and risk["level"] == "Medium":
        warnings.append("Medium manipulation risk: use smaller size than usual.")
    if risk and risk.get("traded_value_cr", 99) < 1:
        warnings.append("Very little trading each day: it may be hard to sell when the stop is hit.")
    if rr is not None and rr < 2:
        warnings.append(f"Reward/risk is only {rr:.1f} : 1 (aim for 2 : 1 or better).")
    s50 = sma(df["close"], 50).iloc[-1]
    if not np.isnan(s50) and c < s50:
        warnings.append("Price is below its 50-day average: the trend is not up yet.")

    return {
        "action": action, "action_label": ACTIONS[action], "message": msg,
        "pivot": pivot, "zone_low": pivot, "zone_high": zone_hi, "entry": round(entry_ref, 2),
        "stop": stop_e, "stop_pct": round(stop_e / entry_ref - 1, 4),
        "t1": t1_e, "t2": t2_e, "t2_pct": round(t2_e / entry_ref - 1, 4),
        "rr": None if rr is None else round(rr, 2),
        "need_volume": need_vol, "avg_volume": int(vol50),
        "exit_rules": [
            f"Stop loss ₹{stop_e:,.2f} ({stop_e / entry_ref - 1:.1%}). Place the order the same day you buy. Never move it lower.",
            f"Target 1 ₹{t1_e:,.2f} (+{rules['t1']:.0%}): sell half, and move the stop on the rest up to your buy price.",
            f"Keep the rest while the price closes above its {rules['trail_ma']}-day average. "
            f"Sell on the first close below it, or at target 2 ₹{t2_e:,.2f} (+{t2_e / entry_ref - 1:.0%}).",
            f"Time stop: if after {rules['time_stop_days']} trading days the trade is up less than "
            f"{rules['time_stop_gain']:.0%}, sell and use the money elsewhere.",
        ],
        "warnings": warnings,
    }
