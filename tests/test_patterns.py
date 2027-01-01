"""Checks the detectors on made-up price series where we know the right answer.
Run:  python -m tests.test_patterns
"""
import numpy as np
import pandas as pd

from scanner.patterns import find_cup_handles, ipo_base_events
from scanner.risk import risk_score


def frame(close, vol=None, start="2025-01-01", noise=0.004, seed=1):
    rng = np.random.default_rng(seed)
    close = np.asarray(close, float)
    n = len(close)
    wig = close * noise
    df = pd.DataFrame({
        "open": close - wig * rng.uniform(-1, 1, n),
        "high": close + wig * rng.uniform(0.5, 1.5, n),
        "low": close - wig * rng.uniform(0.5, 1.5, n),
        "close": close,
        "volume": vol if vol is not None else np.full(n, 100_000.0),
    }, index=pd.bdate_range(start, periods=n))
    return df


def cup_series(shape="U"):
    up = np.linspace(60, 100, 60)
    t = np.linspace(0, 1, 60)
    if shape == "U":
        cup = 100 - 25 * np.sin(np.pi * t) ** 0.5          # wide flat bottom
    else:
        cup = 100 - 25 * (1 - np.abs(2 * t - 1))             # sharp V
    cup[-1] = 99.5
    handle = np.concatenate([np.linspace(99, 92, 6), np.linspace(92, 96, 6)])
    brk = np.array([103.0, 105.0, 106.0])
    close = np.concatenate([up, cup, handle, brk])
    vol = np.full(len(close), 100_000.0)
    vol[120:132] = 60_000                                  # handle volume dries up
    vol[132] = 250_000                                      # breakout volume surge
    return close, vol


def test_cup_found():
    close, vol = cup_series("U")
    pats = find_cup_handles(frame(close, vol))
    brk = [p for p in pats if p["status"] == "breakout"]
    assert brk, f"expected a breakout, got {[p['status'] for p in pats]}"
    p = brk[-1]
    assert p["breakout_index"] == 132, p["breakout_index"]
    assert 0.2 < p["metrics"]["depth"] < 0.3
    assert p["metrics"]["breakout_vol_mult"] > 1.4
    print("  cup & handle breakout found, score", p["score"], "|", "; ".join(p["notes"]))


def test_v_rejected():
    close, vol = cup_series("V")
    pats = find_cup_handles(frame(close, vol))
    assert not [p for p in pats if p["status"] == "breakout"], "a sharp V must not count as a cup"
    print("  sharp V-bottom correctly rejected")


def test_forming_handle():
    close, vol = cup_series("U")
    pats = find_cup_handles(frame(close[:132], vol[:132]))
    assert any(p["status"] == "forming" for p in pats), [p["status"] for p in pats]
    print("  handle still forming (before breakout) detected")


def test_ipo_base():
    run = np.linspace(100, 150, 10)
    base = 140 + 6 * np.sin(np.linspace(0, 6, 30))
    brk = np.array([152.0, 155.0])
    close = np.concatenate([run, base, brk])
    df = frame(close, start="2026-01-05")
    ev = ipo_base_events(df, "2026-01-05")
    assert any(e["status"] == "breakout" for e in ev), ev
    print("  IPO base breakout found")
    ev = ipo_base_events(df, "2020-01-01")
    assert ev == [], "history that does not start at listing must be ignored"


def test_risk():
    close = np.concatenate([np.full(100, 20.0), 20 * 1.05 ** np.arange(1, 21)])
    df = frame(close, noise=0.0)
    df["high"] = df["close"]
    df["volume"] = 2000.0
    df.iloc[-5:, df.columns.get_loc("volume")] = 60000
    r = risk_score(df, [{"list": "ASM-ST", "stage": "Stage I", "description": ""}])
    assert r["level"] == "High", r
    print("  pump-like stock flagged High risk:", r["score"])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("All tests passed")
