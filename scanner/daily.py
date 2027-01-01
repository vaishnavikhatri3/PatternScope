"""Automatic daily update: every weekday at 3:50 pm IST (after the 3:30 pm close), with no button to press.

What it does, in order
  1. new IPOs from NSE (list + subscription / anchor details for the new ones)
  2. today's prices + the full scan of new listings (same as "Run scan")
  3. Strategy 1 / Strategy 2 re-tested with today's prices (today's plan uses them)

Catch-up: if the server was off or asleep at 3:50 pm (the free online plan sleeps when nobody visits),
the update starts as soon as it wakes up, so the first visit after the close always brings fresh data.
A failed run is retried every 30 minutes, at most 3 times a day.

    python -m scanner.daily          # run it once now
"""
import threading
import time
from datetime import datetime, timedelta, timezone

from scanner import db

IST = timezone(timedelta(hours=5, minutes=30))
RUN_AT = (15, 50)          # 3:50 pm IST
CHECK_EVERY = 120          # seconds
RETRY_AFTER = 30 * 60
MAX_TRIES = 3


def now_ist():
    return datetime.now(IST)


def last_due(now=None):
    """The most recent weekday 3:50 pm IST that has already passed."""
    now = now or now_ist()
    d = now.replace(hour=RUN_AT[0], minute=RUN_AT[1], second=0, microsecond=0)
    if now < d:
        d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def next_run(now=None):
    now = now or now_ist()
    d = now.replace(hour=RUN_AT[0], minute=RUN_AT[1], second=0, microsecond=0)
    if now >= d:
        d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def last_scan_time(con):
    r = con.execute("SELECT run_at FROM scans WHERE universe='new' ORDER BY id DESC LIMIT 1").fetchone()
    return datetime.strptime(r[0], "%Y-%m-%d %H:%M").replace(tzinfo=IST) if r else None


def is_due(con, now=None):
    last = last_scan_time(con)
    return last is None or last < last_due(now)


def status():
    con = db.connect()
    last = last_scan_time(con)
    due = is_due(con)
    con.close()
    fmt = lambda d: d.strftime("%a %d %b, %I:%M %p").replace(" 0", " ") if d else None
    return {"last_scan": fmt(last), "due": due, "next_run": fmt(next_run()), "run_at": "3:50 pm IST, Monday to Friday",
            "tries_today": STATE["tries"] if STATE["day"] == now_ist().date() else 0, "last_error": STATE["error"]}


def update(log=print):
    """The full daily job."""
    from scanner import ipo, run_scan, strategies
    t0 = time.time()
    log(f"Automatic daily update · {now_ist():%d %b %Y %I:%M %p} IST")
    try:                                                 # NSE sometimes blocks cloud servers: never stop the update for it
        con = ipo.connect()
        log(f"NSE IPO list: {ipo.refresh_ipo_list(con)} issues")
        since = (now_ist() - timedelta(days=60)).strftime("%Y-%m-%d")
        new = [r[0] for r in con.execute("SELECT symbol FROM ipo_issues WHERE listing_date >= ?", (since,))]
        ipo.fetch_all(con, new, max_age_days=3, log=log)
        con.close()
    except Exception as e:                               # noqa: BLE001
        log(f"  IPO data skipped today ({str(e)[:90]}); using the saved data")
    run_scan.run("new", log=log)
    log("Re-testing Strategy 1 and Strategy 2 ...")
    strategies.run(log=log)
    log(f"Daily update finished in {time.time() - t0:.0f}s")


STATE = {"day": None, "tries": 0, "last_try": 0.0, "error": None, "started": False}


def start(run_job, is_busy):
    """Background thread. run_job(name, fn) runs a job the same way the buttons do (log shown in the app)."""
    if STATE["started"]:
        return
    STATE["started"] = True

    def loop():
        time.sleep(20)                                   # let the server finish starting
        while True:
            try:
                today = now_ist().date()
                if STATE["day"] != today:
                    STATE.update(day=today, tries=0, error=None)
                con = db.connect()
                due = is_due(con)
                con.close()
                if due and not is_busy() and STATE["tries"] < MAX_TRIES and time.time() - STATE["last_try"] > RETRY_AFTER:
                    STATE["tries"] += 1
                    STATE["last_try"] = time.time()
                    ok = run_job("daily", update)
                    STATE["error"] = None if ok else "last automatic update failed; it will retry"
            except Exception as e:                       # noqa: BLE001  the scheduler must never die
                STATE["error"] = str(e)[:200]
            time.sleep(CHECK_EVERY)

    threading.Thread(target=loop, name="daily-update", daemon=True).start()


if __name__ == "__main__":
    update()
