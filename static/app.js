/* PatternScope front end: scanner, chart with trade plan, my trades, backtest, learn. */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct = (v, d = 1) => v == null ? "–" : `${v >= 0 ? "+" : ""}${(v * 100).toFixed(d)}%`;
const cls = v => v == null ? "" : v >= 0 ? "pos" : "neg";
const num = (v, d = 2) => v == null ? "–" : Number(v).toLocaleString("en-IN", {maximumFractionDigits: d, minimumFractionDigits: d});
const rs = (v, d = 0) => v == null ? "–" : "₹" + num(v, d);
const today = () => new Date().toISOString().slice(0, 10);
const api = async (u, opt) => { const r = await fetch(u, opt); const j = await r.json(); if (!r.ok) throw new Error(j.error || r.statusText); return j; };
const post = (u, body) => api(u, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});

const STATUS = {breakout: "Breakout", near_pivot: "Near pivot", forming: "Forming", in_base: "In base", handle_building: "Handle building"};
const STATUS_RANK = {breakout: 4, near_pivot: 3, forming: 2, handle_building: 1, in_base: 1};
const ACTION_RANK = {BUY_ZONE: 5, GET_READY: 4, WATCH: 2, EXTENDED: 1, FAILED: 0};
const EDGE_RANK = {High: 4, Normal: 3, Low: 2, Wait: 1, Avoid: 0};
const watch = new Set(JSON.parse(localStorage.getItem("ps_watch") || "[]"));
const saveWatch = () => localStorage.setItem("ps_watch", JSON.stringify([...watch]));

/* ---------------- settings: capital & risk per trade ---------------- */
const SET = Object.assign({capital: 100000, risk: 1, maxPos: 25}, JSON.parse(localStorage.getItem("ps_settings") || "{}"));
const saveSet = () => localStorage.setItem("ps_settings", JSON.stringify(SET));
function size(entry, stop, capital = SET.capital, risk = SET.risk) {
  const perShare = entry - stop;
  if (!(perShare > 0)) return null;
  const riskAmt = capital * risk / 100;
  let qty = Math.floor(riskAmt / perShare);
  const capQty = Math.floor(capital * SET.maxPos / 100 / entry);
  const capped = qty > capQty;
  qty = Math.max(0, Math.min(qty, capQty));
  return {qty, invest: qty * entry, loss: qty * perShare, riskAmt, capped};
}

let SCAN = [], MARKET = null, sortKey = "action_rank", sortAsc = false;

/* ---------------- tabs ---------------- */
function show(view) {
  $$(".tab").forEach(b => b.classList.toggle("active", b.dataset.view === view));
  $$(".view").forEach(v => v.classList.toggle("active", v.id === `view-${view}`));
  if (view === "backtest") loadBacktest();
  if (view === "learn") renderLearn();
  if (view === "trades") loadTrades();
}
$$(".tab").forEach(b => b.onclick = () => show(b.dataset.view));

/* ---------------- scanner ---------------- */
function best(r) {
  return [...r.patterns].sort((a, b) =>
    ((ACTION_RANK[b.plan?.action] ?? -1) - (ACTION_RANK[a.plan?.action] ?? -1)) ||
    (STATUS_RANK[b.status] - STATUS_RANK[a.status]) || (b.score - a.score))[0];
}

async function loadScan() {
  const s = await api("/api/scan");
  MARKET = s.market;
  SCAN = (s.results || []).map(r => {
    const b = r.patterns.length ? best(r) : null;
    return {...r, best: b, score: b ? b.score : -1, plan: b?.plan,
      action_rank: b?.plan ? ACTION_RANK[b.plan.action] : -1,
      dist: b ? (b.pivot - r.trend.close) / b.pivot : null,
      close: r.trend.close, chg_1d: r.trend.chg_1d, chg_1m: r.trend.chg_1m,
      risk_n: r.risk.score, tv: r.traded_value_cr,
      edge_rank: b?.plan?.edge ? EDGE_RANK[b.plan.edge.level] * 100 + b.plan.edge.score : null};
  });
  $("#scanMeta").textContent = s.run_at
    ? `Last scan ${s.run_at} · ${s.n_stocks} Indian stocks · data up to ${SCAN[0]?.last_date ?? "–"}`
    : "No scan yet: click “Run new scan”.";
  renderMarket();
  renderCards();
  renderTable();
}

function renderMarket() {
  const m = MARKET;
  if (!m) { $("#marketBox").innerHTML = ""; return; }
  $("#marketBox").innerHTML = `<span class="mk ${m.ok ? "ok" : "bad"}">Market: ${esc(m.status)}</span>
    <span>Nifty 50 ${num(m.close)} ${m.chg_1m != null ? `(<span class="${cls(m.chg_1m)}">${pct(m.chg_1m)}</span> in a month)` : ""}</span>
    <span class="muted">${esc(m.message)}</span>`;
}

