"""My Trades: positions you actually bought, checked every day against the exit rules."""
from datetime import datetime

import numpy as np

from config import PLAN
from scanner import db
from scanner.indicators import sma

SCHEMA = """
CREATE TABLE IF NOT EXISTS positions(
    id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, pattern TEXT, opened TEXT,
    entry REAL, qty INTEGER, stop REAL, t1 REAL, t2 REAL,
    partial_done INTEGER DEFAULT 0, partial_price REAL, partial_qty INTEGER,
    status TEXT DEFAULT 'open', exit_date TEXT, exit_price REAL, notes TEXT, created TEXT);
"""

COLS = ["id", "symbol", "pattern", "opened", "entry", "qty", "stop", "t1", "t2", "partial_done",
        "partial_price", "partial_qty", "status", "exit_date", "exit_price", "notes", "created"]


def connect():
    con = db.connect()
    con.executescript(SCHEMA)
    return con


def all_positions(con):
    return [dict(zip(COLS, r)) for r in con.execute(f"SELECT {','.join(COLS)} FROM positions ORDER BY status DESC, opened DESC")]


def add(con, d):
    entry = float(d["entry"])
    stop = float(d.get("stop") or entry * (1 - PLAN["stop_max"]))
    t1 = float(d.get("t1") or entry * (1 + PLAN["t1"]))
    t2 = float(d.get("t2") or t1 * 1.1)
    if not (stop < entry < t1):
        raise ValueError("Stop must be below the entry price and target 1 above it.")
    cur = con.execute(
        "INSERT INTO positions(symbol, pattern, opened, entry, qty, stop, t1, t2, notes, created) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (d["symbol"].upper(), d.get("pattern") or "", d.get("opened") or datetime.now().strftime("%Y-%m-%d"),
         entry, int(d["qty"]), stop, t1, t2, d.get("notes") or "", db.now()))
    con.commit()
    return cur.lastrowid


def act(con, pid, d):
    a = d.get("action")
    p = con.execute("SELECT entry, qty, stop FROM positions WHERE id=?", (pid,)).fetchone()
    if not p:
        raise ValueError("Trade not found")
    entry, qty, stop = p
    if a == "partial":
        price = float(d.get("price") or 0) or None
        pq = int(d.get("qty") or qty // 2 or 1)
        if pq >= qty:
            raise ValueError("Partial quantity must be less than the full quantity.")
        con.execute("UPDATE positions SET partial_done=1, partial_price=?, partial_qty=?, stop=? WHERE id=?",
                    (price, pq, max(stop, entry), pid))
    elif a == "close":
        con.execute("UPDATE positions SET status='closed', exit_price=?, exit_date=? WHERE id=?",
                    (float(d["price"]), d.get("date") or datetime.now().strftime("%Y-%m-%d"), pid))
    elif a == "stop":
        if float(d["stop"]) >= entry * 2:
            raise ValueError("That stop looks wrong.")
        con.execute("UPDATE positions SET stop=? WHERE id=?", (float(d["stop"]), pid))
    elif a == "delete":
        con.execute("DELETE FROM positions WHERE id=?", (pid,))
    else:
        raise ValueError("Unknown action")
    con.commit()


def evaluate(con, pos, rules=PLAN):
    """What should I do with this trade today?"""
    out = dict(pos)
    if pos["status"] == "closed":
        rem = pos["qty"] - (pos["partial_qty"] or 0) if pos["partial_done"] else pos["qty"]
        pnl = rem * (pos["exit_price"] - pos["entry"])
        if pos["partial_done"] and pos["partial_price"]:
            pnl += pos["partial_qty"] * (pos["partial_price"] - pos["entry"])
        out.update(pnl=round(pnl, 2), pnl_pct=pnl / (pos["entry"] * pos["qty"]))
        return out
    df = db.load_prices(con, pos["symbol"])
    if df.empty:
        out.update(signal="NO_DATA", signal_label="No price data", advice=["Run a scan to download prices."])
        return out
    c = float(df["close"].iloc[-1])
    ma = sma(df["close"], rules["trail_ma"]).iloc[-1]
    s50 = sma(df["close"], 50).iloc[-1]
    since = df[df.index >= pos["opened"]]
    days = max(0, len(since) - 1)
    hi_since = float(since["high"].max()) if len(since) else c
    entry, stop = pos["entry"], pos["stop"]
    gain = c / entry - 1
    partial = bool(pos["partial_done"])
    rem = pos["qty"] - (pos["partial_qty"] or 0) if partial else pos["qty"]
    pnl = rem * (c - entry) + ((pos["partial_qty"] or 0) * ((pos["partial_price"] or c) - entry) if partial else 0)

    advice = []
    if c <= stop:
        sig = "EXIT"
        advice.append(f"Closed at ₹{c:,.2f}, at or below your stop ₹{stop:,.2f}. Sell the position now. "
                      "Small losses are part of the plan.")
    elif c >= pos["t2"]:
        sig = "BOOK"
        advice.append(f"Target 2 ₹{pos['t2']:,.2f} reached. Book the profit on the remaining shares.")
    elif not partial and hi_since >= pos["t1"]:
        sig = "BOOK_HALF"
        advice.append(f"Target 1 ₹{pos['t1']:,.2f} was reached. Sell half ({pos['qty'] // 2} shares) and press "
                      f"“Booked half” so the stop moves up to your entry ₹{entry:,.2f}.")
    elif partial and not np.isnan(ma) and c < ma:
        sig = "EXIT"
        advice.append(f"Closed below its {rules['trail_ma']}-day average (₹{ma:,.2f}). The up-move is over: sell the rest.")
    elif not partial and days >= rules["time_stop_days"] and gain < rules["time_stop_gain"]:
        sig = "TIME_EXIT"
        advice.append(f"{days} trading days and only {gain:+.1%}. It isn't working: consider selling and using the money elsewhere.")
    else:
        sig = "HOLD"
        if partial:
            trail = max(stop, float(ma) if not np.isnan(ma) else stop)
            advice.append(f"Hold the rest. Sell on a close below ₹{trail:,.2f} (your {rules['trail_ma']}-day-average trailing exit).")
        else:
            advice.append(f"Hold. Stop ₹{stop:,.2f} ({stop / c - 1:.1%} away), target 1 ₹{pos['t1']:,.2f} ({pos['t1'] / c - 1:+.1%} away).")
    if sig == "HOLD" and not np.isnan(s50) and c < s50:
        advice.append("Warning: price is below its 50-day average. Be ready to exit.")
    if sig == "HOLD" and not partial and gain >= 0.10 and stop < entry:
        advice.append(f"Up {gain:.0%}: you may raise the stop to your entry ₹{entry:,.2f} to protect the trade.")

    labels = {"EXIT": "Exit now", "BOOK": "Book profit", "BOOK_HALF": "Book half", "TIME_EXIT": "Time stop", "HOLD": "Hold"}
    out.update(signal=sig, signal_label=labels[sig], advice=advice, close=round(c, 2), days=days,
               gain=gain, pnl=round(pnl, 2), pnl_pct=pnl / (entry * pos["qty"]),
               value=round(rem * c, 2), last_date=df.index[-1].strftime("%Y-%m-%d"),
               trail=None if np.isnan(ma) else round(float(ma), 2))
    return out
