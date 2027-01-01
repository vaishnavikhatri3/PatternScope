"""Decision check: turn IPO + company numbers into "how much should I trust this setup?".

It never changes the chart signal (Buy zone / Get ready / ...). It adds:
  • a list of ✓ / ✗ facts, each with points (0 = shown for information only),
  • a conviction level: High · Normal · Low · Wait · Avoid,
  • a size multiplier applied to the normal position size (1% risk rule).

Points are given ONLY where the backtest showed a difference (see the "IPO facts" table in the
Backtest tab). What the backtest found (Dec 2026, ~2 years of NSE listings):
  ✓ Setup track record   first-week / listing-day highs and IPO bases on REAL IPOs made money in both
                          halves of the period (+6% / +7% / +2% per trade); the same setups on SME moves
                          and demergers made ~0 or lost                          → ±1 from its own record
  ✓ 90-day anchor unlock  66% of stocks fell vs Nifty in the 10 days after it    → Wait
  ✗ QIB subscription, listing gain, price vs IPO price: no consistent edge       → 0 points, info only
Company facts can't be backtested (only today's numbers exist), so they carry ±1 and say "(not tested)".
"""
from config import EDGE

TRACK_GROUP = {"cup_handle": ("groups", "Cup & Handle"), "first_week": ("ipo_groups", "First-week high"),
               "issue_reclaim": ("ipo_groups", "Issue-price reclaim"), "listing_high": ("ipo_groups", "Listing-day high")}


def _f(ok, pts, text, tested=True, kind="ipo"):
    return {"ok": ok, "pts": pts, "text": text, "tested": tested, "kind": kind}


def track_record(p, ipo, bt, rules=EDGE):
    """Backtest result of this kind of setup: {'name', 'trades', 'win', 'avg'} or None."""
    if not bt:
        return None
    split = {"ipo_base": "IPO Base", "first_week": "First-week high", "listing_high": "Listing-day high"}
    if p.get("type") in split:
        lab = split[p["type"]]
        where, name = "ipo_groups", f"{lab}: real NSE IPO" if ipo else f"{lab}: other new listing (SME move, demerger…)"
    elif p.get("type") in TRACK_GROUP:
        where, name = TRACK_GROUP[p["type"]]
    else:
        return None
    g = (bt.get(where) or {}).get(name)
    if not g or (g.get("plan") or {}).get("trades", 0) < rules["min_trades"]:
        return None
    pl = g["plan"]
    return {"name": name, "trades": pl["trades"], "win": pl["win_rate"], "avg": pl["avg_return"]}