function renderCards() {
  const n = f => SCAN.filter(f).length;
  const has = (t, st) => r => r.patterns.some(p => (!t || p.type === t) && (!st || st.includes(p.status)));
  const act = a => r => r.patterns.some(p => p.plan?.action === a);
  const cards = [
    ["In buy zone now", n(act("BUY_ZONE")), {action: "BUY_ZONE"}],
    ["Get ready (within 5%)", n(act("GET_READY")), {action: "GET_READY"}],
    ["Breakouts (10 days)", n(has(null, ["breakout"])), {status: "breakout"}],
    ["Cup & Handle", n(has("cup_handle")), {pattern: "cup_handle"}],
    ["IPO Base", n(has("ipo_base")), {pattern: "ipo_base"}],
    ["VCP", n(has("vcp")), {pattern: "vcp"}],
    ["Bull Flag", n(has("flag")), {pattern: "flag"}],
    ["High manipulation risk", n(r => r.risk.level === "High"), {risk: "High", any: true}],
  ];
  $("#summaryCards").innerHTML = cards.map(([l, v], i) =>
    `<div class="card" data-i="${i}"><div class="n">${v}</div><div class="l">${l}</div></div>`).join("");
  $$("#summaryCards .card").forEach(c => c.onclick = () => {
    const f = cards[c.dataset.i][2];
    $("#fPattern").value = f.pattern || ""; $("#fStatus").value = f.status || "";
    $("#fAction").value = f.action || "";
    $("#fRisk").value = f.risk || ""; $("#fHasPattern").checked = !f.any;
    renderTable();
  });
}

function filtered() {
  const q = $("#fSearch").value.trim().toLowerCase();
  const pt = $("#fPattern").value, st = $("#fStatus").value, rk = $("#fRisk").value, ac = $("#fAction").value;
  const onlyPat = $("#fHasPattern").checked && pt !== "none", onlyW = $("#fWatch").checked;
  return SCAN.filter(r => {
    if (q && !(r.symbol.toLowerCase().includes(q) || r.name.toLowerCase().includes(q))) return false;
    if (onlyW && !watch.has(r.symbol)) return false;
    if (onlyPat && !r.patterns.length) return false;
    if (pt === "none" && r.patterns.length) return false;
    let pats = r.patterns;
    if (pt && pt !== "none") pats = pats.filter(p => p.type === pt);
    if (st === "forming") pats = pats.filter(p => ["forming", "in_base", "handle_building"].includes(p.status));
    else if (st) pats = pats.filter(p => p.status === st);
    if (ac) pats = pats.filter(p => p.plan?.action === ac);
    if ((pt && pt !== "none") || st || ac) { if (!pats.length) return false; }
    if (rk === "Low" && r.risk.level !== "Low") return false;
    if (rk === "Medium" && r.risk.level === "High") return false;
    if (rk === "High" && r.risk.level !== "High") return false;
    return true;
  });
}

function renderTable() {
  const rows = filtered();
  const key = {risk: "risk_n"}[sortKey] || sortKey;
  rows.sort((a, b) => {
    let x = a[key] ?? a.trend?.[key], y = b[key] ?? b.trend?.[key];
    if (x == null) return 1; if (y == null) return -1;
    const c = typeof x === "string" ? x.localeCompare(y) : x - y;
    return (sortAsc ? c : -c) || (b.score - a.score);
  });
  $$("#scanTable th").forEach(th => {
    th.classList.toggle("sorted", th.dataset.sort === sortKey);
    th.classList.toggle("asc", th.dataset.sort === sortKey && sortAsc);
  });
  $("#rowCount").textContent = `${rows.length} stocks`;
  $("#scanTable tbody").innerHTML = rows.map(r => `
    <tr data-s="${esc(r.symbol)}">
      <td class="starcell ${watch.has(r.symbol) ? "on" : ""}" data-star="${esc(r.symbol)}">★</td>
      <td><span class="sy">${esc(r.symbol)}</span><span class="nm">${esc(r.name)}</span></td>
      <td>${esc(r.listing_date || "–")}</td>
      <td class="num">${num(r.close)}</td>
      <td class="num ${cls(r.chg_1d)}">${pct(r.chg_1d)}</td>
      <td class="num ${cls(r.chg_1m)}">${pct(r.chg_1m)}</td>
      <td class="num">${r.rs ?? "–"}</td>
      <td>${r.patterns.map(p => `<span class="chip ${p.status}">${esc(p.label)} · ${STATUS[p.status] || p.status}</span>`).join("") || '<span class="muted">–</span>'}</td>
      <td>${r.plan ? `<span class="act ${r.plan.action}" title="${esc(r.plan.message)}">${esc(r.plan.action_label)}</span>` : '<span class="muted">–</span>'}</td>
      <td>${r.plan?.edge ? `<span class="lvl ${r.plan.edge.level}" title="${esc(r.plan.edge.message)}${r.ipo?.next_unlock_days != null ? `\nNext unlock in ${r.ipo.next_unlock_days} days` : ""}">${r.plan.edge.level}</span>` : '<span class="muted">–</span>'}</td>
      <td class="num">${r.best ? r.best.score : "–"}</td>
      <td class="num">${r.dist == null ? "–" : r.dist <= 0 ? '<span class="pos">above</span>' : pct(-r.dist)}</td>
      <td class="num"><span class="badge ${r.risk.level}" title="${esc(r.risk.reasons.join("\n"))}">${r.risk.level} ${r.risk.score}</span></td>
      <td class="num">₹${num(r.tv, 1)} Cr</td>
    </tr>`).join("");
}

