"""PatternScope web dashboard.   Run:  python app.py   then open http://127.0.0.1:5050"""
import math
import os
import threading
import traceback

from flask import Flask, request, send_from_directory
from flask import jsonify as _jsonify

from config import BASE_DIR
from config import BENCHMARK, PLAN
from scanner import backtest, company, daily, db, intraday, positions, run_scan, strategies
from scanner.data import update_prices
from scanner.market import market_status
from scanner.tradeplan import levels
from scanner.indicators import candles, series_points, sma
from scanner.patterns import history_patterns

app = Flask(__name__, static_folder=str(BASE_DIR / "static"), static_url_path="/static")
app.json.sort_keys = False


def _clean(x):
    """NaN / numpy values are not valid JSON: turn them into plain numbers or null."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if hasattr(x, "item") and not isinstance(x, (str, bytes)):
        x = x.item()
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    return x


def jsonify(obj):
    return _jsonify(_clean(obj))

JOB = {"running": False, "name": None, "log": []}
_lock = threading.Lock()


def _log(msg):
    JOB["log"].append(str(msg))
    JOB["log"] = JOB["log"][-200:]


def _job(name, fn, *args):
    ok = False
    try:
        fn(*args, log=_log)
        _log("✔ finished")
        ok = True
    except Exception as e:
        _log(f"✖ error: {e}")
        traceback.print_exc()
    finally:
        JOB["running"] = False
    return ok


def _auto_job(name, fn):
    """Used by the automatic daily update: same log as the buttons, never two jobs at once."""
    with _lock:
        if JOB["running"]:
            return False
        JOB.update(running=True, name=name, log=[], started=daily.now_ist().strftime("%I:%M %p").lstrip("0"))
    return _job(name, fn)


if os.environ.get("PS_AUTO_UPDATE", "1") != "0":
    daily.start(_auto_job, lambda: JOB["running"])


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/patterns")
def patterns_guide():
    return send_from_directory(app.static_folder, "patterns.html")


@app.get("/api/scan")
def api_scan():
    con = db.connect()
    s = db.latest_scan(con) or {"results": [], "run_at": None}
    s["market"] = market_status(con)
    s["plan_rules"] = PLAN
    con.close()
    return jsonify(s)


@app.get("/api/stock/<symbol>")
def api_stock(symbol):
    symbol = symbol.upper().strip()
    con = db.connect()
    if not con.execute("SELECT 1 FROM stocks WHERE symbol=? AND isin LIKE 'IN%'", (symbol,)).fetchone():
        con.close()
        return jsonify({"error": f"{symbol} is not an Indian company listed on NSE."}), 404
    df = db.load_prices(con, symbol)
    if len(df) < 20:                     # not in the database yet: fetch it now
        update_prices(con, [symbol])
        df = db.load_prices(con, symbol)
    info = db.stock_info(con, symbol)
    market = market_status(con)
    detail = run_scan.analyse(con, symbol, info, market=market) if len(df) >= 2 else None
    if detail is None:                   # brand-new listings pass with a few days; others need 20
        con.close()
        return jsonify({"error": f"No price data for {symbol}. Check the NSE symbol."}), 404
    hist = history_patterns(df, info.get("listing_date"), (detail.get("ipo") or {}).get("issue_price"))
    for p in hist:
        p["result"] = None
        if p["breakout_index"] < len(df) - 1:
            entry, exit_px, t, why = backtest.simulate(df, p)
            p["result"] = {"return": float(exit_px / entry - 1), "exit_reason": why,
                           "exit_date": df.index[t].strftime("%Y-%m-%d")}
            p["plan_result"] = backtest.simulate_plan(df, p)
            stop, t1, t2 = levels(p, float(df["close"].iloc[p["breakout_index"]]))
            p["levels"] = {"entry": round(float(df["close"].iloc[p["breakout_index"]]), 2),
                           "stop": stop, "t1": t1, "t2": t2}
        p.pop("end_index", None)
        p.pop("breakout_index", None)
    con.close()
    return jsonify({
        **detail,
        "market": market,
        "candles": candles(df),
        "sma50": series_points(df.assign(s=sma(df["close"], 50)), "s"),
        "sma200": series_points(df.assign(s=sma(df["close"], 200)), "s"),
        "history": hist,
    })


@app.get("/api/tf/<symbol>")
def api_timeframe(symbol):
    """Candles + Cup & Handle / VCP / Bull Flag on another timeframe (1m, 5m, 15m, 1h, 1w)."""
    symbol = symbol.upper().strip()
    tf = request.args.get("tf", "5m")
    if tf not in intraday.TF:
        return jsonify({"error": "Unknown timeframe"}), 400
    con = db.connect()
    try:
        return jsonify(intraday.analyse_tf(con, symbol, tf))
    except Exception as e:                                   # noqa: BLE001
        return jsonify({"error": f"Could not load {tf} data: {str(e)[:150]}"}), 502
    finally:
        con.close()


@app.get("/api/intraday_backtest")
def api_intraday_backtest():
    b = intraday.bt_results()
    return jsonify({k: v for k, v in (b or {}).items() if k != "trades"} if b else {"error": "No intraday backtest yet"})


_TODAY = {"key": None, "data": None}


@app.get("/api/strategies")
def api_strategies():
    """Both strategies: rules, account test, trades, and today's plan on recent real NSE IPOs."""
    d = strategies.load()
    if not d:
        return jsonify({"error": "Strategies not tested yet"})
    key = db.now()[:15]                  # re-check recent IPOs every 10 minutes
    if _TODAY["key"] != key or request.args.get("refresh") == "1":
        con = db.connect()
        _TODAY.update(key=key, data=strategies.recent_ipos(con))
        con.close()
    res, m = _TODAY["data"]
    cap = float(request.args.get("capital") or strategies.START)
    for k, S in strategies.STRATS.items():
        d["strategies"][k]["today"] = strategies.todays_plan(res, m, S, cap)
        d["strategies"][k]["rules"] = S
    d["market"] = m
    d["capital"] = cap
    return jsonify(d)


