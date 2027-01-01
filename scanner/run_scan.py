"""Run a full scan.

    python -m scanner.run_scan                       # stocks listed in the last 24 months
    python -m scanner.run_scan --universe all        # every NSE EQ stock (slow: ~10 min)
    python -m scanner.run_scan --universe list --symbols DIFFNKG,RELIANCE
    python -m scanner.run_scan --skip-download       # reuse prices already in the database
"""
import argparse
import time

import numpy as np
import pandas as pd

from config import BENCHMARK, NEW_LISTING_MONTHS
from scanner import company, db, edge, ipo
from scanner.data import update_prices
from scanner.indicators import avg_traded_value_cr, trend_info
from scanner.market import market_status
from scanner.patterns import current_patterns
from scanner.tradeplan import make_plan
from scanner.risk import risk_score
from scanner.universe import refresh_stocks, refresh_surveillance, select_universe


LEVEL_RANK = {"High": 4, "Normal": 3, "Low": 2, "Wait": 1, "Avoid": 0}


_BT = {"summary": None, "id": None}


def backtest_summary(con):
    """Latest backtest summary (used for each setup's track record); re-read only when a new backtest was saved."""
    row = con.execute("SELECT MAX(id) FROM backtests").fetchone()
    if row and row[0] != _BT["id"]:
        b = db.latest_backtest(con)
        _BT.update(summary=b["summary"] if b else None, id=row[0])
    return _BT["summary"]


def _early(con, symbol, df):
    """True for a stock in its first trading weeks (its listing date matches the first candle)."""
    ld = (db.stock_info(con, symbol) or {}).get("listing_date")
    return bool(ld) and abs((df.index[0] - pd.Timestamp(ld)).days) <= 10


def analyse(con, symbol, info=None, market=None, fetch_company=True):
    df = db.load_prices(con, symbol)
    if len(df) < 20 and not (len(df) >= 2 and _early(con, symbol, df)):
        return None                     # too short, unless it is a brand-new listing (listing-day / first-week setups)
    con.executescript(ipo.SCHEMA + company.SCHEMA)
    info = info or db.stock_info(con, symbol)
    surv = db.surveillance_for(con, symbol)
    risk = risk_score(df, surv)
    market = market or market_status(con)
    ip = ipo.issue_price(con, symbol)
    pats = current_patterns(df, info.get("listing_date"), ip)
    comp = company.get(con, symbol, fetch_missing=bool(fetch_company and pats))
    prof = ipo.ipo_profile(con, symbol, df, (comp or {}).get("sharesOutstanding"), info.get("listing_date"))
    facts = company.facts(comp)
    for p in pats:
        p.pop("end_index", None)
        p.pop("breakout_index", None)
        p["plan"] = make_plan(p, df, risk, market)
        e = edge.evaluate(p, prof, facts, comp, backtest_summary(con))
        p["plan"]["edge"] = e
        if e["level"] == "Wait":
            p["plan"]["warnings"].insert(0, e["message"])
    best = max((p["plan"]["edge"] for p in pats), key=lambda e: (LEVEL_RANK[e["level"]], e["score"]), default=None)
    return {
        "ipo": prof,
        "edge": None if not best else {"level": best["level"], "score": best["score"], "size_mult": best["size_mult"]},
        "symbol": symbol,
        "name": info.get("name") or symbol,
        "listing_date": info.get("listing_date"),
        "trend": trend_info(df),
        "traded_value_cr": round(avg_traded_value_cr(df), 2),
        "risk": risk,
        "surveillance": surv,
        "patterns": pats,
        "last_date": df.index[-1].strftime("%Y-%m-%d"),
    }


def compact_ipo(prof):
    """Small version for the scan table (the full profile is served with the chart)."""
    if not prof:
        return None
    nx = prof.get("next_unlock") or {}
    return {"issue_price": prof.get("issue_price"), "vs_issue": prof.get("vs_issue"),
            "listing_gain": prof.get("listing_gain"), "qib": (prof.get("subscription") or {}).get("qib"),
            "next_unlock": nx.get("date"), "next_unlock_days": nx.get("days_left"), "next_unlock_label": nx.get("label")}


def add_relative_strength(results):
    """RS rating 1-99: where the stock's 6-month return ranks inside the scanned universe
    (3-month return for stocks with shorter history)."""
    vals = []
    for r in results:
        t = r["trend"]
        vals.append(t["chg_6m"] if t["chg_6m"] is not None else t["chg_3m"])
    arr = np.array([v for v in vals if v is not None])
    for r, v in zip(results, vals):
        r["rs"] = None if v is None or not len(arr) else int(max(1, min(99, round((arr < v).mean() * 100))))


def run(universe="new", months=NEW_LISTING_MONTHS, symbols=None, skip_download=False, log=print):
    con = db.connect()
    t0 = time.time()
    if not skip_download or not con.execute("SELECT 1 FROM stocks LIMIT 1").fetchone():
        log("Refreshing NSE stock list ...")
        try:
            log(f"  {refresh_stocks(con)} stocks")
        except Exception as e:                       # NSE sometimes blocks cloud servers: keep the saved list
            log(f"  could not refresh ({str(e)[:80]}); using the saved list")
        log("Refreshing ASM / GSM surveillance lists ...")
        n = refresh_surveillance(con)
        log(f"  {n} entries" if n is not None else "  kept previous lists")
    syms = select_universe(con, universe, months, symbols)
    log(f"Universe '{universe}': {len(syms)} stocks")
    if not skip_download:
        held = [r[0] for r in con.execute(
            "SELECT DISTINCT symbol FROM positions WHERE status='open'")] if con.execute(
            "SELECT 1 FROM sqlite_master WHERE name='positions'").fetchone() else []
        log("Downloading daily prices ...")
        got = update_prices(con, list(dict.fromkeys(syms + held)) + [BENCHMARK],
                            progress=lambda i, k: log(f"  batch {i}/{k}"))
        st = getattr(update_prices, "last", {})
        log(f"  prices for {len(got)} stocks (incl. {len(held)} from My Trades): "
            f"{st.get('updated', 0)} only the new days, {st.get('new', 0)} new stocks with full history, "
            f"{st.get('rewritten', 0)} re-downloaded after a split / bonus")
    market = market_status(con)
    log(f"Market (Nifty 50): {market['status']}")
    results = []
    for i, s in enumerate(syms, 1):
        try:
            r = analyse(con, s, market=market)
        except Exception as e:
            log(f"  ! {s}: {e}")
            continue
        if r:
            r["ipo"] = compact_ipo(r["ipo"])
            results.append(r)
    add_relative_strength(results)
    db.save_scan(con, universe, results)
    n_pat = sum(len(r["patterns"]) for r in results)
    log(f"Done in {time.time() - t0:.0f}s: {len(results)} stocks analysed, {n_pat} patterns found")
    con.close()
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="new", choices=["new", "all", "list"])
    ap.add_argument("--months", type=int, default=NEW_LISTING_MONTHS)
    ap.add_argument("--symbols", default="")
    ap.add_argument("--skip-download", action="store_true")
    a = ap.parse_args()
    run(a.universe, a.months, [s for s in a.symbols.split(",") if s], a.skip_download)
