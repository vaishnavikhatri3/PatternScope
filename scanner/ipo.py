"""IPO facts from NSE: issue price, subscription, anchor book, and the lock-in (unlock) calendar.

Where the numbers come from
  public-past-issues   every NSE IPO since 2012: issue price, price band, IPO dates, listing date
  ipo-detail           subscription by investor category, issue size, face value, lot size
  shareholding master  promoter % and public % every quarter

Lock-in rules used (SEBI, main board). Dates are counted from the ALLOTMENT date,
which is about 2 working days before listing. Treat them as approximate: the exact
dates are in the company's lock-in notice on the exchange website.
  Anchor investors           50% free after 30 days, the other 50% after 90 days
  Pre-IPO shareholders       6 months   (private equity, early investors, employees' trusts)
  Promoter shares above 20%  6 months
  Promoter minimum 20%       18 months  (3 years if the IPO money is used for big projects)

    python -m scanner.ipo            # refresh the IPO list and fetch details for the universe
"""
import json
import re
import time
from datetime import datetime

import pandas as pd
from pandas.tseries.offsets import BDay, DateOffset

from scanner import db
from scanner.universe import _session

PAST_URL = "https://www.nseindia.com/api/public-past-issues"
DETAIL_URL = "https://www.nseindia.com/api/ipo-detail"
SHP_URL = "https://www.nseindia.com/api/corporate-share-holdings-master"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ipo_issues(
    symbol TEXT PRIMARY KEY, company TEXT, issue_price REAL, price_low REAL, price_high REAL,
    issue_type TEXT, start_date TEXT, end_date TEXT, listing_date TEXT, security_type TEXT);
CREATE TABLE IF NOT EXISTS ipo_detail(
    symbol TEXT PRIMARY KEY, fetched TEXT, data TEXT);