$("#scanTable tbody").onclick = e => {
  const star = e.target.closest("[data-star]");
  if (star) {
    const s = star.dataset.star;
    watch.has(s) ? watch.delete(s) : watch.add(s); saveWatch(); renderTable(); return;
  }
  const tr = e.target.closest("tr[data-s]");
  if (tr) openStock(tr.dataset.s);
};
$$("#scanTable th[data-sort]").forEach(th => th.onclick = () => {
  if (sortKey === th.dataset.sort) sortAsc = !sortAsc; else { sortKey = th.dataset.sort; sortAsc = false; }
  renderTable();
});
["#fSearch", "#fPattern", "#fStatus", "#fAction", "#fRisk", "#fWatch", "#fHasPattern"].forEach(s => $(s).addEventListener("input", renderTable));

/* ---------------- jobs (scan / backtest) ---------------- */
async function runJob(body) {
  try { await post("/api/run", body); } catch (e) { alert(e.message); return; }
  $("#jobLog").classList.remove("hidden");
  $("#runScan").disabled = $("#runBacktest").disabled = true;
  const tick = async () => {
    const s = await api("/api/status");
    $("#jobLog").textContent = s.log.join("\n");
    $("#jobLog").scrollTop = 1e9;
    if (s.running) return setTimeout(tick, 1500);
    $("#runScan").disabled = $("#runBacktest").disabled = false;
    BT = null; loadScan();
  };
  tick();
}
$("#runScan").onclick = () => runJob({job: "scan", universe: $("#runUniverse").value});
$("#runBacktest").onclick = () => runJob({job: "backtest"});

/* ---------------- chart ---------------- */
let chart, candleS, volS, s50, s200, patS, priceLines = [], STOCK = null, SEL = null, LEVELS = [];

function initChart() {
  if (chart) return;
  const LC = LightweightCharts;
  chart = LC.createChart($("#chart"), {
    autoSize: true,
    layout: {background: {color: "#ffffff"}, textColor: "#374151", fontFamily: "Segoe UI, system-ui, sans-serif"},
    grid: {vertLines: {color: "#f1f3f5"}, horzLines: {color: "#f1f3f5"}},
    rightPriceScale: {borderColor: "#e5e7eb"},
    timeScale: {borderColor: "#e5e7eb"},
    crosshair: {mode: LC.CrosshairMode.Normal},
  });
  candleS = chart.addCandlestickSeries({upColor: "#16a34a", downColor: "#dc2626", borderVisible: false,
    wickUpColor: "#16a34a", wickDownColor: "#dc2626"});
  candleS.priceScale().applyOptions({scaleMargins: {top: 0.06, bottom: 0.24}});
  // stretch the price scale so the stop and target lines of the selected plan are always visible
  candleS.applyOptions({autoscaleInfoProvider: orig => {
    const r = orig();
    if (r && r.priceRange && LEVELS.length) {
      r.priceRange.minValue = Math.min(r.priceRange.minValue, ...LEVELS);
      r.priceRange.maxValue = Math.max(r.priceRange.maxValue, ...LEVELS);
    }
    return r;
  }});
  volS = chart.addHistogramSeries({priceFormat: {type: "volume"}, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false});
  volS.priceScale().applyOptions({scaleMargins: {top: 0.8, bottom: 0}});
  const line = color => chart.addLineSeries({color, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false});
  s50 = line("#2563eb"); s200 = line("#f59e0b");
  patS = chart.addLineSeries({color: "#7c3aed", lineWidth: 2, lineStyle: LC.LineStyle.Dashed,
    priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false});
}

async function openStock(sym, focusDate) {
  show("chart");
  $("#chartEmpty").classList.add("hidden");
  $("#chartBox").classList.remove("hidden");
  $("#cName").textContent = sym; $("#cSub").textContent = "Loading…";
  initChart();
  let d;
  try { d = await api(`/api/stock/${encodeURIComponent(sym)}`); }
  catch (e) { $("#cSub").textContent = e.message; return; }
  STOCK = d;
  const t = d.trend;
  $("#cName").textContent = `${d.symbol} · ${d.name}`;
  $("#cSub").innerHTML = `₹${num(t.close)} <span class="${cls(t.chg_1d)}">${pct(t.chg_1d)}</span> · listed ${esc(d.listing_date || "–")}
    · ${t.above_50 ? "above" : "below"} 50-day avg · ${t.sma200 == null ? "no 200-day avg yet" : (t.above_200 ? "above" : "below") + " 200-day avg"}
    · ${pct(t.from_high)} from 52-week high · liquidity ₹${num(d.traded_value_cr, 1)} Cr/day`;
  $("#cTV").href = `https://www.tradingview.com/chart/?symbol=NSE:${encodeURIComponent(d.symbol)}`;
  setStar();

  candleS.setData(d.candles.map(({volume, ...c}) => c));
  volS.setData(d.candles.map(c => ({time: c.time, value: c.volume, color: c.close >= c.open ? "#16a34a55" : "#dc262655"})));
  s50.setData(d.sma50); s200.setData(d.sma200);

  const cur = d.patterns.map((p, i) => ({...p, key: `c${i}`}));
  const hist = d.history.map((p, i) => ({...p, key: `h${i}`})).reverse();
  $("#cPatterns").innerHTML = cur.length ? cur.map(patternCard).join("") : '<p class="muted">No setup right now. That is normal: most stocks, most days, have none.</p>';
  $("#cHistory").innerHTML = hist.length ? hist.map(patternCard).join("") : '<p class="muted">No past breakouts.</p>';
  renderRisk(d);
  renderIpoPanels(d);
  const all = [...cur, ...hist];
  $$(".pcard").forEach(el => el.onclick = () => selectPattern(all.find(p => p.key === el.dataset.k)));
  const first = (focusDate && hist.find(p => p.breakout_date === focusDate)) || [...cur].sort((a, b) =>
    (ACTION_RANK[b.plan?.action] ?? -1) - (ACTION_RANK[a.plan?.action] ?? -1))[0] || hist[0];
  selectPattern(first);
}

