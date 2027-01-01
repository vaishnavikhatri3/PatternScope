/* Mode toggle (top bar): Long-term · 1D  or  Intraday.
   Long-term = the original daily chart, untouched (all tested patterns, IPO facts, decision check).
   Intraday  = 1m · 5m · 15m · 1H candles with Cup & Handle, VCP and Bull Flag found on those bars. */

const TFS = [["1m", "1m"], ["5m", "5m"], ["15m", "15m"], ["1h", "1H"]];
const TF_INTRADAY = ["1m", "5m", "15m", "1h"];
let TFCUR = "1d", TFDATA = null, tfTimer = null, TFSEL = null;
let MODE = localStorage.getItem("ps_mode") === "intra" ? "intra" : "long";
let INTRA_TF = localStorage.getItem("ps_intra_tf") || "1h";

function renderMode() {
  document.body.classList.toggle("mode-intra", MODE === "intra");
  $$("#modeToggle button").forEach(b => b.classList.toggle("on", b.dataset.mode === MODE));
}
$("#modeToggle").onclick = e => {
  const b = e.target.closest("[data-mode]");
  if (!b || b.dataset.mode === MODE) return;
  MODE = b.dataset.mode; localStorage.setItem("ps_mode", MODE); renderMode();
  if (!STOCK) return;
  if (MODE === "long") openStock(STOCK.symbol);       // back to the original daily view
  else setTf(INTRA_TF);
};

const fmtT = t => typeof t === "number" ? new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ") : t;

function renderTfBar(note = "") {
  $("#tfBar").innerHTML = TFS.map(([k, l]) => `<button data-tf="${k}" class="${k === TFCUR ? "on" : ""}" title="${
    {"1m": "1-minute candles (last ~5 days)", "5m": "5-minute candles (last 30 days)", "15m": "15-minute candles (last ~2 months)",
     "1h": "1-hour candles (last ~2 years)"}[k]}">${l}</button>`).join("")
    + `<span class="tfnote" id="tfNote">${note}</span>`;
}
$("#tfBar").onclick = e => { const b = e.target.closest("[data-tf]"); if (b && b.dataset.tf !== TFCUR) setTf(b.dataset.tf); };

function legendLabels(bars) {
  $("#leg50").textContent = bars ? "50-bar avg" : "50-day avg";
  $("#leg200").textContent = bars ? "200-bar avg" : "200-day avg";
}

function stopTfTimer() { if (tfTimer) { clearInterval(tfTimer); tfTimer = null; } }

async function setTf(tf) {
  if (!STOCK) return;
  stopTfTimer();
  if (tf === "1d") return openStock(STOCK.symbol);
  TFCUR = tf; INTRA_TF = tf; localStorage.setItem("ps_intra_tf", tf); renderTfBar("Loading…");
  let d;
  try { d = await api(`/api/tf/${encodeURIComponent(STOCK.symbol)}?tf=${tf}`); }
  catch (e) { if (TFCUR === tf) $("#tfNote").textContent = e.message; return; }
  if (TFCUR !== tf) return;
  if (d.error) { $("#tfNote").textContent = d.error; return; }
  TFDATA = d; TFSEL = null;
  drawTf(d, true);
  if (tf === "1m" || tf === "5m") tfTimer = setInterval(refreshTf, 60000);
}

async function refreshTf() {
  if (!STOCK || !TF_INTRADAY.includes(TFCUR) || document.hidden || !$("#view-chart").classList.contains("active")) return;
  const tf = TFCUR;
  try {
    const d = await api(`/api/tf/${encodeURIComponent(STOCK.symbol)}?tf=${tf}`);
    if (TFCUR !== tf || d.error) return;
    const range = chart.timeScale().getVisibleLogicalRange();
    TFDATA = d; drawTf(d, false);
    if (range) chart.timeScale().setVisibleLogicalRange(range);
  } catch (e) { /* keep the old chart */ }
}

function tfCard(p) {
  const act = p.plan ? `<span class="act ${p.plan.action}">${esc(p.plan.action_label)}</span>` : "";
  return `<div class="pcard" data-k="${p.key}">
    <div class="t"><span>${esc(p.label)} <span class="chip ${p.status}">${STATUS[p.status] || p.status}${p.breakout_date ? " " + esc(fmtT(p.breakout_date)) : ""}</span></span><span title="Quality score 0-100">${p.score}</span></div>
    ${act ? `<div style="margin-top:6px">${act}</div>` : ""}
    <div class="lv"><span>Pivot <b>₹${num(p.pivot)}</b></span><span>Pattern low <b>₹${num(p.stop)}</b></span></div>
    <ul>${p.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></div>`;
}