def evaluate(p, ipo=None, comp_facts=None, comp=None, bt=None, rules=EDGE):
    """p: pattern, ipo: ipo.ipo_profile(...), comp_facts: company.facts(...), bt: latest backtest summary."""
    W = rules["weights"]
    f = []
    wait = None
    # 1. this setup's own backtest record (tested)
    tr = track_record(p, ipo, bt, rules)
    if tr:
        good, bad = tr["avg"] >= rules["track_good"], tr["avg"] < 0
        f.append(_f(True if good else False if bad else None, W["track"] if good else -W["track"] if bad else 0,
                    f"Past '{tr['name']}' trades: {tr['trades']} trades, {tr['win']:.0%} won, {tr['avg']:+.1%} average per trade"))
    elif p.get("type") in ("vcp", "flag"):
        f.append(_f(None, 0, "This pattern is not in the backtest yet: no track record to lean on", tested=False))
    if ipo:
        # 2. unlocks (tested: only the 90-day anchor unlock showed a clear fall)
        nx = ipo.get("next_unlock")
        if nx and nx["who"] != "promoter" and 0 <= nx["days_left"] <= rules["unlock_wait_days"]:
            size = (f" (~{nx['pct_of_company']:.1%} of the company"
                    + (f", {nx['days_of_volume']:.0f} days of normal volume)" if nx.get("days_of_volume") else ")")) if nx.get("pct_of_company") else ""
            if nx["key"] in rules["wait_unlocks"]:
                f.append(_f(False, 0, f"{nx['label']} in {nx['days_left']} days{size}. In the backtest 66% of stocks fell "
                                      f"vs the Nifty in the 10 days after this unlock"))
                wait = nx
            else:
                f.append(_f(None, 0, f"{nx['label']} in {nx['days_left']} days{size}. This unlock did not hurt prices on "
                                     f"average in the backtest, but watch the volume that day"))
        elif nx and nx["who"] != "promoter" and nx["days_left"] <= 60:
            f.append(_f(None, 0, f"Next lock-in expiry in {nx['days_left']} days ({nx['date']}): note it in your journal"))
        held = [x for x in ipo.get("lockins") or [] if x["passed"] and x.get("reaction") and x["reaction"].get("held") is not None
                and x["who"] != "promoter"]
        if held:
            last = held[-1]
            who = last["label"].split(":")[0]
            if last["reaction"]["held"]:
                f.append(_f(True, W["unlock_held"], f"Price held up after the last unlock ({who}, "
                                                    f"{last['reaction']['after']:+.0%} in 10 days): the supply was absorbed", tested=False))
            else:
                f.append(_f(False, -W["unlock_held"], f"Price fell {last['reaction']['after']:.0%} in the 10 days after the last unlock ({who}): "
                                                      f"weak demand", tested=False))
        # 3. IPO facts shown for context (backtest: no consistent edge → 0 points)
        q = (ipo.get("subscription") or {}).get("qib")
        if q is not None:
            f.append(_f(None, 0, f"QIB bids on NSE {q:.1f}x (info only: in the backtest this number did not separate winners from losers)"))
        ip, c = ipo.get("issue_price"), ipo.get("last_close")
        if ip and c:
            f.append(_f(None, 0, f"Price is {c / ip - 1:+.0%} vs the IPO price ₹{ip:,.0f}"
                                 + (" (below it, IPO holders may sell at break-even: ₹" + f"{ip:,.0f} is resistance)" if c < ip else "")))
    elif p.get("type") == "ipo_base":
        f.append(_f(None, 0, "Not an NSE IPO (SME move, demerger or direct listing): no IPO price or lock-ins to track"))
    # 4. company facts: shown, small weight, not backtestable
    cf = comp_facts or {}
    if "profitable" in cf:
        f.append(_f(cf["profitable"], W["profit"] if cf["profitable"] else -W["profit"],
                    "Company made a profit last year" if cf["profitable"] else "Company made a LOSS last year", tested=False, kind="company"))
    if cf.get("profit_growing") is not None:
        f.append(_f(cf["profit_growing"], 0, "Profit grew vs the year before" if cf["profit_growing"] else "Profit fell vs the year before",
                    tested=False, kind="company"))
    if cf.get("revenue_fast"):
        g = (comp or {}).get("revenueGrowth")
        f.append(_f(True, 0, f"Sales growing fast ({g:+.0%} vs a year ago)" if g is not None else "Sales growing fast",
                    tested=False, kind="company"))
    if cf.get("high_debt"):
        f.append(_f(False, -W["debt"], "High debt (more debt than shareholder money)", tested=False, kind="company"))
    if cf.get("very_expensive"):
        pe = (comp or {}).get("trailingPE")
        f.append(_f(None, 0, f"Very expensive: P/E {pe:.0f}. Moves can be sharp both ways", tested=False, kind="company"))

    score = sum(x["pts"] for x in f)
    if wait:
        level = "Wait"
    elif score <= rules["avoid_at"]:
        level = "Avoid"
    elif score < 0:
        level = "Low"
    elif score >= rules["high_at"] and tr and tr["avg"] >= rules["track_good"]:
        level = "High"                 # High needs tested evidence: the setup's own track record must be good
    else:
        level = "Normal"
    mult = rules["size_mult"][level]
    why = {"High": "The setup's track record and the facts support it. Use your normal full size.",
           "Normal": "Nothing strong for or against (or no tested track record for this setup). Use 3/4 of the normal size.",
           "Low": "Some facts are against it. If you buy, use half size.",
           "Wait": f"Don't buy yet: the 90-day anchor lock-in ends on {wait['date']}. Let that selling pass (about 10 trading days), "
                   f"then look again." if wait else "",
           "Avoid": "Too many facts against it. Skip this one."}[level]
    return {"level": level, "score": score, "size_mult": mult, "message": why, "factors": f,
            "unknown": not ipo and not cf and not tr}
