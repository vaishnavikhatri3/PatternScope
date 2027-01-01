"""Backtest: how did past breakouts actually perform, and which exit plan worked better?

Every breakout found in history (cup & handle and IPO base) is traded two ways:

SIMPLE    Buy at the breakout-day close. Stop at the pattern low (max 8% below entry).
          Sell everything at +20%, or after 60 trading days.

FULL PLAN (the plan shown in the app)
          Buy at the breakout-day close ONLY if it is within 5% of the pivot (no chasing).
          Same stop. At +20% sell half and move the stop to the entry price.
          Sell the rest on the first close below the 20-day average, or at target 2.
          Time stop: after 40 days, if up less than 5% and target 1 not hit, sell.

If a stop and a target are touched on the same day we assume the stop (worst case).
The risk score and market trend are measured with data up to the breakout day only.

    python -m scanner.backtest
"""
import numpy as np
import pandas as pd

from config import BACKTEST, BENCHMARK, PLAN
from scanner import db, ipo
from scanner.indicators import sma
from scanner.market import market_series
from scanner.patterns import history_patterns
from scanner.risk import risk_score
from scanner.tradeplan import levels


def simulate(df, p, rules=BACKTEST):
    """SIMPLE: fixed stop, fixed +20% target, 60-day limit."""
    i = p["breakout_index"]
    entry = float(df["close"].iloc[i])
    stop = max(p["stop"], entry * (1 - rules["stop_pct"]))
    target = entry * (1 + rules["target_pct"])
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    last = min(len(df) - 1, i + rules["max_hold"])
    for t in range(i + 1, last + 1):
        if o[t] <= stop:
            return entry, o[t], t, "stop (gap down)"
        if l[t] <= stop:
            return entry, stop, t, "stop"
        if o[t] >= target:
            return entry, o[t], t, "target (gap up)"
        if h[t] >= target:
            return entry, target, t, "target"
    if last < i + rules["max_hold"]:
        return entry, c[last], last, "open"
    return entry, c[last], last, "time exit"


def simulate_plan(df, p, rules=PLAN):
    """FULL PLAN. Returns None when the breakout closed too far above the pivot to buy."""
    i = p["breakout_index"]
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    entry = c[i]
    if entry > p["pivot"] * (1 + rules["buy_zone"]):
        return None
    stop, t1, t2 = levels(p, entry, rules)
    ma = sma(df["close"], rules["trail_ma"]).to_numpy(float)
    n = len(df)
    last = min(n - 1, i + rules["max_hold"])
    half_ret = None

    def done(px, t, why):
        rest = px / entry - 1
        ret = rest if half_ret is None else rules["partial"] * half_ret + (1 - rules["partial"]) * rest
        return {"return": float(ret), "exit_reason": why, "days": int(t - i), "exit_date": df.index[t].strftime("%Y-%m-%d"),
                "half_booked": half_ret is not None}

    for t in range(i + 1, last + 1):
        if half_ret is None:
            if o[t] <= stop:
                return done(o[t], t, "stop (gap down)")
            if l[t] <= stop:
                return done(stop, t, "stop")
            if h[t] >= t1:
                half_ret = max(o[t], t1) / entry - 1
                stop = max(stop, entry)
                if h[t] >= t2:
                    return done(max(o[t], t2), t, "target 2")
                continue
            if t - i >= rules["time_stop_days"] and c[t] < entry * (1 + rules["time_stop_gain"]):
                return done(c[t], t, "time stop")
        else:
            if o[t] <= stop:
                return done(o[t], t, "half booked, rest at entry")
            if l[t] <= stop:
                return done(stop, t, "half booked, rest at entry")
            if h[t] >= t2:
                return done(max(o[t], t2), t, "target 2")
            if not np.isnan(ma[t]) and c[t] < ma[t]:
                return done(c[t], t, "half booked, rest trailed")
    r = done(c[last], last, "open" if last < i + rules["max_hold"] else "max hold")
    return r


def _stats(rows, key_ret, key_reason):
    closed = [t for t in rows if t.get(key_reason) and t[key_reason] != "open"]
    if not closed:
        return {"trades": 0}
    r = np.array([t[key_ret] for t in closed])
    wins, losses = r[r > 0], r[r <= 0]
    return {"trades": len(closed), "win_rate": float((r > 0).mean()), "avg_return": float(r.mean()),
            "avg_win": float(wins.mean()) if len(wins) else 0.0,
            "avg_loss": float(losses.mean()) if len(losses) else 0.0,
            "total": float(r.sum())}


def _group(rows):
    plan_rows = [t for t in rows if t["plan_exit_reason"] not in (None, "skipped")]
    s = {"simple": _stats(rows, "return", "exit_reason"),
         "plan": _stats(plan_rows, "plan_return", "plan_exit_reason"),
         "skipped": sum(1 for t in rows if t["plan_exit_reason"] == "skipped")}
    held = [t["plan_days"] for t in plan_rows if t["plan_exit_reason"] != "open"]
    s["plan"]["avg_days"] = float(np.mean(held)) if held else None
    return s


