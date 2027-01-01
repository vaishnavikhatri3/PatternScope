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


def update_prices(con, symbols, period=HISTORY_PERIOD, progress=None):
    """Download daily OHLCV for every symbol and store it. Returns the symbols that got data."""
    got = []
    chunks = [symbols[i:i + DOWNLOAD_CHUNK] for i in range(0, len(symbols), DOWNLOAD_CHUNK)]
    for n, chunk in enumerate(chunks, 1):
        tickers = [_yahoo(s) for s in chunk]
        try:
            raw = yf.download(tickers, period=period, group_by="ticker", auto_adjust=True,
                              progress=False, threads=True)
        except Exception as e:
            print(f"  ! chunk {n} failed: {e}")
            continue
        for sym, tk in zip(chunk, tickers):
            try:
                df = raw[tk] if isinstance(raw.columns, pd.MultiIndex) else raw
            except KeyError:
                continue
            df = _clean(df)
            if len(df):
                save_prices(con, sym, df)
                got.append(sym)
        con.commit()
        if progress:
            progress(n, len(chunks))
    return got
