"""Two complete trading strategies, tested like a real account.

STRATEGY 1 · IPO LAUNCHPAD   catch the first big run of a real NSE IPO
STRATEGY 2 · SAFE HARVEST    same stocks, stricter filters, half booked at +5%, so most trades end without a loss
                             (tuned on 2025–2026 only; 2022–2024 kept aside as an unseen test)
STRATEGY 3 · LAUNCHPAD PRO   Strategy 1 only in a rising market and above the IPO price, 1.25% risk
                             (picked from ~40 variants in tools/research_s3.py)

Both use only facts known on the day of the trade (no hindsight):
  real NSE IPO? · listing-day / first-week-high breakout · liquidity · manipulation-risk score
  · Nifty trend · days until the 90-day anchor unlock
Company fundamentals are only today's numbers, so they are applied to today's signals, never in the backtest.

The account test
  ₹1,00,000 start · position size from the risk rule (a stop-out costs risk% of the account)
  · at most N trades open · at most 25% of the account in one stock · 0.3% costs per round trip
  · a stock can't be bought again while a trade in it is open · same-day signals ranked by quality score.

    python -m scanner.strategies
"""
import json
from datetime import datetime

import numpy as np
import pandas as pd

from config import BENCHMARK, DATA_DIR
from scanner import db, ipo
from scanner.indicators import sma
from scanner.patterns import history_patterns
from scanner.risk import risk_score

OUT = DATA_DIR / "strategies.json"
COST = 0.003
START = 100000.0

STRATS = {
    "s1": dict(
        key="s1", name="IPO Launchpad", short="Strategy 1",
        idea="Buy a real NSE IPO when it breaks above its listing-day or first-week high, and let the winners run.",
        setups=("listing_high", "first_week"), min_liquidity_cr=5, risk_levels=("Low", "Medium"),
        market="not_down", need_volume=False, max_above_pivot=0.05, unlock_skip_days=14,
        stop_max=0.08, t1=0.20, t2=None, trail_ma=20, time_stop_days=15, time_stop_gain=0.05,
        unlock_exit_gain=0.10, max_hold=60, risk_pct=1.0, max_positions=4, max_position_pct=25),
    "s2": dict(
        key="s2", name="Safe Harvest", short="Strategy 2",
        idea="Same stocks, but only the cleanest setups, and book half the profit early so most trades can't end in a loss.",
        setups=("listing_high", "first_week"), min_liquidity_cr=10, risk_levels=("Low",),
        market="up", need_volume=False, max_above_pivot=0.03, unlock_skip_days=21,
        stop_max=0.08, t1=0.05, t2=0.10, trail_ma=10, time_stop_days=10, time_stop_gain=0.03,
        unlock_exit_gain=0.10, max_hold=40, risk_pct=0.5, max_positions=5, max_position_pct=20),
    "s3": dict(
        key="s3", name="Launchpad Pro", short="Strategy 3",
        idea="Strategy 1, but only when the whole market is rising and the stock is above its IPO price: fewer, better trades.",
        setups=("listing_high", "first_week"), min_liquidity_cr=5, risk_levels=("Low", "Medium"),
        market="up", above_ipo=True, need_volume=False, max_above_pivot=0.05, unlock_skip_days=14,
        stop_max=0.08, t1=0.20, t2=None, trail_ma=20, time_stop_days=15, time_stop_gain=0.05,
        unlock_exit_gain=0.10, max_hold=60, risk_pct=1.25, max_positions=4, max_position_pct=25),
}


# ── signals (point-in-time) ───────────────────────────────────────────────

def _market(con):
    n = db.load_prices(con, BENCHMARK)["close"]
    return pd.DataFrame({"c": n, "s50": sma(n, 50), "s200": sma(n, 200)})


def _market_ok(mk, day, mode):
    m = mk[mk.index <= day]
    if m.empty or np.isnan(m["s50"].iloc[-1]):
        return True
    r = m.iloc[-1]
    if mode == "up":
        return bool(r.c > r.s50)
    below200 = not np.isnan(r.s200) and r.c < r.s200
    return not (r.c < r.s50 and below200)          # "not_down": skip only a clear downtrend