@app.get("/api/company/<symbol>")
def api_company(symbol):
    """Company basics for the "About the company" dropdown (loaded only when it is opened)."""
    symbol = symbol.upper().strip()
    con = company.connect()
    d = company.get(con, symbol, refresh=request.args.get("refresh") == "1")
    con.close()
    return jsonify(d or {"error": "No company data"})


@app.get("/api/backtest")
def api_backtest():
    con = db.connect()
    b = db.latest_backtest(con)
    con.close()
    return jsonify(b or {"summary": None, "trades": []})


@app.post("/api/run")
def api_run():
    body = request.get_json(silent=True) or {}
    with _lock:
        if JOB["running"]:
            return jsonify({"error": "A job is already running"}), 409
        JOB.update(running=True, name=body.get("job", "scan"), log=[], started=daily.now_ist().strftime("%I:%M %p").lstrip("0"))
    if JOB["name"] == "backtest":
        args = (backtest.run,)
    elif JOB["name"] == "strategies":
        args = (strategies.run,)
    else:
        syms = [s.strip().upper() for s in body.get("symbols", "").split(",") if s.strip()]
        args = (lambda log: run_scan.run(body.get("universe", "new"), int(body.get("months", 24)),
                                         syms, bool(body.get("skip_download")), log=log),)
    threading.Thread(target=_job, args=(JOB["name"], *args), daemon=True).start()
    return jsonify({"started": JOB["name"]})


@app.get("/api/status")
def api_status():
    return jsonify(JOB)


@app.get("/api/auto")
def api_auto():
    """When the data was last updated and when the next automatic update runs."""
    return jsonify({**daily.status(), "job": {k: JOB.get(k) for k in ("running", "name", "started")},
                    "last_line": JOB["log"][-1] if JOB["log"] else None})


# ---------------- My Trades ----------------
@app.get("/api/positions")
def api_positions():
    con = positions.connect()
    rows = [positions.evaluate(con, p) for p in positions.all_positions(con)]
    con.close()
    return jsonify({"positions": rows})


@app.post("/api/positions")
def api_positions_add():
    body = request.get_json(silent=True) or {}
    con = positions.connect()
    try:
        sym = (body.get("symbol") or "").upper().strip()
        if not con.execute("SELECT 1 FROM stocks WHERE symbol=? AND isin LIKE 'IN%'", (sym,)).fetchone():
            raise ValueError(f"{sym} is not an Indian company listed on NSE.")
        if int(body.get("qty") or 0) <= 0 or float(body.get("entry") or 0) <= 0:
            raise ValueError("Enter a buy price and a quantity.")
        if len(db.load_prices(con, sym)) == 0:
            update_prices(con, [sym])
        pid = positions.add(con, body)
    except (ValueError, KeyError) as e:
        con.close()
        return jsonify({"error": str(e)}), 400
    con.close()
    return jsonify({"id": pid})


@app.post("/api/positions/<int:pid>")
def api_positions_act(pid):
    con = positions.connect()
    try:
        positions.act(con, pid, request.get_json(silent=True) or {})
    except (ValueError, KeyError) as e:
        con.close()
        return jsonify({"error": str(e)}), 400
    con.close()
    return jsonify({"ok": True})


@app.post("/api/positions/refresh")
def api_positions_refresh():
    con = positions.connect()
    syms = [r[0] for r in con.execute("SELECT DISTINCT symbol FROM positions WHERE status='open'")]
    got = update_prices(con, syms + [BENCHMARK]) if syms else []
    con.close()
    return jsonify({"updated": got})


if __name__ == "__main__":
    print("PatternScope running at http://127.0.0.1:5050")
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5050)), debug=False, threaded=True)