function patternCard(p) {
  let res = "";
  if (p.result) {
    res = `<div class="lv">Simple rule: <b class="${cls(p.result.return)}">${pct(p.result.return)}</b> · ${esc(p.result.exit_reason)}</div>`;
    res += p.plan_result
      ? `<div class="lv">Full plan: <b class="${cls(p.plan_result.return)}">${pct(p.plan_result.return)}</b> · ${esc(p.plan_result.exit_reason)} on ${esc(p.plan_result.exit_date)}</div>`
      : `<div class="lv">Full plan: skipped (closed more than 5% above the pivot: too extended to buy)</div>`;
  }
  const act = p.plan ? `<span class="act ${p.plan.action}">${esc(p.plan.action_label)}</span>` : "";
  return `<div class="pcard" data-k="${p.key}">
    <div class="t"><span>${esc(p.label)} <span class="chip ${p.status}">${STATUS[p.status] || p.status}${p.breakout_date ? " " + p.breakout_date : ""}</span></span><span title="Quality score 0-100">${p.score}</span></div>
    ${act ? `<div style="margin-top:6px">${act}</div>` : ""}
    <div class="lv"><span>Pivot <b>₹${num(p.pivot)}</b></span><span>Pattern low <b>₹${num(p.stop)}</b></span></div>
    <ul>${p.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul>${res}</div>`;
}