"""

LOCKINS = [  # (key, label, offset from allotment, who)
    ("anchor30", "Anchor investors: first 50% free", DateOffset(days=30), "anchor"),
    ("anchor90", "Anchor investors: other 50% free", DateOffset(days=90), "anchor"),
    ("pre6m", "Pre-IPO investors + promoter shares above 20% free", DateOffset(months=6), "pre"),
    ("prom18m", "Promoter minimum 20% free", DateOffset(months=18), "promoter"),
]


def connect():
    con = db.connect()
    con.executescript(SCHEMA)
    return con


def _nse():
    s = _session()
    s.headers.update({"Referer": "https://www.nseindia.com/", "Accept": "application/json, text/plain, */*"})
    s.get("https://www.nseindia.com", timeout=20)          # sets the cookies the API needs
    return s


def _num(x):
    if x is None:
        return None
    try:
        return float(str(x).replace(",", "").strip())
    except ValueError:
        return None


def _date(x):
    if not x or str(x).strip() in ("-", ""):
        return None
    for f in ("%d-%b-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(x).strip().title(), f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


# ── download ──────────────────────────────────────────────────────────────

def refresh_ipo_list(con, s=None):
    s = s or _nse()
    r = s.get(PAST_URL, timeout=30)
    r.raise_for_status()
    rows = []
    for x in r.json():
        if x.get("securityType") != "Equity" or not x.get("symbol"):
            continue
        band = [float(v) for v in re.findall(r"\d+(?:\.\d+)?", x.get("priceRange") or "")]
        rows.append((x["symbol"].strip(), x.get("company"), _num(x.get("issuePrice")),
                     band[0] if band else None, band[-1] if band else None, x.get("issueType"),
                     _date(x.get("ipoStartDate")), _date(x.get("ipoEndDate")), _date(x.get("listingDate")),
                     x.get("securityType")))
    con.executemany("INSERT OR REPLACE INTO ipo_issues VALUES(?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    return len(rows)


def _parse_detail(j):
    sub, offered = {}, {}
    keys = {"1": "qib", "2": "nii", "2.1": "nii_big", "2.2": "nii_small", "3": "retail", "4": "employee"}
    for b in j.get("bidDetails") or []:
        k = "total" if b.get("srNo") is None and (b.get("category") or "").lower() == "total" else keys.get(b.get("srNo"))
        if k:
            sub[k] = _num(b.get("noOfTime"))
            offered[k] = _num(b.get("noOfSharesOffered"))
    info = {d.get("title"): d.get("value") for d in (j.get("issueInfo") or {}).get("dataList") or [] if d.get("title")}
    size = (info.get("Issue Size") or "").strip('"')
    anchor = None
    m = re.search(r"Anchor Investor[^0-9]*?([\d,]{5,})\s*Equity Shares", size, re.I)
    if m:
        anchor = _num(m.group(1))
    fresh = re.search(r"Fresh Issue[^0-9]*?Rs\.?\s*([\d,\.]+)\s*(million|crore|lakh)", size, re.I)
    ofs = re.search(r"Offer for Sale[^0-9]*?Rs\.?\s*([\d,\.]+)\s*(million|crore|lakh)", size, re.I)

    def cr(mm):
        if not mm:
            return None
        v = _num(mm.group(1))
        return round(v / 10 if mm.group(2).lower() == "million" else v / 100 if mm.group(2).lower() == "lakh" else v, 1)

    meta = j.get("metaInfo") or {}
    return {"subscription": sub, "offered": offered, "anchor_shares": anchor, "anchor_estimated": anchor is None,
            "fresh_cr": cr(fresh), "ofs_cr": cr(ofs), "issue_size_text": size[:400],
            "face_value": info.get("Face Value"), "bid_lot": info.get("Bid Lot"),
            "issue_period": info.get("Issue Period"), "industry": meta.get("industry")}


def fetch_ipo_detail(con, symbol, s=None):
    """Download subscription + shareholding for one stock and cache it."""
    s = s or _nse()
    data = {}
    try:
        r = s.get(DETAIL_URL, params={"symbol": symbol, "series": "EQ"}, timeout=20)
        if r.ok and r.text.strip().startswith("{"):
            data = _parse_detail(r.json())
    except Exception as e:                                   # noqa: BLE001
        data["error"] = str(e)[:200]
    try:
        r = s.get(SHP_URL, params={"index": "equities", "symbol": symbol}, timeout=20)
        if r.ok and r.text.strip().startswith("["):
            rows = [{"date": _date(x.get("date")), "promoter": _num(x.get("pr_and_prgrp")), "public": _num(x.get("public_val"))}
                    for x in r.json()]
            data["shareholding"] = sorted([x for x in rows if x["date"]], key=lambda x: x["date"])[-12:]
    except Exception as e:                                   # noqa: BLE001
        data["shp_error"] = str(e)[:200]
    con.execute("INSERT OR REPLACE INTO ipo_detail VALUES(?,?,?)", (symbol, db.now(), json.dumps(data)))
    con.commit()
    return data


def fetch_all(con, symbols, delay=1.2, max_age_days=30, log=print):
    """Polite bulk download (one request pair every ~1.2 s). Skips stocks fetched recently."""
    s = _nse()
    done = {r[0]: r[1] for r in con.execute("SELECT symbol, fetched FROM ipo_detail")}
    issues = {r[0] for r in con.execute("SELECT symbol FROM ipo_issues")}
    todo = [x for x in symbols if x in issues and
            (x not in done or (datetime.now() - datetime.strptime(done[x], "%Y-%m-%d %H:%M")).days > max_age_days)]
    log(f"IPO details: {len(todo)} to fetch")
    for k, sym in enumerate(todo, 1):
        try:
            fetch_ipo_detail(con, sym, s)
        except Exception as e:                               # noqa: BLE001
            log(f"  {sym}: {e}")
            s = _nse()
        if k % 50 == 0:
            log(f"  {k}/{len(todo)}")
            s = _nse()                                       # fresh cookies now and then
        time.sleep(delay)
    return len(todo)


# ── read / derive ─────────────────────────────────────────────────────────

def issue_row(con, symbol):
    r = con.execute("SELECT company, issue_price, price_low, price_high, issue_type, start_date, end_date, listing_date "
                    "FROM ipo_issues WHERE symbol=?", (symbol,)).fetchone()
    if not r:
        return None
    return dict(zip(["company", "issue_price", "price_low", "price_high", "issue_type", "start_date", "end_date",
                     "listing_date"], r))


def detail_row(con, symbol):
    r = con.execute("SELECT data, fetched FROM ipo_detail WHERE symbol=?", (symbol,)).fetchone()
    return (json.loads(r[0]), r[1]) if r else (None, None)


def issue_price(con, symbol):
    r = issue_row(con, symbol)
    return r["issue_price"] if r else None


def allotment_date(listing_date):
    return (pd.Timestamp(listing_date) - BDay(2)).normalize()


def unlock_dates(listing_date):
    """[(key, label, date)] for every lock-in expiry, counted from the (approximate) allotment date."""
    if not listing_date:
        return []
    a = allotment_date(listing_date)
    out = []
    for key, label, off, who in LOCKINS:
        d = a + off
        if d.weekday() >= 5:                                 # weekend → next Monday
            d = d + BDay(1)
        out.append((key, label, d, who))
    return out


def point_in_time(con, symbol, listing_date=None):
    """Facts known BEFORE the stock started trading (safe to use in a backtest)."""
    iss = issue_row(con, symbol) or {}
    det, _ = detail_row(con, symbol)
    det = det or {}
    sub = det.get("subscription") or {}
    return {"issue_price": iss.get("issue_price"), "qib_x": sub.get("qib"), "total_x": sub.get("total"),
            "retail_x": sub.get("retail"), "nii_x": sub.get("nii"),
            "listing_date": iss.get("listing_date") or listing_date}


def ipo_profile(con, symbol, df=None, shares_out=None, listing_date=None):
    """Everything about the IPO, plus what it means today. None when the stock is not in NSE's IPO list."""
    iss = issue_row(con, symbol)
    if not iss:
        return None
    det, fetched = detail_row(con, symbol)
    det = det or {}
    ip = iss["issue_price"]
    ld = iss["listing_date"] or listing_date
    prof = {"symbol": symbol, "company": iss["company"], "issue_price": ip, "price_band": [iss["price_low"], iss["price_high"]],
            "issue_type": iss["issue_type"], "ipo_open": iss["start_date"], "ipo_close": iss["end_date"],
            "listing_date": ld, "detail_fetched": fetched, "industry": det.get("industry"),
            "fresh_cr": det.get("fresh_cr"), "ofs_cr": det.get("ofs_cr"),
            "face_value": det.get("face_value"), "bid_lot": det.get("bid_lot"),
            "subscription": det.get("subscription") or {}, "shareholding": det.get("shareholding") or [],
            "offered": det.get("offered") or {}}
    # ── price vs issue
    if df is not None and len(df) and ip:
        starts_at_listing = ld and abs((df.index[0] - pd.Timestamp(ld)).days) <= 10
        c = float(df["close"].iloc[-1])
        prof.update(last_close=c, vs_issue=c / ip - 1)
        if starts_at_listing:
            o0, c0 = float(df["open"].iloc[0]), float(df["close"].iloc[0])
            prof.update(listing_open=o0, listing_close=c0, listing_gain=o0 / ip - 1, listing_day_close_gain=c0 / ip - 1,
                        high_since=float(df["high"].max()), low_since=float(df["low"].min()),
                        first3_high=float(df["high"].iloc[:3].max()))
        days_below = int((df["close"] < ip).sum())
        prof["days_below_issue"] = days_below
    # ── anchor book
    off = det.get("offered") or {}
    a_sh = det.get("anchor_shares")
    est = False
    if not a_sh and off.get("qib"):
        a_sh, est = off["qib"] * 1.5, True                 # anchors take up to 60% of the QIB portion
    if a_sh:
        prof["anchor"] = {"shares": a_sh, "estimated": est, "value_cr": a_sh * ip / 1e7 if ip else None,
                          "date": (pd.Timestamp(iss["start_date"]) - BDay(1)).strftime("%Y-%m-%d") if iss["start_date"] else None}
    # ── lock-in calendar with approximate sizes
    vol20 = float(df["volume"].tail(20).mean()) if df is not None and len(df) else None
    price = prof.get("last_close") or ip
    shp = prof["shareholding"]
    promoter = shp[-1]["promoter"] if shp else None
    public = shp[-1]["public"] if shp else None
    ipo_shares = (off.get("total") or 0) + (a_sh or 0) if off.get("total") else None
    today = pd.Timestamp(datetime.now().date())
    cal = []
    for key, label, d, who in unlock_dates(ld):
        sh, pct, note = None, None, ""
        if who == "anchor" and a_sh:
            sh = a_sh / 2
        elif who == "pre" and shares_out and promoter is not None:
            ipo_pct = (ipo_shares / shares_out * 100) if ipo_shares else 0
            pre_public = max(0.0, (public or 0) - ipo_pct)
            excess_prom = max(0.0, promoter - 20)
            sh = shares_out * pre_public / 100
            note = (f"About {pre_public:.1f}% held by pre-IPO investors (these often sell)"
                    + (f"; promoter shares above 20% ({excess_prom:.1f}%) also become free, but promoters seldom sell them"
                       if excess_prom > 0 else ""))
        elif who == "promoter" and shares_out and promoter is not None:
            sh = shares_out * min(20, promoter) / 100
            note = "Promoters rarely sell at this point; watch the shareholding pattern after it."
        if sh and shares_out:
            pct = sh / shares_out
        days = (d - today).days
        cal.append({"key": key, "label": label, "date": d.strftime("%Y-%m-%d"), "who": who,
                    "days_left": days, "passed": days < 0, "shares": sh, "pct_of_company": pct,
                    "value_cr": sh * price / 1e7 if sh and price else None,
                    "days_of_volume": sh / vol20 if sh and vol20 else None, "note": note})
    prof["lockins"] = cal
    nxt = [x for x in cal if not x["passed"]]
    prof["next_unlock"] = nxt[0] if nxt else None
    # how the price behaved around unlocks that already happened
    if df is not None and len(df):
        for x in cal:
            if x["passed"]:
                x["reaction"] = unlock_reaction(df, x["date"])
    return prof


def unlock_reaction(df, date, before=10, after=10):
    """Return over the 10 trading days before and after an unlock date (None if not enough data)."""
    d = pd.Timestamp(date)
    idx = df.index.searchsorted(d)
    if idx >= len(df) or idx - before < 0:
        return None
    c = df["close"].to_numpy(float)
    pre = float(c[idx - 1] / c[idx - before] - 1)
    post = float(c[min(len(c) - 1, idx + after)] / c[idx - 1] - 1) if idx + 1 < len(c) else None
    held = bool(c[idx + after] >= c[idx - 1] * 0.97) if idx + after < len(c) else None
    return {"before": pre, "after": post, "held": held, "complete": bool(idx + after < len(c))}


if __name__ == "__main__":
    import sys
    from scanner.universe import select_universe
    con = connect()
    print("IPO list:", refresh_ipo_list(con))
    syms = sys.argv[1:] or sorted({r[0] for r in con.execute("SELECT DISTINCT symbol FROM prices")} | set(select_universe(con)))
    fetch_all(con, syms)
    con.close()