def _tier(x, cuts, labels):
    if x is None:
        return None
    for c, lab in zip(cuts, labels):
        if x >= c:
            return lab
    return labels[-1]


QIB_TIERS = ([50, 10, 3], ["QIB ≥50x", "QIB 10–50x", "QIB 3–10x", "QIB <3x"])
LIST_TIERS = ([0.30, 0.10, 0.0], ["Listing gain ≥30%", "Listing gain 10–30%", "Listing gain 0–10%", "Listed below issue price"])
BASE_TYPES = ("cup_handle", "ipo_base")


def unlock_study(con, log=print):
    """Event study: what happens to the price in the 10 trading days before and after each lock-in expiry?
    Compared with the Nifty over the same days, so a falling market is not blamed on the unlock."""
    nifty = db.load_prices(con, BENCHMARK)["close"]
    rows = []
    for sym, ld in con.execute("SELECT symbol, listing_date FROM ipo_issues WHERE listing_date IS NOT NULL"):
        df = db.load_prices(con, sym)
        if len(df) < 30 or abs((df.index[0] - pd.Timestamp(ld)).days) > 10:
            continue
        c = df["close"]
        for key, label, d, who in ipo.unlock_dates(ld):
            i = c.index.searchsorted(d)
            if i < 10 or i + 10 >= len(c):
                continue
            d0, d_pre, d_post = c.index[i - 1], c.index[i - 10], c.index[i + 10]
            r_pre, r_post = c.iloc[i - 1] / c.iloc[i - 10] - 1, c.iloc[i + 10] / c.iloc[i - 1] - 1
            nf = nifty.reindex([d_pre, d0, d_post], method="ffill")
            n_pre, n_post = nf.iloc[1] / nf.iloc[0] - 1, nf.iloc[2] / nf.iloc[1] - 1
            rows.append({"symbol": sym, "key": key, "label": label, "date": d.strftime("%Y-%m-%d"),
                         "before": float(r_pre), "after": float(r_post),
                         "before_vs_nifty": float(r_pre - n_pre), "after_vs_nifty": float(r_post - n_post)})
    out = {}
    for key, label, _, _ in ipo.LOCKINS:
        r = [x for x in rows if x["key"] == key]
        if not r:
            continue
        a = np.array([x["after_vs_nifty"] for x in r])
        b = np.array([x["before_vs_nifty"] for x in r])
        out[key] = {"label": label, "events": len(r),
                    "before_avg": float(b.mean()), "before_median": float(np.median(b)),
                    "after_avg": float(a.mean()), "after_median": float(np.median(a)),
                    "after_down_share": float((a < 0).mean()),
                    "after_raw_avg": float(np.mean([x["after"] for x in r]))}
        log(f"Unlock {key}: {len(r)} events, 10 days before {b.mean():+.1%}, after {a.mean():+.1%} vs Nifty, "
            f"{(a < 0).mean():.0%} fell")
    return out, rows