def candidates(con):
    """Every listing-day / first-week breakout on a real NSE IPO, with the facts known that day."""
    mk = _market(con)
    out, data = [], {}
    for sym, ld in con.execute("SELECT symbol, listing_date FROM ipo_issues WHERE listing_date IS NOT NULL"):
        df = db.load_prices(con, sym)
        if len(df) < 5 or abs((df.index[0] - pd.Timestamp(ld)).days) > 10:
            continue
        ip = ipo.issue_price(con, sym)
        a90 = [d for k, _, d, _ in ipo.unlock_dates(ld) if k == "anchor90"][0]
        data[sym] = (df, a90)
        c, v = df["close"].to_numpy(float), df["volume"].to_numpy(float)
        for p in history_patterns(df, ld, ip):
            if p["type"] not in ("listing_high", "first_week"):
                continue
            i = p["breakout_index"]
            day = df.index[i]
            tv = (c[max(1, i - 19):i + 1] * v[max(1, i - 19):i + 1])
            out.append({"symbol": sym, "type": p["type"], "label": p["label"], "i": i, "date": day.strftime("%Y-%m-%d"),
                        "pivot": p["pivot"], "pattern_stop": p["stop"], "entry": float(c[i]), "score": p["score"],
                        "vol_mult": p["metrics"].get("breakout_vol_mult"),
                        "liquidity_cr": float(tv.mean() / 1e7) if len(tv) else 0.0,
                        "risk": risk_score(df.iloc[:i + 1])["level"],
                        "mkt_not_down": _market_ok(mk, day, "not_down"), "mkt_up": _market_ok(mk, day, "up"),
                        "days_to_a90": int((a90 - day).days),
                        "vs_ip": float(c[i] / ip - 1) if ip else None})
    out.sort(key=lambda x: (x["date"], -x["score"]))
    return out, data


def passes(s, S):
    """(True, []) or (False, [reasons]) for one signal under strategy S."""
    why = []
    if s["type"] not in S["setups"]:
        why.append("setup not used")
    if s["liquidity_cr"] < S["min_liquidity_cr"]:
        why.append(f"liquidity ₹{s['liquidity_cr']:.1f} Cr < ₹{S['min_liquidity_cr']} Cr")
    if s["risk"] not in S["risk_levels"]:
        why.append(f"risk {s['risk']}")
    if S["market"] == "up" and not s["mkt_up"]:
        why.append("Nifty below its 50-day average")
    if S["market"] == "not_down" and not s["mkt_not_down"]:
        why.append("Nifty in a downtrend")
    if S["need_volume"] and not (s["vol_mult"] and s["vol_mult"] >= 1.4):
        why.append("breakout volume below 1.4x")
    if s["entry"] > s["pivot"] * (1 + S["max_above_pivot"]):
        why.append(f"closed more than {S['max_above_pivot']:.0%} above the pivot (chasing)")
    if S.get("above_ipo") and not (s.get("vs_ip") is not None and s["vs_ip"] > 0):
        why.append("below its IPO price")
    if 0 <= s["days_to_a90"] <= S["unlock_skip_days"]:
        why.append(f"90-day anchor unlock in {s['days_to_a90']} days")
    return not why, why


# ── one trade ─────────────────────────────────────────────────────────────

def trade_path(df, s, S, a90):
    """Walk one trade forward. Returns dict with exit info, or None if still open at the end (then 'open': True)."""
    i = s["i"]
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    entry = c[i]
    stop = max(s["pattern_stop"], entry * (1 - S["stop_max"]))
    t1 = entry * (1 + S["t1"])
    t2 = entry * (1 + S["t2"]) if S["t2"] else None
    ma = sma(df["close"], S["trail_ma"]).to_numpy(float)
    half = None
    a90i = df.index.searchsorted(a90)
    last = min(len(df) - 1, i + S["max_hold"])

    def done(px, t, why):
        rest = px / entry - 1
        ret = rest if half is None else 0.5 * half + 0.5 * rest
        return {"exit_i": t, "exit_date": df.index[t].strftime("%Y-%m-%d"), "exit_px": float(px),
                "ret": float(ret), "why": why, "half": half is not None, "days": int(t - i), "stop0": float(stop0)}

    stop0 = stop
    for t in range(i + 1, last + 1):
        if o[t] <= stop:
            return done(o[t], t, "stop (gap down)" if half is None else "rest at entry")
        if l[t] <= stop:
            return done(stop, t, "stop" if half is None else "rest at entry")
        if half is None and h[t] >= t1:
            half = max(o[t], t1) / entry - 1
            stop = max(stop, entry)
        if half is not None and t2 and h[t] >= t2:
            return done(max(o[t], t2), t, "target 2")
        if half is not None and not np.isnan(ma[t]) and c[t] < ma[t]:
            return done(c[t], t, f"close below {S['trail_ma']}-day avg")
        if half is None and t - i >= S["time_stop_days"] and c[t] < entry * (1 + S["time_stop_gain"]):
            return done(c[t], t, "time stop")
        if half is None and a90i - 2 <= t < a90i and c[t] < entry * (1 + S["unlock_exit_gain"]):
            return done(c[t], t, "exit before 90-day unlock")
    if last == len(df) - 1 and last < i + S["max_hold"]:
        return {"open": True, "stop": float(stop), "t1": float(t1), "t2": float(t2) if t2 else None, "half": half is not None,
                "last_px": float(c[-1]), "unreal": float(c[-1] / entry - 1), "days": int(last - i), "stop0": float(stop0)}
    return done(c[last], last, "max hold")


