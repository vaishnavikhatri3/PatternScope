"""Intraday backtest: do Cup & Handle, VCP and Bull Flag make money on 5-minute, 15-minute and 1-hour charts?

How it is tested (no peeking into the future)
  • Cup & Handle: the detector already walks forward bar by bar.
  • VCP and Bull Flag look only at the latest bar, so they are re-run at every bar on the data
    available up to that bar. A trade starts on the bar that first CLOSES above the pivot.
  • Entry at that bar's close. Stop at the pattern low (max 8% × scale). Half sold at 2R
    (2 × the risk), stop then moved to the entry, the rest sold at 3R.
  • 5m / 15m: everything still open is sold on the last bar of the same day (intraday square-off).
    1h: held at most 21 bars (about 3 days).
  • Costs taken off every trade: 0.10% for intraday, 0.25% for 1h (held overnight = delivery taxes).
  • Stock list: the ~80 most liquid stocks from the latest scan. Yahoo keeps only 30 days of 5m,
    ~2 months of 15m and ~2 years of 1h bars, so the intraday samples are short.

    python -m scanner.intraday_bt
"""
import json
import time

import numpy as np

from config import DATA_DIR, PLAN
from scanner import db, intraday
from scanner.patterns.cup_handle import find_cup_handles
from scanner.patterns.flag import find_flag
from scanner.patterns.vcp import find_vcp

TFS = ["5m", "15m", "1h"]
COST = {"5m": 0.001, "15m": 0.001, "1h": 0.0025}
OUT = DATA_DIR / "intraday_backtest.json"


def events(df, tf):
    cup, vcp, flag, f = intraday.params(tf)
    c = df["close"].to_numpy(float)
    ev = [(p["breakout_index"], p) for p in find_cup_handles(df, cup) if p["status"] == "breakout"]
    last = {"flag": -99, "vcp": -99}
    for t in range(60, len(df)):
        for typ, fn, win, prm in (("flag", find_flag, 60, flag), ("vcp", find_vcp, 260, vcp)):
            if t - last[typ] < 5:
                continue
            ps = fn(df.iloc[max(0, t + 1 - win):t + 1], prm)
            if ps and ps[0]["status"] == "breakout" and c[t - 1] <= ps[0]["pivot"] < c[t]:
                ev.append((t, ps[0]))
                last[typ] = t
    return ev, f


def simulate(df, t, p, tf, f):
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    entry = c[t]
    stop = max(p["stop"], entry * (1 - PLAN["stop_max"] * f))
    risk = entry - stop
    if risk <= 0:
        return None
    t1, t2 = entry + 2 * risk, entry + 3 * risk
    if tf == "1h":
        last = min(len(df) - 1, t + 21)
    else:
        day = df.index[t].date()
        same = [i for i in range(t + 1, min(len(df), t + 400)) if df.index[i].date() == day]
        if not same:
            return None                                  # breakout on the day's last bar: no time left
        last = same[-1]
    half = None
    for i in range(t + 1, last + 1):
        if l[i] <= stop:
            px = min(o[i], stop)
            rest = px / entry - 1
            return (rest if half is None else 0.5 * half + 0.5 * rest), i - t, "stop" if half is None else "half, rest at entry"
        if half is None and h[i] >= t1:
            half = max(o[i], t1) / entry - 1
            stop = entry
        if half is not None and h[i] >= t2:
            rest = max(o[i], t2) / entry - 1
            return 0.5 * half + 0.5 * rest, i - t, "target 3R"
    rest = c[last] / entry - 1
    return (rest if half is None else 0.5 * half + 0.5 * rest), last - t, "square-off" if tf != "1h" else "time exit"


def run(n_stocks=80, log=print):
    con = db.connect()
    scan = db.latest_scan(con)
    res = sorted(scan["results"], key=lambda r: -(r.get("traded_value_cr") or 0))[:n_stocks]
    syms = [r["symbol"] for r in res]
    trades = []
    t0 = time.time()
    for k, s in enumerate(syms, 1):
        for tf in TFS:
            try:
                df = intraday.load(con, s, tf)
            except Exception as e:                       # noqa: BLE001
                log(f"  {s} {tf}: {e}")
                continue
            if len(df) < 120:
                continue
            ev, f = events(df, tf)
            for t, p in ev:
                r = simulate(df, t, p, tf, f)
                if r:
                    ret, bars, why = r
                    trades.append({"symbol": s, "tf": tf, "pattern": p["type"], "label": p["label"],
                                   "time": str(df.index[t]), "gross": float(ret), "net": float(ret - COST[tf]),
                                   "bars": int(bars), "exit": why, "stop_pct": float((df["close"].iloc[t] - max(p["stop"], 0)) / df["close"].iloc[t])})
        if k % 10 == 0:
            log(f"  {k}/{len(syms)} stocks, {len(trades)} trades, {time.time() - t0:.0f}s")
    groups = {}
    for tf in TFS:
        for pat in ("all", "cup_handle", "vcp", "flag"):
            r = np.array([x["net"] for x in trades if x["tf"] == tf and (pat == "all" or x["pattern"] == pat)])
            if len(r):
                g = np.array([x["gross"] for x in trades if x["tf"] == tf and (pat == "all" or x["pattern"] == pat)])
                groups[f"{tf}|{pat}"] = {"trades": int(len(r)), "win_rate": float((r > 0).mean()), "avg_net": float(r.mean()),
                                         "avg_gross": float(g.mean()), "avg_win": float(r[r > 0].mean()) if (r > 0).any() else 0.0,
                                         "avg_loss": float(r[r <= 0].mean()) if (r <= 0).any() else 0.0}
    out = {"run_at": db.now(), "stocks": len(syms), "costs": COST, "groups": groups, "trades": trades[-3000:]}
    OUT.write_text(json.dumps(out), encoding="utf-8")
    for k2, g in groups.items():
        log(f"{k2:18s} {g['trades']:5d} trades  win {g['win_rate']:.0%}  net {g['avg_net']:+.2%}  (gross {g['avg_gross']:+.2%})")
    con.close()
    return out


def load_results():
    return json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None


if __name__ == "__main__":
    run()