function drawTf(d, fit) {
  const intra = TF_INTRADAY.includes(d.tf);
  chart.applyOptions({timeScale: {timeVisible: intra, secondsVisible: false}});
  legendLabels(true);
  candleS.setData(d.candles.map(({volume, ...c}) => c));
  volS.setData(d.candles.map(c => ({time: c.time, value: c.volume, color: c.close >= c.open ? "#16a34a55" : "#dc262655"})));
  s50.setData(d.sma50); s200.setData(d.sma200);
  const f = d.scale;
  renderTfBar(`${esc(d.label)} candles · ${d.bars} bars · ${esc(d.note)}${f !== 1 ? ` · pattern rules scaled ×${f} (e.g. cup depth ${(d.rules.cup_depth[0] * 100).toFixed(1)}–${(d.rules.cup_depth[1] * 100).toFixed(1)}%)` : ""}`);
  const cur = d.patterns.map((p, i) => ({...p, key: `t${i}`}));
  const hist = d.history.map((p, i) => ({...p, key: `th${i}`})).reverse();
  $("#cPatterns").innerHTML = (cur.length ? cur.map(tfCard).join("") : `<p class="muted">No Cup &amp; Handle, VCP or Bull Flag on the ${esc(d.label)} chart right now.</p>`)
    + `<p class="muted small">Intraday mode scans only Cup &amp; Handle, VCP and Bull Flag. IPO Base, the early-listing setups and the decision check
       need daily candles: switch to <b>Long-term · 1D</b> at the top.</p>`;
  $("#cHistory").innerHTML = hist.length ? hist.map(tfCard).join("") : `<p class="muted">No past cup &amp; handle breakouts on this timeframe.</p>`;
  const all = [...cur, ...hist];
  $$("#cPatterns .pcard, #cHistory .pcard").forEach(el => el.onclick = () => tfSelect(all.find(p => p.key === el.dataset.k), true));
  const keep = TFSEL && all.find(p => p.label === TFSEL.label && p.pivot === TFSEL.pivot);
  tfSelect(keep || cur[0] || null, fit);
}

function tfSelect(p, focus) {
  TFSEL = p;
  $$(".pcard").forEach(el => el.classList.toggle("sel", !!p && el.dataset.k === p.key));
  renderPlan(p && p.plan ? p : null);
  if (p && !p.plan) $("#cPlan").innerHTML = `<div class="plan"><span class="act EXTENDED">Past breakout ${esc(fmtT(p.breakout_date || ""))}</span>
    <p class="msg">History on the ${esc(TFDATA.label)} chart, not a live setup.</p></div>`;
  priceLines.forEach(l => candleS.removePriceLine(l)); priceLines = [];
  const markers = (TFDATA.history || []).map(h => ({time: h.breakout_date, position: "belowBar", color: "#16a34a", shape: "arrowUp", text: "C&H BO"}));
  $("#legSel").innerHTML = p ? `Showing: <b>${esc(p.label)}</b> ${esc(STATUS[p.status] || p.status)} · ${esc(TFDATA.label)} chart` : `${esc(TFDATA.label)} chart`;
  if (STOCK.ipo?.issue_price) priceLines.push(candleS.createPriceLine({price: STOCK.ipo.issue_price, color: "#6b7280",
    lineWidth: 1, lineStyle: 0, axisLabelVisible: true, title: "IPO price"}));
  const n = TFDATA.candles.length;
  if (!p) {
    LEVELS = []; patS.setData([]); candleS.setMarkers(dedupeMarkers(markers)); candleS.applyOptions({});
    if (focus) chart.timeScale().setVisibleLogicalRange({from: Math.max(0, n - 160), to: n + 3});
    return;
  }
  const seen = new Set();
  const pts = p.points.filter(x => !seen.has(x.time) && seen.add(x.time)).sort((a, b) => (a.time > b.time ? 1 : -1));
  patS.setData(pts.map(x => ({time: x.time, value: x.price})));
  pts.forEach(x => { if (x.label !== "Breakout") markers.push({time: x.time, position: /bottom|low/i.test(x.label) ? "belowBar" : "aboveBar", color: "#7c3aed", shape: "circle", text: x.label}); });
  candleS.setMarkers(dedupeMarkers(markers));
  const L = p.plan || {stop: p.stop};
  const pl = (price, color, title) => price && priceLines.push(candleS.createPriceLine({price, color, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title}));
  pl(p.pivot, "#16a34a", "buy"); if (p.plan) pl(p.plan.zone_high, "#86efac", "buy zone top");
  pl(L.stop, "#dc2626", "stop"); pl(L.t1, "#0891b2", "T1"); pl(L.t2, "#0e7490", "T2");
  LEVELS = [p.pivot, L.stop, L.t1, L.t2].filter(v => v > 0);
  candleS.applyOptions({});
  if (focus) {
    const idx = t => TFDATA.candles.findIndex(c => c.time === t);
    const a = Math.max(0, idx(pts[0].time) - 25);
    chart.timeScale().setVisibleLogicalRange({from: a, to: Math.max(n + 3, a + 60)});
  }
}

