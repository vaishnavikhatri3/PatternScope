"""Company basics for the "About the company" panel: what it does, size, valuation, profit trend.

Source: Yahoo Finance (via yfinance), cached for 7 days per stock.
These are TODAY's numbers, so the backtest never uses them (that would be looking into the future).
"""
import json
import math
from datetime import datetime

from scanner import db

SCHEMA = "CREATE TABLE IF NOT EXISTS company(symbol TEXT PRIMARY KEY, fetched TEXT, data TEXT);"
MAX_AGE_DAYS = 7

INFO_KEYS = ["longName", "longBusinessSummary", "sector", "industry", "website", "fullTimeEmployees", "city",
             "marketCap", "sharesOutstanding", "floatShares", "trailingPE", "priceToBook", "returnOnEquity",
             "debtToEquity", "profitMargins", "revenueGrowth", "earningsGrowth", "totalRevenue",
             "netIncomeToCommon", "heldPercentInsiders", "heldPercentInstitutions", "bookValue", "trailingEps"]


def connect():
    con = db.connect()
    con.executescript(SCHEMA)
    return con


def _clean(v):
    if v is None:
        return None
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return v


def _rows(stmt, names, n):
    """[{period, value}] oldest → newest for the first row name that exists."""
    if stmt is None or getattr(stmt, "empty", True):
        return []
    for name in names:
        if name in stmt.index:
            s = stmt.loc[name]
            out = [{"period": c.strftime("%Y-%m"), "value": _clean(v) / 1e7 if _clean(v) is not None else None}
                   for c, v in s.items()]
            out = [x for x in out if x["value"] is not None]
            return sorted(out, key=lambda x: x["period"])[-n:]
    return []


def fetch(symbol):
    import yfinance as yf
    t = yf.Ticker(symbol + ".NS")
    info = t.info or {}
    d = {k: _clean(info.get(k)) for k in INFO_KEYS}
    try:
        a = t.income_stmt
    except Exception:                                        # noqa: BLE001
        a = None
    try:
        q = t.quarterly_income_stmt
    except Exception:                                        # noqa: BLE001
        q = None
    rev = ["Total Revenue", "Operating Revenue"]
    d["annual_revenue"] = _rows(a, rev, 4)                   # ₹ crore
    d["annual_profit"] = _rows(a, ["Net Income", "Net Income Common Stockholders"], 4)
    d["quarterly_revenue"] = _rows(q, rev, 5)
    d["quarterly_profit"] = _rows(q, ["Net Income", "Net Income Common Stockholders"], 5)
    return d


def get(con, symbol, refresh=False, fetch_missing=True):
    r = con.execute("SELECT data, fetched FROM company WHERE symbol=?", (symbol,)).fetchone()
    if r and not refresh:
        age = (datetime.now() - datetime.strptime(r[1], "%Y-%m-%d %H:%M")).days
        if age <= MAX_AGE_DAYS or not fetch_missing:
            d = json.loads(r[0])
            d["fetched"] = r[1]
            return d
    if not fetch_missing:
        return None
    try:
        d = fetch(symbol)
    except Exception as e:                                   # noqa: BLE001
        if r:
            return json.loads(r[0])
        return {"error": str(e)[:200]}
    con.execute("INSERT OR REPLACE INTO company VALUES(?,?,?)", (symbol, db.now(), json.dumps(d)))
    con.commit()
    d["fetched"] = db.now()
    return d


def facts(d):
    """Simple yes/no facts used by the decision check. Each value is True / False / None (unknown)."""
    if not d or d.get("error"):
        return {}
    ap = [x["value"] for x in d.get("annual_profit") or []]
    qp = [x["value"] for x in d.get("quarterly_profit") or []]
    out = {}
    if ap:
        out["profitable"] = ap[-1] > 0
    if len(ap) >= 2 and ap[-2] > 0:
        out["profit_growing"] = ap[-1] > ap[-2]
    elif d.get("earningsGrowth") is not None:
        out["profit_growing"] = d["earningsGrowth"] > 0
    if len(qp) >= 2:
        out["last_quarter_up"] = qp[-1] > qp[-2]
    if d.get("revenueGrowth") is not None:
        out["revenue_fast"] = d["revenueGrowth"] >= 0.20
    if d.get("debtToEquity") is not None:
        out["high_debt"] = d["debtToEquity"] > 100          # Yahoo gives D/E in % (100 = debt equals equity)
    if d.get("trailingPE") is not None:
        out["very_expensive"] = d["trailingPE"] > 100
    return out
