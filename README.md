# PatternScope

A chart-pattern scanner for **newly listed NSE stocks**. Every evening it finds:

| Pattern | What it is |
|---|---|
| **Cup & Handle** | Rounded U-shaped base, small dip (handle), breakout above the right rim |
| **IPO Base** | First sideways base after a new listing's early high |
| **VCP** | Pullbacks that get smaller and smaller before a breakout |
| **Bull Flag** | Sharp run-up, then a short, calm pause |

It also gives each stock a **manipulation-risk score** (NSE ASM/GSM lists, liquidity, volume spikes,
circuit-like days, run-ups, volatility) and **backtests** every past breakout so you can see what actually works.

## Entry and exit (trade plan)

Every setup gets a plan (`scanner/tradeplan.py`, numbers in `PLAN` in `config.py`):

| Step | Rule |
|---|---|
| Entry | A daily close above the pivot, volume ≥ 1.4× normal, price within 5% of the pivot (buy zone) |
| Stop | Below the pattern low, never more than 8% under the entry |
| Target 1 | +20%: sell half, move the stop to the entry price |
| Rest | Sell on the first close below the 20-day average, or at target 2 (pivot + pattern height) |
| Time stop | After 40 trading days, if up less than 5%, sell |
| Size | Risk 1% of capital per trade, at most 25% of capital in one stock |

Action badges: **Buy zone**, **Get ready** (within 5%), **Watch**, **Extended** (don't chase), **Failed**.
A market banner (Nifty 50 vs its 50/200-day averages) warns when breakouts tend to fail.

**My Trades** tab: record what you bought. Each day it shows **Hold / Book half / Exit now / Time stop**
with the reason, plus open and booked profit/loss. Trades are stored in the `positions` table.

## Run it

```
pip install -r requirements.txt
python -m scanner.run_scan          # first time: downloads ~630 stocks, about 2 minutes
python -m scanner.ipo               # IPO price, subscription, shareholding from NSE (~25 min first time, then monthly)
python -m scanner.backtest          # tests every past breakout
start.bat                           # or: python app.py, then open http://127.0.0.1:5050
```

After that the server updates itself every weekday at 3:50 pm IST (see *Automatic daily update*).
The **Run new scan** button still works for an extra scan.

Other scan options:

```
python -m scanner.run_scan --universe all                     # every NSE stock (slow)
python -m scanner.run_scan --universe list --symbols DIFFNKG,SEDEMAC
python -m scanner.run_scan --skip-download                    # re-analyse without downloading
python -m tests.test_patterns                                 # check the detectors
```

## Long-term vs Intraday mode

A toggle in the top bar. **Long-term · 1D** is the original daily view (all tested patterns, IPO facts,
decision check). **Intraday** shows 1m / 5m / 15m / 1H candles from Yahoo (a few minutes delayed) and scans
only Cup & Handle, VCP and Bull Flag, with percentage rules scaled by sqrt(bar minutes / 375).
`python -m scanner.intraday_bt` tests them on the 80 most liquid stocks: after costs 5m lost money,
15m was about break-even and 1H had a small edge (+0.26% per trade), far below the daily real-IPO setups.

## Online version (Render)

`render.yaml` describes the service (free plan, Singapore, Python 3.12.3, `TZ=Asia/Kolkata`).

* Build: `pip install -r requirements.txt && python -m tools.unpack_db`
* Start: `gunicorn app:app --workers 1 --threads 8 --timeout 180 --bind 0.0.0.0:$PORT`

The full local database (about 250 MB) is too big for GitHub, so a trimmed copy ships as gzip parts in
`data/dist/`: new listings, every NSE IPO since mid-2021, Nifty, the latest scan and backtest (about 12 MB).
Any other stock is downloaded the first time someone opens it. After a big local update run
`python -m tools.pack_db` and push `data/dist/`.

On the free plan the disk resets on every restart or redeploy (My Trades entries made on the live site are
lost then), and the service sleeps after 15 minutes without visitors. The automatic daily update
catches up as soon as it wakes.

## Automatic daily update

Prices are saved in the database, so an update downloads only the days since the last saved day (plus a week of
overlap to check). New stocks get their full 5 years once. If the overlap doesn't match the saved prices (a split or
bonus makes Yahoo rewrite the whole adjusted history), that stock's history is downloaded again.

Every weekday at **3:50 pm IST** the server refreshes new IPOs from NSE, downloads today's prices, runs the
scan and re-tests Strategy 1 and 2 by itself (`scanner/daily.py`). If the server was off or asleep then, the
update starts as soon as it is back. A banner on the Scanner tab shows it running, and the page reloads the
fresh data when it finishes. `PS_AUTO_UPDATE=0` turns it off; `python -m scanner.daily` runs it once by hand.

## Strategies 1, 2 and 3

Three tabs with complete rule sets for real NSE IPOs (listing-day / first-week-high breakouts), each with the rules
in plain words, today's plan (BUY / ALERT / SKIP with entry, stop, targets, quantity) and a day-by-day account test
from ₹1,00,000 with 0.3% costs and only point-in-time facts.

