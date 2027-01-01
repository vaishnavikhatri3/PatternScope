"""Daily price download (Yahoo Finance, NSE tickers end in .NS) with a SQLite cache."""
import warnings

import pandas as pd
import yfinance as yf

from config import DOWNLOAD_CHUNK, HISTORY_PERIOD
from scanner.db import save_prices

warnings.filterwarnings("ignore", category=FutureWarning)


def _yahoo(symbol):
    return symbol if symbol.startswith("^") else f"{symbol}.NS"


def _clean(df):
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
    df = df.dropna(subset=["open", "high", "low", "close"])
    df = df[(df["close"] > 0) & (df["high"] >= df["low"])]
    df["volume"] = df["volume"].fillna(0)
    return df


def _download(chunk, **when):
    """One yfinance request for a list of symbols. Returns {symbol: cleaned DataFrame}."""
    tickers = [_yahoo(s) for s in chunk]
    raw = yf.download(tickers, group_by="ticker", auto_adjust=True, progress=False, threads=True, **when)
    out = {}
    for sym, tk in zip(chunk, tickers):
        try:
            df = raw[tk] if isinstance(raw.columns, pd.MultiIndex) else raw
        except KeyError:
            continue
        df = _clean(df)
        if len(df):
            out[sym] = df
    return out


def _saved(con, symbols):
    """{symbol: (last saved date, number of saved days)} for symbols already in the database."""
    q = ",".join("?" * len(symbols))
    return {r[0]: (r[1], r[2]) for r in con.execute(
        f"SELECT symbol, MAX(date), COUNT(*) FROM prices WHERE symbol IN ({q}) GROUP BY symbol", symbols)} if symbols else {}


def _matches(con, sym, df, tol=0.015):
    """Do the overlapping days agree with what is saved? A split / bonus makes Yahoo rewrite the whole
    (adjusted) history, so a mismatch means the saved prices are on an old scale."""
    old = con.execute("SELECT date, close FROM prices WHERE symbol=? AND date>=?",
                      (sym, df.index[0].strftime("%Y-%m-%d"))).fetchall()
    new = {d.strftime("%Y-%m-%d"): c for d, c in df["close"].items()}
    both = [(c, new[d]) for d, c in old if d in new]
    return all(abs(b / a - 1) <= tol for a, b in both if a)


def update_prices(con, symbols, period=HISTORY_PERIOD, progress=None, full=False):
    """Bring every symbol up to date and store it. Returns the symbols that got data.

    Stocks already saved download only the days since their last saved day (plus a week of overlap),
    not 5 years again. New stocks, and stocks whose overlap doesn't match (split / bonus), get the full history."""
    symbols = list(dict.fromkeys(symbols))
    saved = {} if full else _saved(con, symbols)
    fresh = [s for s in symbols if s not in saved or saved[s][1] < 2]
    groups = {}                                          # same last day -> one request start date
    for s in symbols:
        if s in saved and saved[s][1] >= 2:
            groups.setdefault(saved[s][0], []).append(s)
    jobs = [(c, {"period": period}) for c in _chunks(fresh)]
    for last, syms in sorted(groups.items()):
        start = (pd.Timestamp(last) - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
        jobs += [(c, {"start": start}) for c in _chunks(syms, 100)]
    got, redo, n_new, n_inc = [], [], 0, 0
    for n, (chunk, when) in enumerate(jobs, 1):
        try:
            data = _download(chunk, **when)
        except Exception as e:
            print(f"  ! chunk {n} failed: {e}")
            continue
        for sym, df in data.items():
            if "start" in when and not _matches(con, sym, df):
                redo.append(sym)
                continue
            save_prices(con, sym, df)
            got.append(sym)
            n_inc += "start" in when
            n_new += "period" in when
        con.commit()
        if progress:
            progress(n, len(jobs))
    for chunk in _chunks(redo):                          # split / bonus: replace the whole history
        try:
            data = _download(chunk, period=period)
        except Exception as e:
            print(f"  ! re-download failed: {e}")
            continue
        for sym, df in data.items():
            con.execute("DELETE FROM prices WHERE symbol=?", (sym,))
            save_prices(con, sym, df)
            got.append(sym)
        con.commit()
    update_prices.last = {"new": n_new, "updated": n_inc, "rewritten": len(redo)}
    return got


def _chunks(xs, size=DOWNLOAD_CHUNK):
    return [xs[i:i + size] for i in range(0, len(xs), size)]