# ── the account ───────────────────────────────────────────────────────────

def run_account(cands, data, S, start=START):
    cash, equity_pts = start, []
    open_pos, closed, skipped = [], [], []
    taken = [s for s in cands if passes(s, S)[0]]
    # walk day by day over all trading days that matter
    all_days = sorted({d for df, _ in data.values() for d in df.index})
    by_day = {}
    for s in taken:
        by_day.setdefault(s["date"], []).append(s)
    for day in all_days:
        ds = day.strftime("%Y-%m-%d")
        # 1. close trades that exit today
        still = []
        for pos in open_pos:
            if pos["exit_date"] == ds:
                proceeds = pos["qty"] * pos["entry"] * (1 + pos["ret"]) * (1 - COST / 2)
                cash += proceeds
                pos["pnl"] = proceeds - pos["cost_in"]
                closed.append(pos)
            else:
                still.append(pos)
        open_pos = still
        # 2. open new trades at today's close
        for s in by_day.get(ds, []):
            eq_now = cash + sum(_mark(p, data, day) for p in open_pos)
            if any(p["symbol"] == s["symbol"] for p in open_pos):
                skipped.append({**s, "skip": "already holding"}); continue
            if len(open_pos) >= S["max_positions"]:
                skipped.append({**s, "skip": f"{S['max_positions']} trades already open"}); continue
            df, a90 = data[s["symbol"]]
            path = trade_path(df, s, S, a90)
            risk_ps = s["entry"] - path["stop0"]
            if risk_ps <= 0:
                continue
            qty = int(min(eq_now * S["risk_pct"] / 100 / risk_ps, eq_now * S["max_position_pct"] / 100 / s["entry"],
                          cash / (s["entry"] * (1 + COST / 2))))
            if qty < 1:
                skipped.append({**s, "skip": "not enough cash"}); continue
            cost_in = qty * s["entry"] * (1 + COST / 2)
            cash -= cost_in
            pos = {**s, **path, "qty": qty, "cost_in": cost_in, "exit_date": path.get("exit_date")}
            if path.get("open"):
                pos["exit_date"] = None
            open_pos.append(pos)
        equity_pts.append((ds, cash + sum(_mark(p, data, day) for p in open_pos)))
    for pos in open_pos:
        pos["pnl_open"] = _mark(pos, data, all_days[-1]) - pos["cost_in"]
    return closed, open_pos, skipped, equity_pts


def _mark(pos, data, day):
    df = data[pos["symbol"]][0]
    px = df["close"][df.index <= day]
    last = float(px.iloc[-1]) if len(px) else pos["entry"]
    return pos["qty"] * last


