"""SQLite storage: stock list, daily prices, surveillance lists, scan and backtest results."""
import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pandas as pd

from config import DATA_DIR, DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS stocks(
    symbol TEXT PRIMARY KEY, name TEXT, series TEXT, listing_date TEXT, isin TEXT);
CREATE TABLE IF NOT EXISTS prices(
    symbol TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL,
    PRIMARY KEY(symbol, date));
CREATE TABLE IF NOT EXISTS surveillance(
    symbol TEXT, list TEXT, stage TEXT, description TEXT, updated TEXT,
    PRIMARY KEY(symbol, list));
CREATE TABLE IF NOT EXISTS scans(
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_at TEXT, universe TEXT, n_stocks INTEGER, results TEXT);
CREATE TABLE IF NOT EXISTS backtests(
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_at TEXT, summary TEXT, trades TEXT);
"""


def connect():
    DATA_DIR.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.executescript(SCHEMA)
    return con


def now():
    """Indian time, also on a cloud server that runs in UTC."""
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M")


def save_prices(con, symbol, df):
    rows = [(symbol, d.strftime("%Y-%m-%d"), r.open, r.high, r.low, r.close, r.volume)
            for d, r in df.iterrows()]
    con.executemany("INSERT OR REPLACE INTO prices VALUES(?,?,?,?,?,?,?)", rows)


def load_prices(con, symbol):
    df = pd.read_sql_query(
        "SELECT date, open, high, low, close, volume FROM prices WHERE symbol=? ORDER BY date",
        con, params=(symbol,), parse_dates=["date"])
    return df.set_index("date")


def stock_info(con, symbol):
    row = con.execute("SELECT symbol, name, series, listing_date, isin FROM stocks WHERE symbol=?",
                      (symbol,)).fetchone()
    if not row:
        return {"symbol": symbol, "name": symbol, "listing_date": None}
    return dict(zip(["symbol", "name", "series", "listing_date", "isin"], row))


def surveillance_for(con, symbol):
    rows = con.execute("SELECT list, stage, description FROM surveillance WHERE symbol=?",
                       (symbol,)).fetchall()
    return [{"list": a, "stage": b, "description": c} for a, b, c in rows]


def save_scan(con, universe, results):
    con.execute("INSERT INTO scans(run_at, universe, n_stocks, results) VALUES(?,?,?,?)",
                (now(), universe, len(results), json.dumps(results)))
    con.commit()


def latest_scan(con):
    row = con.execute("SELECT run_at, universe, n_stocks, results FROM scans ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    return {"run_at": row[0], "universe": row[1], "n_stocks": row[2], "results": json.loads(row[3])}


def save_backtest(con, summary, trades):
    con.execute("INSERT INTO backtests(run_at, summary, trades) VALUES(?,?,?)",
                (now(), json.dumps(summary), json.dumps(trades)))
    con.commit()


def latest_backtest(con):
    row = con.execute("SELECT run_at, summary, trades FROM backtests ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    return {"run_at": row[0], "summary": json.loads(row[1]), "trades": json.loads(row[2])}