/* opening a stock loads the daily data first (header, IPO facts, risk); in Intraday mode it then switches to intraday candles */
const _openStock0 = openStock;
openStock = async function (sym, focusDate) {
  stopTfTimer(); TFCUR = "1d"; TFDATA = null; TFSEL = null; renderTfBar();
  if (focusDate && MODE === "intra") { MODE = "long"; localStorage.setItem("ps_mode", MODE); renderMode(); }   // links to a daily breakout
  if (chart) chart.applyOptions({timeScale: {timeVisible: false}});
  legendLabels(false);
  const r = await _openStock0(sym, focusDate);
  if (MODE === "intra" && STOCK && STOCK.symbol === sym.toUpperCase()) await setTf(INTRA_TF);
  return r;
};
renderMode();
renderTfBar();

/* Backtest tab: intraday results */
async function renderIntraBacktest() {
  const box = $("#btIntra");
  if (!box || box.dataset.done) return;
  let b; try { b = await api("/api/intraday_backtest"); } catch (e) { return; }
  if (b.error) { box.innerHTML = `<p class="muted">${esc(b.error)}. Run: python -m scanner.intraday_bt</p>`; return; }
  box.dataset.done = 1;
  const name = {all: "All three patterns", cup_handle: "Cup & Handle", vcp: "VCP", flag: "Bull Flag"};
  const rows = Object.entries(b.groups).map(([k, g]) => {
    const [tf, pat] = k.split("|");
    return `<tr class="${pat === "all" ? "grpall" : ""}"><td>${esc({"5m": "5 minutes", "15m": "15 minutes", "1h": "1 hour"}[tf])}</td><td>${esc(name[pat])}</td>
      <td class="num">${g.trades}</td><td class="num">${(g.win_rate * 100).toFixed(0)}%</td>
      <td class="num pos">${pct(g.avg_win, 2)}</td><td class="num neg">${pct(g.avg_loss, 2)}</td>
      <td class="num ${cls(g.avg_net)}"><b>${pct(g.avg_net, 2)}</b></td></tr>`;
  }).join("");
  box.innerHTML = `<div class="tablewrap"><table><thead><tr><th>Candles</th><th>Pattern</th><th class="num">Trades</th><th class="num">Win rate</th>
      <th class="num">Avg win</th><th class="num">Avg loss</th><th class="num">Per trade after costs</th></tr></thead><tbody>${rows}</tbody></table></div>
    <div class="explain"><b>How to read this:</b> ${b.stocks} most liquid stocks, tested ${esc(b.run_at)}. Entry on the bar that closes above the pivot,
      half sold at 2× the risk, rest at 3×; 5m/15m trades closed by the end of the day. Costs taken off: ${(b.costs["5m"] * 100).toFixed(2)}% intraday,
      ${(b.costs["1h"] * 100).toFixed(2)}% for 1H (held overnight). <b>On 5-minute candles these patterns lose money after costs, 15-minute is about break-even,
      1-hour has a small edge.</b> The daily setups on real IPOs (above) earned far more per trade. Yahoo keeps only 30 days of 5m and ~2 months of 15m data,
      so those samples are short.</div>`;
}
const _loadBacktest0 = loadBacktest;
loadBacktest = async function () { const r = await _loadBacktest0(); renderIntraBacktest(); return r; };