def stats(closed, equity_pts, start=START):
    if not closed:
        return {"trades": 0}
    r = np.array([p["pnl"] / p["cost_in"] for p in closed])
    eq = np.array([e for _, e in equity_pts])
    peak = np.maximum.accumulate(eq)
    dd = (eq / peak - 1).min()
    streak = m = 0
    for p in sorted(closed, key=lambda x: x["exit_date"]):
        streak = streak + 1 if p["pnl"] <= 0 else 0
        m = max(m, streak)
    wins, losses = r[r > 0], r[r <= 0]
    no_loss = np.mean([(p["pnl"] > -0.005 * p["cost_in"]) for p in closed])     # ended in profit or about flat
    return {"trades": int(len(r)), "win_rate": float((r > 0).mean()), "no_loss_rate": float(no_loss),
            "avg_return": float(r.mean()), "avg_win": float(wins.mean()) if len(wins) else 0.0,
            "avg_loss": float(losses.mean()) if len(losses) else 0.0, "worst": float(r.min()),
            "total_pnl": float(sum(p["pnl"] for p in closed)), "final_equity": float(eq[-1]),
            "total_return": float(eq[-1] / start - 1), "max_drawdown": float(dd), "longest_losing_streak": int(m),
            "avg_days": float(np.mean([p["days"] for p in closed]))}


# ── today's plan ──────────────────────────────────────────────────────────