def run(log=print):
    con = ipo.connect()
    syms = [r[0] for r in con.execute(
        "SELECT DISTINCT p.symbol FROM prices p JOIN stocks s ON s.symbol = p.symbol WHERE s.isin LIKE 'IN%'")]
    mkt = market_series(con)
    trades = []
    for s in syms:
        df = db.load_prices(con, s)
        if len(df) < 40:
            continue
        info = db.stock_info(con, s)
        pit = ipo.point_in_time(con, s, info.get("listing_date"))
        ip = pit["issue_price"]
        has_listing = bool(info.get("listing_date")) and abs((df.index[0] - pd.Timestamp(info["listing_date"])).days) <= 10
        list_gain = float(df["open"].iloc[0] / ip - 1) if ip and has_listing else None
        unlocks = [(key, d) for key, _, d, who in ipo.unlock_dates(pit["listing_date"]) if who != "promoter"] if ip else []
        for p in history_patterns(df, info.get("listing_date"), ip, test=True):
            entry, exit_px, t, why = simulate(df, p)
            plan = simulate_plan(df, p)
            i = p["breakout_index"]
            day = df.index[i]
            m_ok = None
            if mkt is not None:
                m = mkt[mkt.index <= day]
                m_ok = bool(m.iloc[-1]) if len(m) else None
            risk = risk_score(df.iloc[:i + 1])
            vm = p["metrics"].get("breakout_vol_mult")
            trades.append({
                "symbol": s, "pattern": p["type"], "label": p["label"],
                "date": p["breakout_date"], "pivot": p["pivot"], "exit_date": df.index[t].strftime("%Y-%m-%d"),
                "entry": round(entry, 2), "exit": round(float(exit_px), 2),
                "return": float(exit_px / entry - 1), "days": int(t - i), "exit_reason": why,
                "plan_return": plan["return"] if plan else None,
                "plan_exit_reason": plan["exit_reason"] if plan else "skipped",
                "plan_days": plan["days"] if plan else None,
                "plan_exit_date": plan["exit_date"] if plan else None,
                "score": p["score"], "volume_ok": bool(vm and vm >= PLAN["vol_mult"]),
                "market_ok": m_ok, "risk_level": risk["level"], "risk": risk["score"],
                "qib_x": pit["qib_x"], "list_gain": list_gain,
                "above_issue": None if not ip else bool(entry > ip),
                "unlock_soon": None if not unlocks else any(0 <= (u - day).days <= 14 for _, u in unlocks),
                "unlock_key": next((k for k, u in unlocks if 0 <= (u - day).days <= 14), None)})
    every = trades
    trades = [t for t in every if t["pattern"] in BASE_TYPES]      # the original groups, unchanged
    G = {"All breakouts": trades,
         "Cup & Handle": [t for t in trades if t["pattern"] == "cup_handle"],
         "IPO Base": [t for t in trades if t["pattern"] == "ipo_base"],
         "Volume confirmed (≥1.4x)": [t for t in trades if t["volume_ok"]],
         "Weak volume": [t for t in trades if not t["volume_ok"]],
         "Market uptrend (Nifty > 50-day avg)": [t for t in trades if t["market_ok"]],
         "Market weak (Nifty < 50-day avg)": [t for t in trades if t["market_ok"] is False],
         "Risk: Low": [t for t in trades if t["risk_level"] == "Low"],
         "Risk: Medium": [t for t in trades if t["risk_level"] == "Medium"],
         "Risk: High": [t for t in trades if t["risk_level"] == "High"],
         "All filters (volume ok + market up + risk not High)":
             [t for t in trades if t["volume_ok"] and t["market_ok"] and t["risk_level"] != "High"]}
    # ── new: early-listing setups and IPO facts (all known on the trade date)
    E = {"First-week high": [t for t in every if t["pattern"] == "first_week"],
         "First-week high + volume ≥1.4x": [t for t in every if t["pattern"] == "first_week" and t["volume_ok"]],
         "Issue-price reclaim": [t for t in every if t["pattern"] == "issue_reclaim"],
         "Listing-day high": [t for t in every if t["pattern"] == "listing_high"]}
    E["All early-listing setups"] = [t for t in every if t["pattern"] in ("first_week", "listing_high", "issue_reclaim")]
    for pat, lab in (("listing_high", "Listing-day high"), ("first_week", "First-week high"), ("ipo_base", "IPO Base")):
        E[f"{lab}: real NSE IPO"] = [t for t in every if t["pattern"] == pat and t["above_issue"] is not None]
        E[f"{lab}: other new listing (SME move, demerger…)"] = [t for t in every if t["pattern"] == pat and t["above_issue"] is None]
    ipo_tr = every
    for lab in QIB_TIERS[1]:
        E[lab] = [t for t in ipo_tr if _tier(t["qib_x"], *QIB_TIERS) == lab]
    for lab in LIST_TIERS[1]:
        E[lab] = [t for t in ipo_tr if _tier(t["list_gain"], *LIST_TIERS) == lab]
    E["Bought above issue price"] = [t for t in ipo_tr if t["above_issue"] is True]
    E["Bought below issue price"] = [t for t in ipo_tr if t["above_issue"] is False]
    E["Unlock within 14 days after buying"] = [t for t in ipo_tr if t["unlock_soon"] is True]
    E["No unlock in next 14 days"] = [t for t in ipo_tr if t["unlock_soon"] is False]
    for key, lab in (("anchor30", "30-day anchor"), ("anchor90", "90-day anchor"), ("pre6m", "6-month pre-IPO")):
        E[f"{lab} unlock within 14 days after buying"] = [t for t in ipo_tr if t.get("unlock_key") == key]
    study, _ = unlock_study(con, log)
    summary = {"rules": BACKTEST, "plan_rules": PLAN, "stocks": len(syms),
               "groups": {k: _group(v) for k, v in G.items()},
               "ipo_groups": {k: _group(v) for k, v in E.items()},
               "unlock_study": study}
    trades = every
    trades.sort(key=lambda t: t["date"], reverse=True)
    db.save_backtest(con, summary, trades)
    con.close()
    a = summary["groups"]["All breakouts"]
    if a["simple"].get("trades"):
        log(f"Simple: {a['simple']['trades']} trades, win {a['simple']['win_rate']:.0%}, avg {a['simple']['avg_return']:+.1%}")
    if a["plan"].get("trades"):
        log(f"Full plan: {a['plan']['trades']} trades, win {a['plan']['win_rate']:.0%}, avg {a['plan']['avg_return']:+.1%}"
            f" ({a['skipped']} skipped as too extended)")
    return summary, trades


__all__ = ["run", "simulate", "simulate_plan", "pd"]

if __name__ == "__main__":
    run()