* **Strategy 1 · IPO Launchpad**: half at +20%, trail the rest on the 20-day average. 124 trades, 48% won, +4.1% per trade, account +100%, worst drawdown −12%.
* **Strategy 2 · Safe Harvest**: stricter filters, half at +5%, rest at +10%. 96 trades, 71% won (73% on unseen 2022–2024), +1.7% per trade, account +10.5%, worst drawdown −2.6%.

* **Strategy 3 · Launchpad Pro**: Strategy 1 only when the Nifty is above its 50-day average and the stock is above its IPO price, 1.25% risk. 87 trades, 55% won, +5.0% per trade, account +113%, worst drawdown −11.8%. Picked from ~40 variants (`python -m tools.research_s3 3`).

`python -m scanner.strategies` re-runs all three tests (or use “Re-test all strategies” in either tab).

## Folder map

```
config.py                  every threshold (cup depth, handle length, stop %, ...) in one place
scanner/universe.py        NSE stock list with listing dates + ASM/GSM surveillance lists
scanner/data.py            daily prices from Yahoo Finance, cached in data/patternscope.db
scanner/patterns/          one file per pattern detector
scanner/risk.py            manipulation-risk score
scanner/run_scan.py        runs everything and saves the results
scanner/backtest.py        simulates every past breakout (entry, stop, target) + IPO-fact groups + unlock study
scanner/ipo.py             NSE IPO list, subscription, anchor book, lock-in (unlock) calendar
scanner/company.py         company basics from Yahoo (sales, profit, P/E, debt), cached 7 days
scanner/edge.py            decision check: IPO + company facts -> High/Normal/Low/Wait/Avoid + size
scanner/patterns/early.py  listing-day high, first-week high, issue-price reclaim (early-listing setups)
scanner/intraday.py        1m / 5m / 15m / 1H candles + patterns with scaled rules (Intraday mode)
scanner/intraday_bt.py     intraday backtest (bar-by-bar, costs included)
scanner/strategies.py      Strategy 1 / Strategy 2: rules, account test, today's plan
scanner/daily.py           automatic daily update at 3:50 pm IST (with catch-up after sleep)
tools/pack_db.py           trimmed gzip copy of the database for GitHub / Render (unpack_db.py rebuilds it)
app.py                     Flask API + dashboard
static/                    dashboard (Scanner, Chart, My Trades, Backtest, Strategy 1, Strategy 2, Learn tabs)
```

## How the detectors avoid cheating

Every detector walks forward through time and only uses data available on that day.
A swing high counts only after 5 later bars confirm it. That is why the same code can be
used for the backtest without "seeing the future".

## Data sources

* Prices: Yahoo Finance (`SYMBOL.NS`), free, end-of-day, sometimes has gaps.
* Stock list + listing dates: `archives.nseindia.com/content/equities/EQUITY_L.csv`
* Surveillance: NSE `reportASM` / `reportGSM` (NSE sometimes blocks automated calls; the old list is kept).
* IPOs: NSE `api/public-past-issues` (issue price, dates), `api/ipo-detail` (subscription, issue size, anchor shares),
  `api/corporate-share-holdings-master` (promoter %). Fetched politely, about one stock every few seconds.
* Company: Yahoo Finance `Ticker.info` and income statements. Today's values only, so never used in the backtest.

## IPO facts and the decision check

* **IPO details dropdown** (under the chart): issue price, listing gain, subscription by category, anchor book,
  and the lock-in calendar. Unlock dates are counted from allotment (listing minus 2 working days):
  anchors 50% at 30 days and 50% at 90 days, pre-IPO holders and promoter shares above 20% at 6 months,
  promoter 20% at 18 months. They are approximate; the official dates are in the exchange's lock-in notice.
  The anchor share count is read from NSE's issue-size text, or estimated as 1.5x the QIB portion.
* **About the company dropdown**: what the company does, key ratios, sales/profit bars, promoter holding.
* **Decision check** (Trade plan box) and **Edge** column (Scanner): points for QIB demand, listing gain,
  price vs IPO price, unlocks, and (small weight, untested) company facts. Levels set the position size:
  High 100%, Normal 75%, Low 50%, Wait / Avoid 0. Weights are in `config.EDGE`.
* **Backtest tab**: new groups by QIB demand, listing gain, above/below issue price, unlock within 14 days,
  real IPO vs other new listing, the early-listing setups, and a study of price moves around every unlock.

## Ideas for next steps

1. Add promoter pledges, and read exact lock-in dates from the exchange notices.
2. Add a market-trend filter: skip breakouts when Nifty is below its 50-day average.
3. Daily alert (email or Telegram) for new breakouts on your watchlist.
4. SME stocks (`SME_EQUITY_L.csv`) as a separate universe.
5. Tune `config.py` using the Backtest tab, but check results on different time periods
   so you don't fit the rules to the past.

*Educational project. Not investment advice.*