def recent_ipos(con, days=75):
    """Analyse every real NSE IPO listed in the last `days` days (live, from the price database)."""
    from scanner import run_scan
    from scanner.market import market_status
    m = market_status(con)
    since = (pd.Timestamp.today() - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    out = []
    for (sym,) in con.execute("SELECT symbol FROM ipo_issues WHERE listing_date >= ? ORDER BY listing_date DESC", (since,)).fetchall():
        try:
            r = run_scan.analyse(con, sym, market=m, fetch_company=False)
        except Exception:
            r = None
        if r:
            r["ipo"] = run_scan.compact_ipo(r.get("ipo"))
            out.append(r)
    return out, m


def todays_plan(results, m, S, capital=START):
    """Today's setups on recent real NSE IPOs, checked against every rule of strategy S."""
    rows = []
    for r in results:
        ipo_c = r.get("ipo") or {}
        for p in r["patterns"]:
            if p["type"] not in S["setups"]:
                continue
            plan = p.get("plan") or {}
            close = r["trend"]["close"]
            why = []
            if (r.get("traded_value_cr") or 0) < S["min_liquidity_cr"]:
                why.append(f"liquidity ₹{r.get('traded_value_cr', 0):.1f} Cr < ₹{S['min_liquidity_cr']} Cr")
            if r["risk"]["level"] not in S["risk_levels"]:
                why.append(f"manipulation risk {r['risk']['level']}")
            if S["market"] == "up" and m["status"] not in ("Uptrend", "Recovering"):
                why.append("Nifty below its 50-day average")
            if S["market"] == "not_down" and m["status"] == "Downtrend":
                why.append("Nifty in a downtrend")
            if S.get("above_ipo") and not ((ipo_c.get("vs_issue") or -1) > 0):
                why.append("below its IPO price" if ipo_c.get("vs_issue") is not None else "IPO price unknown")
            nxt = ipo_c.get("next_unlock_label") or ""
            days = ipo_c.get("next_unlock_days")
            if "other 50%" in nxt and days is not None and 0 <= days <= S["unlock_skip_days"]:
                why.append(f"90-day anchor unlock in {days} days")
            facts = [f["text"] for f in (plan.get("edge") or {}).get("factors", []) if f.get("kind") == "company"]
            loss = any("LOSS" in t for t in facts)
            if loss and any("High debt" in t for t in facts):
                why.append("loss-making company with high debt")
            elif S["key"] == "s2" and loss:
                why.append("loss-making company")
            if p["status"] == "breakout":
                if close > p["pivot"] * (1 + S["max_above_pivot"]):
                    why.append(f"already {close / p['pivot'] - 1:.0%} above the buy point (max {S['max_above_pivot']:.0%}: don't chase)")
                elif plan.get("action") == "FAILED":
                    why.append("breakout failed")
                vm = p["metrics"].get("breakout_vol_mult")
                if S["need_volume"] and not (vm and vm >= 1.4):
                    why.append("breakout volume below 1.4x")
            entry = close if p["status"] == "breakout" else p["pivot"]
            stop = max(p["stop"], entry * (1 - S["stop_max"]))
            risk_ps = entry - stop
            qty = int(min(capital * S["risk_pct"] / 100 / risk_ps, capital * S["max_position_pct"] / 100 / entry)) if risk_ps > 0 else 0
            act = "SKIP" if why else ("BUY" if p["status"] == "breakout" else "ALERT")
            rows.append({"symbol": r["symbol"], "name": r["name"], "listing_date": r.get("listing_date"),
                         "setup": p["label"], "status": p["status"], "close": close, "pivot": p["pivot"],
                         "entry": round(entry, 2), "stop": round(stop, 2),
                         "t1": round(entry * (1 + S["t1"]), 2), "t2": round(entry * (1 + S["t2"]), 2) if S["t2"] else None,
                         "qty": qty, "invest": round(qty * entry), "max_loss": round(qty * risk_ps),
                         "action": act, "reasons": why, "liquidity_cr": r.get("traded_value_cr"), "risk": r["risk"]["level"],
                         "next_unlock": ipo_c.get("next_unlock"), "next_unlock_days": days, "next_unlock_label": nxt})
    order = {"BUY": 0, "ALERT": 1, "SKIP": 2}
    one = {}                                  # one row per stock: the setup that triggers first / is actionable
    for x in sorted(rows, key=lambda x: (order[x["action"]], x["status"] != "breakout", x["pivot"])):
        if x["symbol"] in one:
            one[x["symbol"]]["also"].append(x["setup"])
        else:
            x["also"] = []
            x["buy_below"] = round(x["pivot"] * (1 + S["max_above_pivot"]), 2)
            one[x["symbol"]] = x
    return sorted(one.values(), key=lambda x: (order[x["action"]], x["symbol"]))


def run(log=print):
    con = ipo.connect()
    cands, data = candidates(con)
    log(f"{len(cands)} listing-day / first-week breakouts on real NSE IPOs")
    out = {"run_at": db.now(), "candidates": len(cands), "start": START, "cost": COST, "strategies": {}}
    for k, S in STRATS.items():
        closed, opened, skipped, eq = run_account(cands, data, S)
        st = stats(closed, eq)
        split = {}
        years = sorted({p["date"][:4] for p in closed})
        for lab in years + ["2022–2024 (unseen)", "2025–2026 (design)"]:
            if "–" in lab:
                lo, hi = (("2022", "2024") if "unseen" in lab else ("2025", "2026"))
                sub = [p for p in closed if lo <= p["date"][:4] <= hi]
            else:
                sub = [p for p in closed if p["date"][:4] == lab]
            if sub:
                r = np.array([p["pnl"] / p["cost_in"] for p in sub])
                split[lab] = {"trades": int(len(r)), "win_rate": float((r > 0).mean()), "avg_return": float(r.mean()),
                              "no_loss_rate": float(np.mean([p["pnl"] > -0.005 * p["cost_in"] for p in sub])),
                              "pnl": float(sum(p["pnl"] for p in sub))}
        filt = {}
        for s in cands:
            ok, why = passes(s, S)
            for w in why:
                key = w.split(" ₹")[0].split(" in ")[0] if "unlock" not in w else "90-day anchor unlock soon"
                filt[key] = filt.get(key, 0) + 1
        keep = lambda p: {x: p.get(x) for x in ("symbol", "label", "date", "entry", "exit_date", "exit_px", "ret", "why", "qty",
                                                  "pnl", "days", "half", "stop0", "stop", "t1", "t2", "last_px", "unreal", "pnl_open")}
        out["strategies"][k] = {"rules": S, "stats": st, "split": split, "filtered_out": filt,
                                "passed": sum(1 for s in cands if passes(s, S)[0]),
                                "equity": eq[::max(1, len(eq) // 400)] + [eq[-1]] if eq else [],
                                "trades": [keep(p) for p in sorted(closed, key=lambda x: x["date"], reverse=True)],
                                "open": [keep(p) for p in opened],
                                "skipped_full": len([x for x in skipped if "open" in x.get("skip", "")])}
        s_ = st
        if s_.get("trades"):
            log(f"{S['short']} {S['name']}: {s_['trades']} trades, win {s_['win_rate']:.0%}, no-loss {s_['no_loss_rate']:.0%}, "
                f"avg {s_['avg_return']:+.2%}, account {s_['total_return']:+.1%}, max drawdown {s_['max_drawdown']:.1%}, "
                f"losing streak {s_['longest_losing_streak']}")
            for a_, b_ in split.items():
                log(f"    {a_:20s} {b_['trades']:3d} trades  win {b_['win_rate']:.0%}  avg {b_['avg_return']:+.2%}  pnl ₹{b_['pnl']:,.0f}")
    OUT.write_text(json.dumps(out), encoding="utf-8")
    con.close()
    return out


def load():
    return json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None


if __name__ == "__main__":
    run()