function renderPlan(p) {
  const box = $("#cPlan");
  if (!p) {
    box.innerHTML = `<div class="plan"><span class="act WATCH">Nothing to do</span>
      <p class="msg">No active setup on this stock. A trade plan appears here when a pattern is forming or has just broken out.</p></div>`;
    return;
  }
  if (!p.plan) {            // a past breakout: show the levels it had and what happened
    const L = p.levels || {};
    box.innerHTML = `<div class="plan"><span class="act EXTENDED">Past breakout ${esc(p.breakout_date || "")}</span>
      <p class="msg">This is history, not a live setup. With the plan you would have bought near ₹${num(L.entry)}:</p>
      <div class="lvls"><div class="g">Buy<b>₹${num(L.entry)}</b></div><div class="r">Stop<b>₹${num(L.stop)}</b></div>
        <div class="c">Target 1 (sell half)<b>₹${num(L.t1)}</b></div><div class="c">Target 2<b>₹${num(L.t2)}</b></div></div>
      ${p.plan_result ? `<p class="msg">Result with the full plan: <b class="${cls(p.plan_result.return)}">${pct(p.plan_result.return)}</b>
        (${esc(p.plan_result.exit_reason)}, ${p.plan_result.days} days).</p>` : `<p class="msg">The plan would have skipped it: it closed more than 5% above the pivot.</p>`}</div>`;
    return;
  }
  const P = p.plan, S = size(P.entry, P.stop);
  const calcText = (cap, risk) => {
    const Z = size(P.entry, P.stop, cap, risk);
    return `With capital <b>${rs(cap)}</b> and ${risk}% risk (${rs(Z.riskAmt)}):<br>
      Buy <b>${Z.qty} shares</b> ≈ <b>${rs(Z.invest)}</b>${Z.capped ? ` (capped at ${SET.maxPos}% of capital)` : ""}.
      Max loss at the stop <b class="neg">${rs(Z.loss)}</b> · at target 1 <b class="pos">+${rs(Z.qty * (P.t1 - P.entry))}</b>
      · at target 2 <b class="pos">+${rs(Z.qty * (P.t2 - P.entry))}</b>`;
  };
  const calc = S ? `<div class="calc"><div class="calchead"><div id="calcTxt">${calcText(SET.capital, SET.risk)}</div>
        <button class="sm" id="calcChg" title="Try other numbers for this stock only">Change</button></div>
      <div class="calcbox hidden" id="calcBox">
        <label>Capital ₹ <input id="cCap" type="number" min="1000" step="1000" value="${SET.capital}"></label>
        <label>Risk % <input id="cRisk" type="number" min="0.1" max="10" step="0.25" value="${SET.risk}"></label>
        <button class="sm" id="cReset">Reset</button>
        <div class="muted small">Only for checking this stock. Your saved capital and risk stay the same.</div>
      </div>
      <a href="#" id="editSet">change my saved capital / risk (all stocks)</a></div>` : "";
  box.innerHTML = `<div class="plan ${P.action}">
    <span class="act ${P.action}">${esc(P.action_label)}</span> <span class="muted">${esc(p.label)}</span>
    <p class="msg">${esc(P.message)}</p>
    <div class="lvls">
      <div class="g">Buy zone<b>₹${num(P.zone_low)} – ${num(P.zone_high)}</b></div>
      <div class="r">Stop loss<b>₹${num(P.stop)} (${pct(P.stop_pct)})</b></div>
      <div class="c">Target 1: sell half<b>₹${num(P.t1)} (${P.intraday ? pct(P.t1 / P.entry - 1) : "+20%"})</b></div>
      <div class="c">Target 2: sell rest<b>₹${num(P.t2)} (${pct(P.t2_pct, 0)})</b></div>
      <div>Reward / risk<b>${P.rr == null ? "–" : P.rr.toFixed(1) + " : 1"}</b></div>
      <div>Breakout volume needed<b>${Number(P.need_volume).toLocaleString("en-IN")}+ shares</b></div>
    </div>
    ${P.warnings.length ? `<ul class="warns">${P.warnings.map(w => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}
    ${edgeHtml(P, S)}
    <b style="font-size:13px">When to exit</b>
    <ol>${P.exit_rules.map(r => `<li>${esc(r)}</li>`).join("")}</ol>
    ${calc}
    <div class="btnrow"><button class="primary" id="iBought">I bought this</button></div>
  </div>`;
  $("#iBought").onclick = () => openBuy({symbol: STOCK.symbol, entry: Math.max(STOCK.trend.close, P.zone_low).toFixed(2),
    stop: P.stop, t1: P.t1, t2: P.t2, pattern: p.label, qty: S?.qty});
  $("#editSet")?.addEventListener("click", e => { e.preventDefault(); show("trades"); $("#setCapital").focus(); });
  if (S) {
    const upd = () => {
      const cap = Math.max(0, +$("#cCap").value || 0), risk = Math.max(0, +$("#cRisk").value || 0);
      if (cap > 0 && risk > 0) $("#calcTxt").innerHTML = calcText(cap, risk);
    };
    $("#calcChg").onclick = () => { const h = $("#calcBox").classList.toggle("hidden"); $("#calcChg").textContent = h ? "Change" : "Close"; if (!h) $("#cCap").focus(); };
    $("#cCap").oninput = $("#cRisk").oninput = upd;
    $("#cReset").onclick = () => { $("#cCap").value = SET.capital; $("#cRisk").value = SET.risk; upd(); };
  }
}

function selectPattern(p) {
  $$(".pcard").forEach(el => el.classList.toggle("sel", p && el.dataset.k === p.key));
  SEL = p;
  renderPlan(p);
  priceLines.forEach(l => candleS.removePriceLine(l)); priceLines = [];
  const markers = [];
  (STOCK.history || []).forEach(h => markers.push(histMarker(h)));
  markers.push(...ipoMarkers());
  $("#legSel").innerHTML = p ? `Showing: <b>${esc(p.label)}</b> ${esc(STATUS[p.status] || p.status)}${p.breakout_date ? " " + esc(p.breakout_date) : ""}` : "";
  if (STOCK.ipo?.issue_price) priceLines.push(candleS.createPriceLine({price: STOCK.ipo.issue_price, color: "#6b7280",
    lineWidth: 1, lineStyle: 0, axisLabelVisible: true, title: "IPO price"}));
  if (!p) { LEVELS = []; patS.setData([]); candleS.setMarkers(dedupeMarkers(markers)); chart.timeScale().fitContent(); return; }
  const seen = new Set();
  const pts = p.points.filter(x => !seen.has(x.time) && seen.add(x.time))
    .sort((a, b) => a.time.localeCompare(b.time));
  patS.setData(pts.map(x => ({time: x.time, value: x.price})));
  pts.forEach(x => {
    if (x.label === "Breakout") return;
    const low = /bottom|low/i.test(x.label);
    markers.push({time: x.time, position: low ? "belowBar" : "aboveBar", color: "#7c3aed", shape: "circle", text: x.label});
  });
  candleS.setMarkers(dedupeMarkers(markers));
  const L = p.plan ? {stop: p.plan.stop, t1: p.plan.t1, t2: p.plan.t2} : (p.levels || {stop: p.stop});
  const pl = (price, color, title) => price && priceLines.push(candleS.createPriceLine({price, color, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title}));
  pl(p.pivot, "#16a34a", "buy");
  if (p.plan) pl(p.plan.zone_high, "#86efac", "buy zone top");
  pl(L.stop, "#dc2626", "stop");
  pl(L.t1, "#0891b2", "T1");
  pl(L.t2, "#0e7490", "T2");
  LEVELS = [p.pivot, L.stop, L.t1, L.t2].filter(v => v > 0);
  candleS.applyOptions({});            // re-run autoscale with the new levels
  const from = new Date(pts[0].time); from.setDate(from.getDate() - 45);
  const endT = p.plan_result ? new Date(p.plan_result.exit_date) : p.result ? new Date(p.result.exit_date) : new Date(STOCK.candles.at(-1).time);
  endT.setDate(endT.getDate() + 20);
  const lastT = STOCK.candles.at(-1).time;
  const toStr = d => d.toISOString().slice(0, 10);
  chart.timeScale().setVisibleRange({from: toStr(from) < STOCK.candles[0].time ? STOCK.candles[0].time : toStr(from),
    to: toStr(endT) > lastT ? lastT : toStr(endT)});
}

function dedupeMarkers(m) {
  m.sort((a, b) => (a.time > b.time ? 1 : a.time < b.time ? -1 : 0));
  return m.filter((x, i) => !(i && m[i - 1].time === x.time && m[i - 1].text === x.text));
}

function renderRisk(d) {
  const r = d.risk, c = {Low: "#16a34a", Medium: "#d97706", High: "#dc2626"}[r.level];
  const sv = d.surveillance.length
    ? d.surveillance.map(s => `<li><b>${esc(s.list)}</b> ${esc(s.stage)}: ${esc(s.description)}</li>`).join("") : "";
  $("#cRisk").innerHTML = `<div><span class="badge ${r.level}">${r.level} ${r.score}/100</span></div>
    <div class="riskbar"><i style="width:${r.score}%;background:${c}"></i></div>
    <ul class="reasons">${r.reasons.map(x => `<li>${esc(x)}</li>`).join("")}${sv}</ul>
    <p class="muted" style="font-size:12px">High risk does not mean fraud. It means the stock is easy to move with little money, so breakouts can be traps.</p>`;
}

function setStar() {
  const on = STOCK && watch.has(STOCK.symbol);
  $("#cStar").classList.toggle("on", on); $("#cStar").textContent = on ? "★ Watching" : "☆ Watch";
}
$("#cStar").onclick = () => { if (!STOCK) return; const s = STOCK.symbol; watch.has(s) ? watch.delete(s) : watch.add(s); saveWatch(); setStar(); renderTable(); };
$("#goto").onsubmit = e => { e.preventDefault(); const s = $("#gotoSym").value.trim().toUpperCase(); if (s) openStock(s); };

/* ---------------- record a trade (dialog) ---------------- */
const F = () => $("#buyForm").elements;
function openBuy(v = {}) {
  const f = F();
  ["symbol", "entry", "qty", "stop", "t1", "t2", "pattern", "notes"].forEach(k => f[k].value = v[k] ?? "");
  f.opened.value = today();
  f.symbol.readOnly = !!v.symbol;
  updBuyCalc();
  $("#buyDlg").showModal();
}
function updBuyCalc() {
  const f = F(), e = +f.entry.value, s = +f.stop.value, q = +f.qty.value;
  if (e > 0 && s > 0 && !f.t1.value) { f.t1.value = (e * 1.2).toFixed(2); }
  if (e > 0 && !f.stop.value) f.stop.value = (e * 0.92).toFixed(2);
  if (+f.t1.value > 0 && !f.t2.value) f.t2.value = (+f.t1.value * 1.1).toFixed(2);
  if (e > 0 && s > 0 && s < e) {
    const S = size(e, s);
    $("#buyCalc").innerHTML = `Invested <b>${rs(q * e)}</b> · loss if stopped <b class="neg">${rs(q * (e - s))}</b>
      (${(q * (e - s) / SET.capital * 100).toFixed(2)}% of capital) · suggested size for ${SET.risk}% risk: <b>${S?.qty ?? "–"} shares</b>`;
  } else $("#buyCalc").textContent = "Stop loss must be below the buy price.";
}
["entry", "qty", "stop"].forEach(k => F()[k].addEventListener("input", updBuyCalc));
$("#buyForm").addEventListener("submit", async e => {
  if (e.submitter?.value !== "ok") return;
  e.preventDefault();
  const f = F();
  const body = Object.fromEntries(["symbol", "opened", "entry", "qty", "stop", "t1", "t2", "pattern", "notes"].map(k => [k, f[k].value]));
  try { await post("/api/positions", body); }
  catch (err) { alert(err.message); return; }
  $("#buyDlg").close();
  show("trades");
});
$("#trAdd").onclick = () => openBuy();

/* ---------------- my trades ---------------- */
$("#setCapital").value = SET.capital; $("#setRisk").value = SET.risk;
$("#setCapital").onchange = e => { SET.capital = Math.max(1000, +e.target.value || 100000); saveSet(); loadTrades(); };
$("#setRisk").onchange = e => { SET.risk = Math.min(5, Math.max(0.25, +e.target.value || 1)); saveSet(); loadTrades(); };
$("#trRefresh").onclick = async () => {
  $("#trRefresh").disabled = true; $("#trRefresh").textContent = "Updating…";
  try { await post("/api/positions/refresh", {}); } catch (e) { alert(e.message); }
  $("#trRefresh").disabled = false; $("#trRefresh").textContent = "Refresh prices";
  loadTrades();
};

let TRADES = [];
async function loadTrades() {
  TRADES = (await api("/api/positions")).positions;
  const open = TRADES.filter(t => t.status === "open"), closed = TRADES.filter(t => t.status === "closed");
  const openPnl = open.reduce((a, t) => a + (t.pnl || 0), 0);
  const realised = closed.reduce((a, t) => a + (t.pnl || 0), 0);
  const invested = open.reduce((a, t) => a + t.entry * (t.qty - (t.partial_done ? t.partial_qty || 0 : 0)), 0);
  const wins = closed.filter(t => t.pnl > 0).length;
  const alerts = open.filter(t => t.signal && t.signal !== "HOLD").length;
  $("#trCards").innerHTML = [
    ["Need action today", alerts], ["Open trades", open.length],
    ["Money in open trades", rs(invested)], ["Open profit / loss", `<span class="${cls(openPnl)}">${rs(openPnl)}</span>`],
    ["Booked profit / loss", `<span class="${cls(realised)}">${rs(realised)}</span>`],
    ["Win rate (closed)", closed.length ? `${Math.round(wins / closed.length * 100)}%` : "–"],
  ].map(([l, v]) => `<div class="card"><div class="n">${v}</div><div class="l">${l}</div></div>`).join("");

  const order = {EXIT: 0, BOOK: 1, BOOK_HALF: 2, TIME_EXIT: 3, NO_DATA: 4, HOLD: 5};
  open.sort((a, b) => (order[a.signal] ?? 9) - (order[b.signal] ?? 9));
  $("#trOpen").innerHTML = open.length ? open.map(t => `
    <div class="tcard ${t.signal}" data-id="${t.id}">
      <div class="row">
        <h4>${esc(t.symbol)}</h4><span class="act ${t.signal}">${esc(t.signal_label)}</span>
        <span class="muted">${esc(t.pattern || "")} · bought ${esc(t.opened)} · ${t.days ?? 0} trading days</span>
      </div>
      <div class="row" style="margin-top:8px">
        <span class="k">Buy<b>₹${num(t.entry)} × ${t.qty}</b></span>
        <span class="k">Now<b>₹${num(t.close)}</b></span>
        <span class="k">Profit / loss<b class="${cls(t.pnl)}">${rs(t.pnl)} (${pct(t.pnl_pct)})</b></span>
        <span class="k">Stop<b class="neg">₹${num(t.stop)}</b></span>
        <span class="k">Target 1<b>₹${num(t.t1)}${t.partial_done ? " ✓" : ""}</b></span>
        <span class="k">Target 2<b>₹${num(t.t2)}</b></span>
        ${t.partial_done ? `<span class="k">Sold half<b>${t.partial_qty} @ ₹${num(t.partial_price)}</b></span>` : ""}
        <span class="k">Prices up to<b>${esc(t.last_date || "–")}</b></span>
      </div>
      <ul class="adv">${(t.advice || []).map(a => `<li>${esc(a)}</li>`).join("")}</ul>
      <div class="btns">
        ${t.partial_done ? "" : `<button data-a="partial">Booked half</button>`}
        <button data-a="close">Sold all</button>
        <button data-a="stop">Change stop</button>
        <button data-a="chart">Chart</button>
        <button data-a="delete">Delete</button>
      </div>
    </div>`).join("")
    : `<div class="empty">No open trades. Open a setup in the Chart tab and press “I bought this”, or use “+ Add a trade”.</div>`;

  $("#trClosed tbody").innerHTML = closed.length ? closed.map(t => `<tr>
    <td><b>${esc(t.symbol)}</b></td><td>${esc(t.opened)}</td><td class="num">${num(t.entry)}</td><td class="num">${t.qty}</td>
    <td>${esc(t.exit_date)}</td><td class="num">${num(t.exit_price)}</td>
    <td class="num ${cls(t.pnl)}"><b>${rs(t.pnl)}</b></td><td class="num ${cls(t.pnl_pct)}">${pct(t.pnl_pct)}</td>
    <td><button data-del="${t.id}">Delete</button></td></tr>`).join("")
    : `<tr><td colspan="9" class="muted">No closed trades yet.</td></tr>`;
}

$("#trOpen").onclick = async e => {
  const b = e.target.closest("button[data-a]"); if (!b) return;
  const id = b.closest(".tcard").dataset.id, t = TRADES.find(x => String(x.id) === id), a = b.dataset.a;
  try {
    if (a === "chart") return openStock(t.symbol);
    if (a === "partial") {
      const price = prompt(`At what price did you sell half (${Math.floor(t.qty / 2)} shares)?`, t.t1);
      if (!price) return;
      await post(`/api/positions/${id}`, {action: "partial", price, qty: Math.max(1, Math.floor(t.qty / 2))});
    } else if (a === "close") {
      const price = prompt("At what price did you sell?", t.close);
      if (!price) return;
      await post(`/api/positions/${id}`, {action: "close", price, date: today()});
    } else if (a === "stop") {
      const stop = prompt("New stop loss price (move it up only, never down):", t.stop);
      if (!stop) return;
      await post(`/api/positions/${id}`, {action: "stop", stop});
    } else if (a === "delete") {
      if (!confirm(`Delete the ${t.symbol} trade? This cannot be undone.`)) return;
      await post(`/api/positions/${id}`, {action: "delete"});
    }
  } catch (err) { alert(err.message); }
  loadTrades();
};
$("#trClosed").onclick = async e => {
  const b = e.target.closest("button[data-del]"); if (!b) return;
  if (!confirm("Delete this closed trade?")) return;
  await post(`/api/positions/${b.dataset.del}`, {action: "delete"}); loadTrades();
};

/* ---------------- backtest ---------------- */
let BT = null;
async function loadBacktest() {
  if (!BT) BT = await api("/api/backtest");
  if (!BT.summary || !BT.summary.plan_rules) {
    $("#btMeta").textContent = "No backtest yet: click “Run backtest” on the Scanner tab."; return;
  }
  const s = BT.summary, P = s.plan_rules;
  const nBase = BT.trades.filter(x => x.pattern === "cup_handle" || x.pattern === "ipo_base").length;
  $("#btMeta").textContent = `Backtest run ${BT.run_at} · ${s.stocks} stocks · ${nBase} cup & handle / IPO-base breakouts · ${BT.trades.length - nBase} early-listing setups`;
  $("#btRules").innerHTML = `<b>Two ways of trading the same breakouts.</b><br>
    <b>Simple:</b> buy at the breakout-day close, stop at the pattern low (max ${s.rules.stop_pct * 100}% below), sell everything at
    +${s.rules.target_pct * 100}%, or after ${s.rules.max_hold} days.<br>
    <b>Full plan</b> (what the app tells you): buy only within ${P.buy_zone * 100}% of the pivot · same stop · at +${P.t1 * 100}% sell half and move
    the stop to the entry price · sell the rest on a close below the ${P.trail_ma}-day average or at target 2 · time stop after
    ${P.time_stop_days} days if up less than ${P.time_stop_gain * 100}%.`;
  const cell = (g, k) => g && g.trades ? k : null;
  $("#btGroups tbody").innerHTML = Object.entries(s.groups).map(([k, g]) => {
    const a = g.simple, b = g.plan;
    return `<tr><td>${esc(k)}</td>
      <td class="num">${a.trades || 0}</td><td class="num">${a.trades ? (a.win_rate * 100).toFixed(0) + "%" : "–"}</td>
      <td class="num ${cls(a.avg_return)}"><b>${a.trades ? pct(a.avg_return) : "–"}</b></td>
      <td class="num">${b.trades || 0}${g.skipped ? ` <span class="muted" title="too extended to buy">(+${g.skipped} skipped)</span>` : ""}</td>
      <td class="num">${b.trades ? (b.win_rate * 100).toFixed(0) + "%" : "–"}</td>
      <td class="num ${cls(b.avg_return)}"><b>${b.trades ? pct(b.avg_return) : "–"}</b></td>
      <td class="num">${b.avg_days != null ? b.avg_days.toFixed(0) : "–"}</td></tr>`;
  }).join("");
  const A = s.groups["All breakouts"];
  if (A?.simple?.trades) {
    const a = A.simple, b = A.plan;
    const be = -a.avg_loss / (a.avg_win - a.avg_loss);
    const ranked = Object.entries(s.groups).filter(([k, g]) => g.plan.trades >= 30 && k !== "All breakouts")
      .sort((x, y) => y[1].plan.avg_return - x[1].plan.avg_return);
    const bestG = ranked[0], worstG = ranked.at(-1);
    $("#btTake").innerHTML = `<b>How to read this:</b> only <b>${(a.win_rate * 100).toFixed(0)}%</b> of breakouts worked. Winners
      averaged ${pct(a.avg_win)} and losers ${pct(a.avg_loss)}, so you only need to be right about <b>${(be * 100).toFixed(0)}%</b>
      of the time to break even. Average per trade: simple <b class="${cls(a.avg_return)}">${pct(a.avg_return)}</b>,
      full plan <b class="${cls(b.avg_return)}">${pct(b.avg_return)}</b>.
      ${bestG ? `Best group (30+ trades): <b>${esc(bestG[0])}</b> at ${pct(bestG[1].plan.avg_return)} per trade; weakest:
      <b>${esc(worstG[0])}</b> at ${pct(worstG[1].plan.avg_return)}.` : ""}
      <br><span class="muted">This covers only ~2 years of recent listings, so treat small differences as noise. The edge is thin:
      the money is made by cutting losers at the stop and letting the few big winners run, not by any single pattern.</span>`;
  }
  renderIpoBacktest(s);
  renderTrades();
}
function renderTrades() {
  const f = $("#btFilter").value;
  const t = BT.trades.filter(x => !f || x.pattern === f);
  $("#btCount").textContent = `${t.length} trades`;
  $("#btTrades tbody").innerHTML = t.map(x => `<tr data-s="${esc(x.symbol)}" data-d="${esc(x.date)}">
    <td><b>${esc(x.symbol)}</b></td><td>${esc(x.label)}</td><td>${esc(x.date)}</td><td class="num">${num(x.entry)}</td>
    <td class="num ${cls(x.return)}"><b>${pct(x.return)}</b></td><td>${esc(x.exit_reason)}</td>
    <td class="num ${cls(x.plan_return)}"><b>${x.plan_return == null ? "–" : pct(x.plan_return)}</b></td><td>${esc(x.plan_exit_reason)}</td>
    <td class="num">${x.volume_ok ? "✓" : "–"}</td><td class="num">${x.market_ok == null ? "–" : x.market_ok ? "up" : "weak"}</td>
    <td class="num"><span class="badge ${x.risk_level}">${x.risk_level}</span></td></tr>`).join("");
}
$("#btFilter").oninput = renderTrades;
$("#btTrades tbody").onclick = e => { const tr = e.target.closest("tr[data-s]"); if (tr) openStock(tr.dataset.s, tr.dataset.d); };

/* ---------------- learn ---------------- */
let learnDone = false;
function renderLearn() {
  if (learnDone) return; learnDone = true;
  $("#learnNav").innerHTML = LEARN.map(s => `<a href="#${s.id}" data-id="${s.id}">${esc(s.title)}</a>`).join("");
  $("#learnBody").innerHTML = LEARN.map(s => `<section id="${s.id}"><h2>${esc(s.title)}</h2>${s.html}</section>`).join("");
  $$("#learnNav a").forEach(a => a.onclick = e => {
    e.preventDefault(); $(`#${a.dataset.id}`).scrollIntoView({behavior: "smooth", block: "start"});
    $$("#learnNav a").forEach(x => x.classList.toggle("on", x === a));
  });
  $$("#learnBody [data-open]").forEach(a => a.onclick = e => { e.preventDefault(); openStock(a.dataset.open, a.dataset.date); });
  $$("#learnBody [data-view]").forEach(a => a.onclick = e => { e.preventDefault(); show(a.dataset.view); });
}

loadScan().catch(e => $("#scanMeta").textContent = "Could not load scan: " + e.message);
