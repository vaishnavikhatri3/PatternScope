/* Strategy 1 (IPO Launchpad) and Strategy 2 (Safe Harvest) tabs: rules in easy words, today's plan, the account test. */
let STRAT = null;
const STRAT_TAB = {s1: "s1", s2: "s2", s3: "s3"};
const fmtD = d => d ? new Date(d + "T00:00").toLocaleDateString("en-IN", {day: "numeric", month: "short", year: "numeric"}) : "–";
const p0 = v => v == null ? "–" : `${Math.round(v * 100)}%`;

const _show0 = show;
show = function (view) {
  _show0(view);
  if (STRAT_TAB[view]) loadStrategies(view);
};

async function loadStrategies(key, refresh) {
  const box = $(`#view-${key}`);
  if (!STRAT || refresh) {
    box.innerHTML = `<div class="empty">Loading the strategy and checking today's new IPOs…</div>`;
    try { STRAT = await api(`/api/strategies?capital=${SET.capital}${refresh ? "&refresh=1" : ""}`); }
    catch (e) { box.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
  }
  if (STRAT.error) {
    box.innerHTML = `<div class="empty">${esc(STRAT.error)}. Run: <code>python -m scanner.strategies</code></div>`; return;
  }
  renderStrategy(key);
}

/* ---------- the texts (easy words) ---------- */
const STRAT_TEXT = {
  s1: {
    tag: "Catch the first big run of a new IPO",
    who: "For you if you can sit through small losses to catch a few big winners.",
    honest: s => `Fewer than half the trades win (${p0(s.win_rate)}). It still made money because an average win
      (<b class="pos">${pct(s.avg_win)}</b>) is more than twice an average loss (<b class="neg">${pct(s.avg_loss)}</b>).
      Expect losing streaks: the worst was <b>${s.longest_losing_streak} losses in a row</b>. Stick to the rules through them.`,
    profit: r => `Sell <b>half</b> at <b>+${Math.round(r.t1 * 100)}%</b>. Move the stop on the other half up to your buy price, so the trade can no longer lose.
      Keep the other half while the stock closes above its <b>${r.trail_ma}-day average</b>. Sell it on the first close below.`,
  },
  s2: {
    tag: "Same stocks, stricter filters, quick profit booking",
    who: "For you if losing trades upset you and you want most trades to end green.",
    honest: s => `You asked for 90%. No honest strategy wins 90% of the time: sites that claim it are hiding losses or hindsight.
      This one ended in profit in <b>${p0(s.win_rate)} of ${s.trades} trades</b>. It also won <b>${p0(STRAT.strategies.s2.split["2022–2024 (unseen)"]?.win_rate)}</b>
      on 2022–2024 data the rules were never tuned on. Losses are capped at 8% of one trade and 0.5% of your account.
      The price of safety: profits are small (avg win <b class="pos">${pct(s.avg_win)}</b>), so the account grows slowly.`,
    profit: r => `Sell <b>half</b> at just <b>+${Math.round(r.t1 * 100)}%</b>. This is what makes most trades end in profit.
      Then move the stop on the other half up to your buy price. Sell the other half at <b>+${Math.round(r.t2 * 100)}%</b>,
      or on the first close below the <b>${r.trail_ma}-day average</b>.`,
  },
  s3: {
    tag: "Strategy 1 with two extra checks: fewer, better trades",
    who: "For you if you like Strategy 1 but want to skip the trades most likely to fail.",
    honest: s => `Picked from about 40 variations tested on the same data, so real results will likely be a little lower than shown.
      Why it is still believable: both extra checks are simple common sense (don't buy new IPOs in a falling market, don't buy a broken IPO),
      and it improved the 2022–2024 years and the 2025–2026 years alike. It wins ${p0(s.win_rate)} of trades, average win
      <b class="pos">${pct(s.avg_win)}</b> vs average loss <b class="neg">${pct(s.avg_loss)}</b>. It trades less often than Strategy 1,
      so weeks with no signal are normal.`,
    profit: r => `Same as Strategy 1: sell <b>half</b> at <b>+${Math.round(r.t1 * 100)}%</b> and move the stop on the rest up to your buy price.
      Keep the other half while the stock closes above its <b>${r.trail_ma}-day average</b>. Sell it on the first close below.`,
  },
};
const STRAT_ORDER = ["s1", "s2", "s3"];
const MKT = {up: "Nifty above its 50-day average (market rising)", not_down: "Nifty not in a downtrend (skip only when it is below both its 50- and 200-day averages)"};
const FILT = k => k.startsWith("closed more") ? "Chasing: it had already run too far above the buy point" :
  k.startsWith("liquidity") ? "Too little trading (hard to buy and sell)" :
  k.startsWith("Nifty") ? "Market was weak that day" : k.startsWith("risk") ? "Manipulation risk too high" :
  k.startsWith("breakout volume") ? "Breakout on low volume" : k.startsWith("90-day") ? "90-day anchor unlock too close" : k;

/* ---------- page ---------- */
function renderStrategy(key) {
  const box = $(`#view-${key}`);
  const S = STRAT.strategies[key], r = S.rules, st = S.stats, T = STRAT_TEXT[key];
  const other = STRAT_ORDER[(STRAT_ORDER.indexOf(key) + 1) % STRAT_ORDER.length];
  const unseen = S.split["2022–2024 (unseen)"], design = S.split["2025–2026 (design)"];
  const m = STRAT.market || {};
  const mktOk = r.market === "up" ? ["Uptrend", "Recovering"].includes(m.status) : m.status !== "Downtrend";

  box.innerHTML = `
  <div class="shero ${key}">
    <div><div class="skicker">${esc(r.short)}</div><h1>${esc(r.name)}</h1><div class="stag">${esc(T.tag)}</div>
      <p>${esc(r.idea)}</p><p class="muted">${esc(T.who)}</p></div>
    <div class="sside">
      <div class="smkt ${mktOk ? "ok" : "bad"}">${mktOk ? "✔" : "✖"} Market filter today: <b>${esc(m.status || "–")}</b><br>
        <small>${mktOk ? "New trades are allowed." : "No new trades until the market turns up."}</small></div>
      <button class="primary" id="${key}Switch">See ${esc(STRAT.strategies[other].rules.short)} →</button>
    </div>
  </div>

  <div class="cards scards">
    ${stTile(st.trades, "trades tested (2022 – 2026)")}
    ${stTile(p0(st.win_rate), "trades ended in profit", st.win_rate >= 0.6 ? "pos" : "")}
    ${stTile(pct(st.avg_return, 2), "average per trade, after costs", cls(st.avg_return))}
    ${stTile(`${rs(STRAT.start)} → ${rs(st.final_equity)}`, `account test (${pct(st.total_return)})`, cls(st.total_return))}
    ${stTile(pct(st.max_drawdown), "worst fall from a peak", "neg")}
    ${stTile(st.longest_losing_streak, "longest losing streak")}
    ${stTile(`${st.avg_days.toFixed(0)} days`, "average holding time")}
  </div>
  <div class="explain shonest"><b>Honest note.</b> ${T.honest(st)}</div>

  <h3 class="sect">Today's plan <small class="muted">real NSE IPOs listed in the last 75 days, checked against every rule</small></h3>
  <div class="toolbar">
    <label class="chk">Capital ₹ <input id="${key}Cap" type="number" min="1000" step="1000" value="${SET.capital}" style="width:120px"></label>
    <span class="meta">Sizes use ${r.risk_pct}% risk per trade and at most ${r.max_position_pct}% of capital in one stock.</span>
    <div class="spacer"></div>
    <button id="${key}Refresh">Check again</button>
  </div>
  ${planHtml(S.today || [], r, key)}

  <h3 class="sect">Step by step: the rules</h3>
  <div class="steps">
    ${stStep(1, "Which stocks", `Only <b>real NSE IPOs</b>: companies that came to the market through an IPO, not demergers, re-listings or transfers. The backtest found this
      is where the edge is: the same setups on other new listings made ~0%.`)}
    ${stStep(2, "When to buy", `The day the stock <b>closes above its listing-day high</b> (in its first 10 trading days)
      or above its <b>first-week high</b> (highest of its first 3 days, within 40 trading days of listing).
      Buy at that close, but only if the close is not more than <b>${Math.round(r.max_above_pivot * 100)}%</b> above the buy point. Otherwise it's chasing: skip it.`)}
    ${stStep(3, "Checks before buying", `<ul>
      <li>Traded at least <b>₹${r.min_liquidity_cr} Cr a day</b> (easy to get in and out)</li>
      <li>Manipulation risk: <b>${r.risk_levels.join(" or ")}</b></li>
      <li>${esc(MKT[r.market])}</li>
      ${r.above_ipo ? "<li>The stock is <b>above its IPO price</b> (a stock below it is a broken IPO: buyers from the IPO are losing and sell on every rise)</li>" : ""}
      ${r.need_volume ? "<li>Breakout volume at least 1.4× normal</li>" : ""}
      <li>No 90-day anchor unlock in the next <b>${r.unlock_skip_days} days</b> (the backtest showed these stocks fall −2.6% vs Nifty around it)</li>
      <li>Skip a loss-making company with high debt${key === "s2" ? ", or any loss-making company" : ""}</li></ul>`)}
    ${stStep(4, "How much to buy", `Put the stop first, then size the trade so that hitting the stop costs only
      <b>${r.risk_pct}% of your account</b>. Never more than <b>${r.max_position_pct}%</b> of the account in one stock,
      and at most <b>${r.max_positions} trades</b> open at once.
      <div class="calcex">Example with ₹1,00,000: risk = ₹${num(1000 * r.risk_pct, 0)}. Buy at ₹100, stop ₹${100 - Math.round(r.stop_max * 100)}
      → loss per share ₹${Math.round(r.stop_max * 100)} → ${Math.floor(Math.min(1000 * r.risk_pct / (Math.round(r.stop_max * 100)), 1000 * r.max_position_pct / 100))} shares.</div>`)}
    ${stStep(5, "Stop loss", `Below the setup's low, but never more than <b>${Math.round(r.stop_max * 100)}%</b> below your buy price.
      If the price closes below it, sell everything. No hoping, no averaging down.`)}
    ${stStep(6, "Taking profit", T.profit(r))}
    ${stStep(7, "When to give up", `<ul>
      <li>After <b>${r.time_stop_days} days</b>, if it is not up at least ${Math.round(r.time_stop_gain * 100)}% → sell (money is better used elsewhere)</li>
      <li>Just before the 90-day anchor unlock, if it is up less than ${Math.round(r.unlock_exit_gain * 100)}% → sell</li>
      <li>After <b>${r.max_hold} days</b> at the latest → sell</li></ul>`)}
  </div>
  ${exampleHtml(S, r)}

  <h3 class="sect">The account test: ₹1,00,000 run through these rules, day by day</h3>
  <div class="explain">Every signal from 2022 to today was traded exactly as the rules say, with 0.3% costs per round trip
    and only facts known on that day (no hindsight). ${S.passed} of ${STRAT.candidates} signals passed the checks.
    ${S.skipped_full ? `${S.skipped_full} more were skipped because ${r.max_positions} trades were already open.` : ""}</div>
  <div class="eqwrap" id="${key}Eq"></div>
  <div class="sgrid">
    <div>
      <h4>Year by year</h4>
      <div class="tablewrap"><table class="ytable"><thead><tr><th>Period</th><th class="num">Trades</th><th class="num">Ended in profit</th>
        <th class="num">Avg per trade</th><th class="num">Profit</th></tr></thead><tbody>
        ${Object.entries(S.split).map(([k, v]) => `<tr class="${k.includes("unseen") ? "unseen" : k.includes("design") ? "design" : ""}">
          <td>${esc(k)}</td><td class="num">${v.trades}</td><td class="num">${p0(v.win_rate)}</td>
          <td class="num ${cls(v.avg_return)}">${pct(v.avg_return, 2)}</td><td class="num ${cls(v.pnl)}">${rs(v.pnl)}</td></tr>`).join("")}
      </tbody></table></div>
      <p class="muted small">${key === "s3" ? `The two extra checks were chosen by testing about 40 ideas on all years, so there is no fully unseen period.
        Both periods stayed strong: ${pct(unseen?.avg_return, 2)} per trade in 2022–2024 and ${pct(design?.avg_return, 2)} in 2025–2026.`
        : key === "s2" ? `The rules were tuned on <b>2025–2026 only</b>. 2022–2024 was kept aside and checked once at the end:
        ${p0(unseen?.win_rate)} won there vs ${p0(design?.win_rate)} in the tuning years. It held up, so the result is not just curve-fitting.`
        : `The rules were built from the backtest of 2025–2026 IPOs. 2022–2024 is the unseen check: ${p0(unseen?.win_rate)} won, avg ${pct(unseen?.avg_return, 2)}.`}</p>
    </div>
    <div>
      <h4>Why signals were skipped</h4>
      ${filterHtml(S)}
    </div>
  </div>

  <h3 class="sect">Trades still open in the test <small class="muted">(paper trades, marked at today's close)</small></h3>
  ${openHtml(S.open)}

  <h3 class="sect">Every trade <small class="muted">(newest first)</small></h3>
  ${tradesHtml(S.trades, key)}

  <h3 class="sect">Which strategy?</h3>
  ${compareHtml()}
  <div class="toolbar" style="margin-top:12px"><span class="meta">Test run ${esc(STRAT.run_at)}. Re-run after downloading new prices.</span>
    <div class="spacer"></div><button id="${key}Retest">Re-test all strategies</button></div>
  <pre class="joblog hidden" id="${key}Log"></pre>`;

  drawEquity($(`#${key}Eq`), S.equity, STRAT.start);
  $(`#${key}Switch`).onclick = () => show(other);
  $(`#${key}Refresh`).onclick = () => loadStrategies(key, true);
  $(`#${key}Cap`).onchange = e => { SET.capital = Math.max(1000, +e.target.value || 100000); saveSet(); loadStrategies(key, true); };
  $$(`#view-${key} [data-chart]`).forEach(b => b.onclick = () => openStock(b.dataset.chart, b.dataset.d || undefined));
  $$(`#view-${key} [data-buy]`).forEach(b => b.onclick = () => {
    const x = (S.today || [])[+b.dataset.buy];
    openBuy({symbol: x.symbol, entry: x.entry, qty: x.qty, stop: x.stop, t1: x.t1, t2: x.t2 ?? (x.t1 * 1.1).toFixed(2),
             pattern: x.setup, notes: `${r.short} · ${r.name}`});
  });
  const more = $(`#${key}More`);
  if (more) more.onclick = () => { $$(`#view-${key} tr.xtra`).forEach(t => t.classList.remove("xtra")); more.remove(); };
  $(`#${key}Retest`).onclick = async () => {
    try { await post("/api/run", {job: "strategies"}); } catch (e) { alert(e.message); return; }
    const log = $(`#${key}Log`); log.classList.remove("hidden");
    const tick = async () => {
      const s = await api("/api/status"); log.textContent = s.log.join("\n"); log.scrollTop = 1e9;
      if (s.running) return setTimeout(tick, 1500);
      STRAT = null; loadStrategies(key);
    };
    tick();
  };
}

const stTile = (v, l, c = "") => `<div class="card stile"><div class="n ${c}">${v}</div><div class="l">${l}</div></div>`;
const stStep = (n, h, body) => `<div class="step"><div class="sn">${n}</div><div><b>${h}</b><div class="sb">${body}</div></div></div>`;

function planHtml(rows, r, key) {
  const act = rows.filter(x => x.action !== "SKIP"), skip = rows.filter(x => x.action === "SKIP");
  const head = `<tr><th>Do</th><th>Stock</th><th>Setup</th><th class="num">Close</th><th class="num">Buy zone</th><th class="num">Stop</th>
    <th class="num">Target 1 <small>(sell half)</small></th><th class="num">Target 2</th><th class="num">Qty</th><th class="num">Invest</th><th class="num">Max loss</th><th></th></tr>`;
  const line = x => {
    const i = rows.indexOf(x);
    const label = {BUY: "BUY today", ALERT: "ALERT", SKIP: "SKIP"}[x.action];
    const note = x.action === "BUY" ? "Closed above the buy point: all checks passed."
      : x.action === "ALERT" ? `Buy only if it closes between ₹${num(x.pivot)} and ₹${num(x.buy_below)}.`
      : x.reasons.map(esc).join(" · ");
    return `<tr class="pl ${x.action}"><td><span class="sact ${x.action}">${label}</span></td>
      <td><a href="#" data-chart="${esc(x.symbol)}" data-d="${esc(x.listing_date || "")}"><b>${esc(x.symbol)}</b></a>
        <div class="muted small">${esc(x.name)} · listed ${fmtD(x.listing_date)}</div></td>
      <td>${esc(x.setup)}${x.also.length ? `<div class="muted small">+ ${x.also.map(esc).join(", ")}</div>` : ""}
        <div class="muted small">${esc(STATUS[x.status] || x.status)}</div></td>
      <td class="num">${num(x.close)}</td><td class="num">${num(x.pivot)} – ${num(x.buy_below)}</td>
      <td class="num neg">${num(x.stop)}</td><td class="num pos">${num(x.t1)}</td><td class="num pos">${x.t2 ? num(x.t2) : "trail"}</td>
      <td class="num">${x.qty}</td><td class="num">${rs(x.invest)}</td><td class="num neg">${rs(x.max_loss)}</td>
      <td>${x.action !== "SKIP" ? `<button class="sm" data-buy="${i}">I bought this</button>` : ""}</td></tr>
      <tr class="plnote ${x.action}"><td></td><td colspan="11">${note}${x.next_unlock_label ? ` <span class="muted">· next unlock: ${esc(x.next_unlock_label)} on ${fmtD(x.next_unlock)} (${x.next_unlock_days} days)</span>` : ""}</td></tr>`;
  };
  const nb = act.filter(x => x.action === "BUY").length, na = act.length - nb;
  return `<div class="splansum"><span class="sact BUY">${nb} BUY</span> <span class="sact ALERT">${na} ALERT</span> <span class="sact SKIP">${skip.length} SKIP</span>
      <span class="muted">BUY = all rules passed today · ALERT = set a price alert at the buy point · SKIP = a rule says no</span></div>
    ${act.length ? `<div class="tablewrap full"><table class="plan"><thead>${head}</thead><tbody>${act.map(line).join("")}</tbody></table></div>`
      : `<div class="empty small">No setup passes the ${esc(r.short)} rules today. That's normal: good signals come in bursts when new IPOs list. Doing nothing is a position.</div>`}
    ${skip.length ? `<details class="drop"><summary>Skipped today (${skip.length}) and why</summary><div class="tablewrap"><table class="plan"><thead>${head}</thead>
      <tbody>${skip.map(line).join("")}</tbody></table></div></details>` : ""}`;
}

function exampleHtml(S, r) {
  const win = S.trades.find(t => t.half && t.ret > 0.03), loss = S.trades.find(t => t.why && t.why.startsWith("stop") && !t.half);
  const story = (t, good) => t ? `<div class="sex ${good ? "good" : "bad"}"><b>${good ? "A winner" : "A loser (the rules working too)"}: ${esc(t.symbol)}</b>
    <ol><li>${fmtD(t.date)}: closed above its ${esc(t.label.toLowerCase())} → bought ${t.qty} shares at ₹${num(t.entry)}</li>
    <li>Stop at ₹${num(t.stop0)} (${pct(t.stop0 / t.entry - 1)})</li>
    ${t.half ? `<li>Hit +${Math.round(r.t1 * 100)}% → sold half; stop on the rest moved to ₹${num(t.entry)}</li>` : ""}
    <li>${fmtD(t.exit_date)}: sold ${t.half ? "the rest" : "everything"} at ₹${num(t.exit_px)} (${esc(t.why)})</li>
    <li>Result: <b class="${cls(t.ret)}">${pct(t.ret)}</b> (${rs(t.pnl)}) in ${t.days} days</li></ol></div>` : "";
  return win || loss ? `<div class="sexamples">${story(win, true)}${story(loss, false)}</div>` : "";
}

function filterHtml(S) {
  const e = Object.entries(S.filtered_out).sort((a, b) => b[1] - a[1]);
  const mx = Math.max(1, ...e.map(x => x[1]));
  return `<div class="fbars">${e.map(([k, v]) => `<div class="fb"><div class="fl">${esc(FILT(k))}</div>
      <div class="ft"><i style="width:${v / mx * 100}%"></i></div><div class="fn">${v}</div></div>`).join("")}</div>
    <p class="muted small">A signal can fail more than one check. ${S.passed} of ${STRAT.candidates} passed all of them.</p>`;
}

function openHtml(rows) {
  if (!rows.length) return `<div class="empty small">None open right now.</div>`;
  return `<div class="tablewrap"><table><thead><tr><th>Stock</th><th>Bought</th><th class="num">Buy</th><th class="num">Now</th>
    <th class="num">Gain</th><th class="num">Stop now</th><th>Half sold?</th><th class="num">Days</th><th class="num">Open profit</th></tr></thead><tbody>
    ${rows.map(t => `<tr><td><a href="#" data-chart="${esc(t.symbol)}" data-d="${esc(t.date)}"><b>${esc(t.symbol)}</b></a>
      <div class="muted small">${esc(t.label)}</div></td><td>${fmtD(t.date)}</td><td class="num">${num(t.entry)}</td><td class="num">${num(t.last_px)}</td>
      <td class="num ${cls(t.unreal)}">${pct(t.unreal)}</td><td class="num">${num(t.stop)}</td><td>${t.half ? "✔ yes, the rest can't lose" : "not yet"}</td>
      <td class="num">${t.days}</td><td class="num ${cls(t.pnl_open)}">${rs(t.pnl_open)}</td></tr>`).join("")}</tbody></table></div>`;
}

function tradesHtml(rows, key) {
  const N = 15;
  return `<div class="tablewrap"><table><thead><tr><th>Stock</th><th>Setup</th><th>Bought</th><th class="num">Buy</th><th>Sold</th>
    <th class="num">Sell</th><th>Why sold</th><th class="num">Days</th><th class="num">Return</th><th class="num">Profit</th></tr></thead><tbody>
    ${rows.map((t, i) => `<tr class="${i >= N ? "xtra" : ""}"><td><a href="#" data-chart="${esc(t.symbol)}" data-d="${esc(t.date)}"><b>${esc(t.symbol)}</b></a></td>
      <td>${esc(t.label)}</td><td>${fmtD(t.date)}</td><td class="num">${num(t.entry)}</td><td>${fmtD(t.exit_date)}</td>
      <td class="num">${num(t.exit_px)}</td><td>${t.half ? "half at T1, then " : ""}${esc(t.why)}</td><td class="num">${t.days}</td>
      <td class="num ${cls(t.ret)}">${pct(t.ret)}</td><td class="num ${cls(t.pnl)}">${rs(t.pnl)}</td></tr>`).join("")}
    </tbody></table></div>${rows.length > N ? `<button id="${key}More" class="sm" style="margin-top:8px">Show all ${rows.length} trades</button>` : ""}`;
}

function compareHtml() {
  const L = STRAT_ORDER.map(k => STRAT.strategies[k]).filter(Boolean);
  const feel = {s1: "bumpy, big winners", s2: "calm, small steady wins", s3: "fewer trades, best average"};
  const row = (l, f) => `<tr><td>${l}</td>${L.map(s => `<td class="num">${f(s)}</td>`).join("")}</tr>`;
  return `<div class="tablewrap"><table class="cmp"><thead><tr><th></th>${L.map(s => `<th class="num">${esc(s.rules.short)}<br><small>${esc(s.rules.name)}</small></th>`).join("")}</tr></thead><tbody>
    ${row("Trades tested", s => s.stats.trades)}
    ${row("Trades ending in profit", s => p0(s.stats.win_rate))}
    ${row("Average per trade", s => `<span class="${cls(s.stats.avg_return)}">${pct(s.stats.avg_return, 2)}</span>`)}
    ${row("Average win / average loss", s => `<span class="pos">${pct(s.stats.avg_win)}</span> / <span class="neg">${pct(s.stats.avg_loss)}</span>`)}
    ${row("₹1,00,000 became", s => `<b>${rs(s.stats.final_equity)}</b>`)}
    ${row("Worst fall from a peak", s => pct(s.stats.max_drawdown))}
    ${row("Longest losing streak", s => s.stats.longest_losing_streak)}
    ${row("Average holding time", s => `${s.stats.avg_days.toFixed(0)} days`)}
    ${row("Risk per trade", s => `${s.rules.risk_pct}% of account`)}
    ${row("Feels like", s => feel[s.rules.key] || "")}
    </tbody></table></div>
    <p class="muted small">All three trade the same kind of stock, so on some days they give the same signal. Pick one and follow it fully, rather than mixing the rules.
    Paper-trade (use “I bought this” with no real money) for a few weeks before using real money.</p>`;
}

/* ---------- equity curve: one series, crosshair + tooltip ---------- */
function drawEquity(box, pts, start) {
  if (!pts.length) { box.innerHTML = ""; return; }
  const W = Math.max(320, box.clientWidth || 900), H = 240, L = 64, R = 16, T = 14, B = 28;
  const v = pts.map(p => p[1]), lo = Math.min(start, ...v) * 0.98, hi = Math.max(...v) * 1.02;
  const t0 = +new Date(pts[0][0]), t1 = +new Date(pts[pts.length - 1][0]);
  const x = d => L + (W - L - R) * ((+new Date(d)) - t0) / Math.max(1, t1 - t0);
  const y = e => T + (H - T - B) * (1 - (e - lo) / (hi - lo));
  const path = pts.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
  const step = (hi - lo) / 4, grid = [0, 1, 2, 3, 4].map(i => lo + step * i);
  const years = [...new Set(pts.map(p => p[0].slice(0, 4)))];
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img" aria-label="Account value over time">
    ${grid.map(g => `<line x1="${L}" x2="${W - R}" y1="${y(g)}" y2="${y(g)}" class="eqgrid"/><text x="${L - 8}" y="${y(g) + 4}" class="eqax" text-anchor="end">${rs(g)}</text>`).join("")}
    <line x1="${L}" x2="${W - R}" y1="${y(start)}" y2="${y(start)}" class="eqbase"/>
    <text x="${W - R}" y="${y(start) - 5}" class="eqax" text-anchor="end">start ${rs(start)}</text>
    ${years.map(yr => { const d = `${yr}-01-01`; const xx = Math.max(L, x(d)); return xx > W - R - 34 ? "" : `<text x="${xx}" y="${H - 8}" class="eqax">${yr}</text>`; }).join("")}
    <path d="${path} L${x(pts[pts.length - 1][0])},${y(lo)} L${L},${y(lo)} Z" class="eqarea"/>
    <path d="${path}" class="eqline"/>
    <line class="eqx hidden" y1="${T}" y2="${H - B}"/><circle class="eqdot hidden" r="4"/>
    <rect x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="transparent" class="eqhit"/>
  </svg><div class="eqtip hidden"></div>`;
  const svg = $("svg", box), tip = $(".eqtip", box), cx = $(".eqx", svg), dot = $(".eqdot", svg);
  const xs = pts.map(p => x(p[0]));
  $(".eqhit", svg).onmousemove = e => {
    const r = svg.getBoundingClientRect(), mx = (e.clientX - r.left) * W / r.width;
    let i = xs.findIndex(v => v >= mx); if (i < 0) i = xs.length - 1;
    const p = pts[i];
    [cx, dot, tip].forEach(n => n.classList.remove("hidden"));
    cx.setAttribute("x1", xs[i]); cx.setAttribute("x2", xs[i]);
    dot.setAttribute("cx", xs[i]); dot.setAttribute("cy", y(p[1]));
    tip.innerHTML = `${fmtD(p[0])}<br><b>${rs(p[1])}</b> <span class="${cls(p[1] - start)}">${pct(p[1] / start - 1)}</span>`;
    const px = xs[i] * r.width / W;
    tip.style.left = `${Math.min(px + 12, r.width - 150)}px`; tip.style.top = `${y(p[1]) * r.height / H - 10}px`;
  };
  $(".eqhit", svg).onmouseleave = () => [cx, dot, tip].forEach(n => n.classList.add("hidden"));
}
