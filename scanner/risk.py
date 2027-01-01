"""Manipulation-risk score (0-100). It does NOT say a stock is manipulated: it counts the
warning signs that make a stock easy to push around (operator / pump-and-dump behaviour).

Signs checked:
  1. On NSE's ASM or GSM surveillance list (the exchange itself is watching it)
  2. Very low liquidity: little money changes hands daily, so a few big orders move the price
  3. Volume spikes many times above normal with no gradual build-up
  4. Strings of upper-circuit-like days (closing at the day's high after a big jump)
  5. A huge price run-up in a short time
  6. Very high day-to-day volatility
"""
import numpy as np

from scanner.indicators import avg_traded_value_cr


def risk_score(df, surveillance=None):
    score, reasons = 0, []
    surveillance = surveillance or []

    for s in surveillance:
        if s["list"] == "GSM":
            score += 35
            reasons.append(f"On NSE GSM list ({s['stage']}): exchange flags serious concerns")
        elif s["list"].startswith("ASM"):
            pts = 25 if "II" in (s["stage"] or "") or "IV" in (s["stage"] or "") else 18
            score += pts
            reasons.append(f"On NSE {s['list']} list ({s['stage']}): unusual price/volume moves")

    tv = avg_traded_value_cr(df, 20)
    if tv < 1:
        score += 20
        reasons.append(f"Very low liquidity: only ₹{tv:.2f} Cr traded per day")
    elif tv < 5:
        score += 10
        reasons.append(f"Low liquidity: ₹{tv:.1f} Cr traded per day")

    v = df["volume"].to_numpy(float)
    c = df["close"].to_numpy(float)
    h = df["high"].to_numpy(float)
    if len(v) > 40:
        base = np.median(v[-90:-20]) if len(v) > 90 else np.median(v[:-20])
        spike = v[-20:].max() / base if base > 0 else 0
        if spike >= 15:
            score += 15
            reasons.append(f"Volume spike {spike:.0f}x the normal level in the last month")
        elif spike >= 7:
            score += 8
            reasons.append(f"Volume spike {spike:.0f}x the normal level in the last month")

    if len(c) > 2:
        ret = np.diff(c) / c[:-1]
        last = slice(-60, None)
        circuit = (ret[last] >= 0.045) & (np.abs(h[1:][last] - c[1:][last]) / c[1:][last] < 0.002)
        nc = int(circuit.sum())
        if nc >= 4:
            score += 15
            reasons.append(f"{nc} upper-circuit-like days (big jump, closed at the high) in 3 months")
        elif nc >= 2:
            score += 6
            reasons.append(f"{nc} upper-circuit-like days in 3 months")
        vol = float(np.std(ret[-20:]) * np.sqrt(250)) if len(ret) >= 20 else 0
        if vol > 0.9:
            score += 10
            reasons.append(f"Extreme volatility ({vol:.0%} annualised)")

    if len(c) > 63:
        run = c[-1] / c[-64] - 1
        if run > 1.5:
            score += 15
            reasons.append(f"Price up {run:.0%} in 3 months")
        elif run > 0.8:
            score += 8
            reasons.append(f"Price up {run:.0%} in 3 months")

    score = int(min(100, score))
    level = "High" if score >= 45 else "Medium" if score >= 20 else "Low"
    if not reasons:
        reasons.append("No warning signs found")
    return {"score": score, "level": level, "reasons": reasons, "traded_value_cr": round(tv, 2)}
