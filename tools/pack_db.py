"""Make the small database copy that goes to GitHub / Render.

Keeps what the site needs (new listings, every NSE IPO since mid-2021, Nifty, open trades, the latest scan and
backtest), drops the rest (the "All stocks" prices), then gzips it into parts under 50 MB in data/dist/.
Any stock left out is downloaded the first time someone opens it.

    python -m tools.pack_db          # after a big local update, then commit data/dist/
"""
import gzip
import shutil
import sqlite3
from pathlib import Path

from config import BENCHMARK, DATA_DIR, EXTRA_SYMBOLS
from scanner import db
from scanner.universe import select_universe

SRC = DATA_DIR / "patternscope.db"
DIST = DATA_DIR / "dist"
TMP = DATA_DIR / "pack_tmp.db"
PART = 45 * 1024 * 1024


def keep_symbols(con):
    keep = set(select_universe(con, "new")) | {BENCHMARK} | set(EXTRA_SYMBOLS)
    keep |= {r[0] for r in con.execute("SELECT symbol FROM ipo_issues WHERE listing_date >= '2021-06-01'")}
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='positions'").fetchone():
        keep |= {r[0] for r in con.execute("SELECT symbol FROM positions")}
    return keep


def pack(log=print):
    src = db.connect()
    keep = keep_symbols(src)
    src.close()
    shutil.copyfile(SRC, TMP)
    con = sqlite3.connect(TMP)
    con.execute("CREATE TEMP TABLE keep(symbol TEXT PRIMARY KEY)")
    con.executemany("INSERT INTO keep VALUES(?)", [(s,) for s in keep])
    con.execute("DELETE FROM prices WHERE symbol NOT IN (SELECT symbol FROM keep)")
    for t in ("scans", "backtests"):                     # latest result only (older ones are history)
        con.execute(f"DELETE FROM {t} WHERE id NOT IN (SELECT MAX(id) FROM {t})")
    con.commit()
    con.execute("VACUUM")
    n = con.execute("SELECT COUNT(DISTINCT symbol) FROM prices").fetchone()[0]
    con.close()
    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir(parents=True)
    gz = DIST / "patternscope.db.gz"
    with open(TMP, "rb") as f, gzip.open(gz, "wb", compresslevel=9) as g:
        shutil.copyfileobj(f, g)
    size_db = TMP.stat().st_size
    TMP.unlink()
    data = gz.read_bytes()
    gz.unlink()
    parts = [data[i:i + PART] for i in range(0, len(data), PART)]
    for i, p in enumerate(parts):
        (DIST / f"patternscope.db.gz.part{i:02d}").write_bytes(p)
    log(f"{n} stocks kept · database {size_db / 1e6:.0f} MB → {len(data) / 1e6:.0f} MB gzip in {len(parts)} part(s) in {DIST}")


if __name__ == "__main__":
    pack()
