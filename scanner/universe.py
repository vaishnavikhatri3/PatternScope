"""Which stocks to scan: NSE equity list (with listing dates) and NSE surveillance lists (ASM / GSM)."""
import io
from datetime import datetime, timedelta

import pandas as pd
import requests

from config import EXTRA_SYMBOLS, NEW_LISTING_MONTHS, USER_AGENT
from scanner.db import now

EQUITY_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
ASM_URL = "https://www.nseindia.com/api/reportASM"
GSM_URL = "https://www.nseindia.com/api/reportGSM"


def _session():
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"})
    return s


def refresh_stocks(con):
    """Download NSE's list of listed equities and store symbol, name and listing date."""
    r = _session().get(EQUITY_URL, timeout=30)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.strip() for c in df.columns]
    df["listing_date"] = pd.to_datetime(df["DATE OF LISTING"].str.strip(), format="%d-%b-%Y",
                                        errors="coerce").dt.strftime("%Y-%m-%d")
    rows = [(r["SYMBOL"].strip(), r["NAME OF COMPANY"].strip(), str(r["SERIES"]).strip(),
             r["listing_date"], str(r["ISIN NUMBER"]).strip()) for _, r in df.iterrows()]
    con.executemany("INSERT OR REPLACE INTO stocks VALUES(?,?,?,?,?)", rows)
    con.commit()
    return len(rows)


def refresh_surveillance(con):
    """ASM = Additional Surveillance Measure, GSM = Graded Surveillance Measure.
    NSE puts stocks on these lists when price/volume behaviour looks abnormal."""
    s = _session()
    try:
        s.get("https://www.nseindia.com", timeout=20)   # picks up the cookies the API expects
    except requests.RequestException:
        pass
    rows = []
    try:
        asm = s.get(ASM_URL, timeout=30).json()
        for term in ("longterm", "shortterm"):
            for d in asm.get(term, {}).get("data", []):
                rows.append((d["symbol"], f"ASM-{'LT' if term == 'longterm' else 'ST'}",
                             d.get("asmSurvIndicator") or "", d.get("survDesc") or "", now()))
    except Exception as e:   # NSE sometimes blocks automated requests: keep the old list
        print(f"  ! ASM list not refreshed: {e}")
        return None
    try:
        for d in s.get(GSM_URL, timeout=30).json():
            rows.append((d["symbol"], "GSM", d.get("gsmStage") or "", d.get("survDesc") or "", now()))
    except Exception as e:
        print(f"  ! GSM list not refreshed: {e}")
    con.execute("DELETE FROM surveillance")
    con.executemany("INSERT OR REPLACE INTO surveillance VALUES(?,?,?,?,?)", rows)
    con.commit()
    return len(rows)


def select_universe(con, mode="new", months=NEW_LISTING_MONTHS, symbols=None):
    """mode: 'new' (recent listings + EXTRA_SYMBOLS), 'all' (every EQ stock), 'list' (given symbols)."""
    indian = {r[0] for r in con.execute("SELECT symbol FROM stocks WHERE isin LIKE 'IN%'")}
    if mode == "list":
        return [s.strip().upper() for s in (symbols or []) if s.strip().upper() in indian]
    # Indian companies only: ISIN must start with "IN" (registered in India)
    q = "SELECT symbol FROM stocks WHERE series IN ('EQ','BE') AND isin LIKE 'IN%'"
    params = ()
    if mode == "new":
        cutoff = (datetime.now() - timedelta(days=int(months * 30.4))).strftime("%Y-%m-%d")
        q += " AND listing_date >= ?"
        params = (cutoff,)
    syms = [r[0] for r in con.execute(q + " ORDER BY listing_date DESC", params)]
    for s in EXTRA_SYMBOLS + list(symbols or []):
        if s and s.upper() in indian and s.upper() not in syms:
            syms.append(s.upper())
    return syms
