/* PatternScope additions: IPO details, lock-in calendar, company basics, decision check.
   Loaded after app.js helpers ($, esc, num, pct, rs, cls, api). */

const IPO_C = {main: "#4f46e5", alt: "#d97706", pos: "#16a34a", neg: "#dc2626", grid: "#e5e7eb", ink2: "#6b7280"};
const cr = v => v == null ? "–" : "₹" + Number(v).toLocaleString("en-IN", {maximumFractionDigits: v >= 100 ? 0 : 1}) + " Cr";
const x_ = v => v == null ? "–" : (v >= 10 ? v.toFixed(0) : v.toFixed(1)) + "x";
const tile = (label, value, sub = "", tone = "") => `<div class="ttile ${tone}"><span>${esc(label)}</span><b>${value}</b>${sub ? `<i>${sub}</i>` : ""}</div>`;

/* ---------- small charts (single series, thin marks, hover titles) ---------- */
function hbars(rows, fmt, {log = false} = {}) {
  const max = Math.max(...rows.map(r => r.v || 0), 1);
  const w = v => !v ? 0 : log ? Math.log10(v + 1) / Math.log10(max + 1) : v / max;
  return `<div class="hbars">${rows.map(r => `<div class="hb" title="${esc(r.k)}: ${esc(fmt(r.v))}${r.tip ? "\n" + esc(r.tip) : ""}">
    <span class="k">${esc(r.k)}</span><span class="track"><i style="width:${(w(r.v) * 100).toFixed(1)}%;background:${r.c || IPO_C.main}"></i></span>
    <span class="v">${fmt(r.v)}</span></div>`).join("")}</div>`;
}

function vbars(rows, title) {       // rows: [{period, value}] in ₹ Cr, may be negative
  if (!rows || !rows.length) return "";
  const W = 260, H = 120, pad = 18, bw = Math.min(24, (W - 20) / rows.length - 8);
  const vals = rows.map(r => r.value), hi = Math.max(0, ...vals), lo = Math.min(0, ...vals);
  const y = v => pad + (hi - v) / ((hi - lo) || 1) * (H - pad * 2);
  const step = (W - 20) / rows.length;
  const bars = rows.map((r, i) => {
    const x = 10 + i * step + (step - bw) / 2, y0 = y(0), y1 = y(r.value);
    const top = Math.min(y0, y1), h = Math.max(1, Math.abs(y1 - y0)), up = r.value >= 0;
    const rr = Math.min(4, h);   // rounded data-end, square at the baseline
    const d = up ? `M${x},${y0}V${top + rr}Q${x},${top} ${x + rr},${top}H${x + bw - rr}Q${x + bw},${top} ${x + bw},${top + rr}V${y0}Z`
                 : `M${x},${y0}V${top + h - rr}Q${x},${top + h} ${x + rr},${top + h}H${x + bw - rr}Q${x + bw},${top + h} ${x + bw},${top + h - rr}V${y0}Z`;
    const last = i === rows.length - 1;
    return `<g><title>${esc(r.period)}: ${cr(r.value)}</title>
      <rect x="${x - 4}" y="${pad - 6}" width="${bw + 8}" height="${H - pad * 2 + 12}" fill="transparent"/>
      <path d="${d}" fill="${up ? IPO_C.main : IPO_C.neg}"/>
      ${last ? `<text x="${x + bw / 2}" y="${up ? top - 4 : top + h + 11}" text-anchor="middle" class="vl">${cr(r.value)}</text>` : ""}
      <text x="${x + bw / 2}" y="${H - 2}" text-anchor="middle" class="ax">${esc(r.period.slice(2).replace("-", "/"))}</text></g>`;
  }).join("");
  return `<figure class="vb"><figcaption>${esc(title)}</figcaption><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}">
    <line x1="6" x2="${W - 6}" y1="${y(0)}" y2="${y(0)}" stroke="${IPO_C.grid}"/>${bars}</svg>
    <div class="vbtab">${rows.map(r => `${esc(r.period)} ${cr(r.value)}`).join(" · ")}</div></figure>`;
}

function donut(parts, title) {      // parts: [{k, v (%), c}]
  const R = 42, r = 28, C = 60;
  let a0 = -Math.PI / 2;
  const segs = parts.filter(p => p.v > 0).map(p => {
    const a1 = a0 + p.v / 100 * Math.PI * 2 - 0.035, big = a1 - a0 > Math.PI ? 1 : 0;
    const P = (rad, ang) => `${C + rad * Math.cos(ang)},${C + rad * Math.sin(ang)}`;
    const d = `M${P(R, a0)}A${R},${R} 0 ${big} 1 ${P(R, a1)}L${P(r, a1)}A${r},${r} 0 ${big} 0 ${P(r, a0)}Z`;
    a0 = a1 + 0.035;
    return `<path d="${d}" fill="${p.c}"><title>${esc(p.k)}: ${p.v.toFixed(1)}%</title></path>`;
  }).join("");
  return `<figure class="dn"><figcaption>${esc(title)}</figcaption><svg viewBox="0 0 120 120" role="img" aria-label="${esc(title)}">${segs}
    <text x="60" y="58" text-anchor="middle" class="dv">${parts[0].v.toFixed(0)}%</text><text x="60" y="72" text-anchor="middle" class="ax">${esc(parts[0].k)}</text></svg>
    <ul class="dleg">${parts.map(p => `<li><i style="background:${p.c}"></i>${esc(p.k)} <b>${p.v.toFixed(1)}%</b></li>`).join("")}</ul></figure>`;
}

function timeline(ipo) {
  const L = ipo.lockins || [];
  if (!L.length) return "";
  const t = s => new Date(s).getTime();
  const start = t(ipo.listing_date), end = t(L.at(-1).date) + 20 * 864e5, now = Date.now();
  const W = 640, X = v => 20 + (Math.min(Math.max(v, start), end) - start) / (end - start) * (W - 40);
  const short = {anchor30: "Anchor 50%", anchor90: "Anchor rest", pre6m: "Pre-IPO + promoter extra", prom18m: "Promoter 20%"};
  const marks = L.map((x, i) => {
    const cx = X(t(x.date)), up = i % 2 === 0;
    return `<g><title>${esc(x.label)} — ${x.date} (approx.)</title>
      <line x1="${cx}" x2="${cx}" y1="${up ? 26 : 44}" y2="${up ? 36 : 54}" stroke="${IPO_C.ink2}"/>
      <circle cx="${cx}" cy="40" r="5" fill="${x.passed ? "#9ca3af" : IPO_C.alt}" stroke="#fff" stroke-width="2"/>
      <text x="${cx}" y="${up ? 20 : 68}" text-anchor="middle" class="ax">${esc(short[x.key])}</text>
      <text x="${cx}" y="${up ? 10 : 80}" text-anchor="middle" class="ax">${esc(x.date.slice(2))}</text></g>`;
  }).join("");
  const nx = X(now);
  return `<svg class="tl" viewBox="0 0 ${W} 88" role="img" aria-label="Lock-in timeline">
    <line x1="20" x2="${W - 20}" y1="40" y2="40" stroke="${IPO_C.grid}" stroke-width="2"/>
    <line x1="20" x2="${nx}" y1="40" y2="40" stroke="${IPO_C.main}" stroke-width="2"/>
    <text x="20" y="58" class="ax">Listed ${esc(ipo.listing_date.slice(2))}</text>${marks}
    ${now < end ? `<g><line x1="${nx}" x2="${nx}" y1="30" y2="50" stroke="${IPO_C.main}" stroke-width="2"/><text x="${nx}" y="62" text-anchor="middle" class="ax today">today</text></g>` : ""}</svg>`;
}

/* ---------- IPO panel ---------- */
function ipoMeaning(ipo) {
  const out = [], s = ipo.subscription || {}, c = ipo.last_close, ip = ipo.issue_price;
  if (s.qib != null) out.push(s.qib >= 50 ? `Institutions (QIB) wanted ${x_(s.qib)} the shares offered: big money was keen. Hot IPOs like this tend to have buyers on dips.`
    : s.qib >= 10 ? `QIB demand ${x_(s.qib)} is good but not extreme.` : `QIB demand only ${x_(s.qib)}: the big buyers were lukewarm, so there is less support under the price.`);
  if (s.retail != null && s.qib != null && s.retail > s.qib) out.push("Retail demand was higher than institutional demand: often a warning sign (excitement without smart money).");
  if (ip && c) out.push(c >= ip ? `Price is ${pct(c / ip - 1, 0)} above the IPO price: everyone who got shares is in profit, so there is no "break-even" selling.`
    : `Price is ${pct(c / ip - 1, 0)} below the IPO price: many holders will sell once they get their money back near ₹${num(ip, 0)}. That level is resistance.`);
  const nx = ipo.next_unlock;
  if (nx) {
    const big = nx.days_of_volume != null && nx.days_of_volume > 5;
    out.push(`Next lock-in expiry: <b>${esc(nx.label)}</b> on ${esc(nx.date)} (${nx.days_left} days)` +
      (nx.pct_of_company ? `, about ${pct(nx.pct_of_company, 1).replace("+", "")} of the company` : "") +
      (nx.days_of_volume ? ` = ${nx.days_of_volume.toFixed(0)} days of normal trading volume${big ? " (large)" : ""}` : "") +
      `. ${nx.who === "promoter" ? "Promoters rarely sell, so this is usually a small risk." : "Selling can come in the days around it: avoid buying fresh in the 2 weeks before. If the price holds after it, that is a good sign."}`);
  }
  const held = (ipo.lockins || []).filter(x => x.passed && x.reaction && x.reaction.after != null && x.who !== "promoter");
  if (held.length) {
    const l = held.at(-1);
    out.push(`After the last unlock (${esc(l.label.split(":")[0])}) the price went ${pct(l.reaction.after, 0)} in 10 days: ${l.reaction.held ? "the extra shares were absorbed (strong hands)." : "sellers came in (weak demand)."}`);
  }
  return out;
}

function renderIpoPanel(d) {
  const box = $("#ipoBox"), ipo = d.ipo;
  if (!ipo) {
    $("#ipoSum").textContent = "· not an NSE IPO";
    $("#ipoBody").innerHTML = `<p class="muted">No NSE IPO record for ${esc(d.symbol)}. It probably came from the SME platform, a demerger,
      a BSE listing or a direct listing. There is no IPO price, subscription or anchor lock-in to track. <b>In the backtest, IPO-base, first-week and listing-day
      setups made about zero or lost money on stocks like this</b>, while the same setups on real IPOs made +2% to +7% per trade.</p>`;
    box.classList.add("noipo"); return;
  }
  box.classList.remove("noipo");
  const s = ipo.subscription || {}, A = ipo.anchor;
  const nx = ipo.next_unlock;
  $("#ipoSum").innerHTML = `· IPO ₹${num(ipo.issue_price, 0)} · now ${pct(ipo.vs_issue, 0)}${s.qib != null ? ` · QIB ${x_(s.qib)}` : ""}${nx ? ` · next unlock in <b>${nx.days_left}d</b>` : ""}`;
  const subRows = [["QIB (institutions)", s.qib], ["NII > ₹10 lakh (big HNIs)", s.nii_big], ["NII ₹2–10 lakh", s.nii_small],
                   ["Retail (≤ ₹2 lakh)", s.retail], ["Employees", s.employee], ["Total", s.total]]
    .filter(r => r[1] != null).map(([k, v]) => ({k, v, c: k === "Total" ? IPO_C.ink2 : IPO_C.main}));
  const cal = (ipo.lockins || []).map(x => `<tr class="${x.passed ? "past" : ""}">
      <td>${esc(x.label)}</td><td>${esc(x.date)}</td>
      <td class="num">${x.passed ? "done" : `<b>${x.days_left}</b> days`}</td>
      <td class="num">${x.pct_of_company != null ? (x.pct_of_company * 100).toFixed(1) + "%" : "–"}</td>
      <td class="num">${cr(x.value_cr)}</td>
      <td class="num">${x.days_of_volume != null ? x.days_of_volume.toFixed(0) : "–"}</td>
      <td class="num ${x.reaction ? cls(x.reaction.after) : ""}">${x.reaction && x.reaction.after != null ? pct(x.reaction.after, 0) : "–"}</td></tr>
      ${x.note ? `<tr class="${x.passed ? "past" : ""} note"><td colspan="7">${esc(x.note)}</td></tr>` : ""}`).join("");
  $("#ipoBody").innerHTML = `
    <div class="tiles">
      ${tile("IPO price", `₹${num(ipo.issue_price, 0)}`, ipo.price_band?.[0] ? `band ₹${num(ipo.price_band[0], 0)}–${num(ipo.price_band[1], 0)}` : "")}
      ${tile("Listing open", ipo.listing_open ? `₹${num(ipo.listing_open)}` : "–", ipo.listing_gain != null ? `${pct(ipo.listing_gain, 0)} vs IPO` : "", ipo.listing_gain >= 0 ? "pos" : "neg")}
      ${tile("Today vs IPO", pct(ipo.vs_issue, 0), `₹${num(ipo.last_close)}`, ipo.vs_issue >= 0 ? "pos" : "neg")}
      ${tile("High since listing", ipo.high_since ? `₹${num(ipo.high_since)}` : "–", ipo.first3_high ? `first-3-day high ₹${num(ipo.first3_high)}` : "")}
      ${tile("Issue size", cr((ipo.fresh_cr || 0) + (ipo.ofs_cr || 0) || null), `${ipo.fresh_cr ? "new money " + cr(ipo.fresh_cr) : ""}${ipo.ofs_cr ? " · sellers " + cr(ipo.ofs_cr) : ""}`)}
      ${tile("Anchor book", A ? cr(A.value_cr) : "–", A ? `${(A.shares / 1e5).toFixed(1)} lakh shares${A.estimated ? " (estimate)" : ""} · ${esc(A.date || "")}` : "")}
    </div>
    <div class="ipogrid">
      <div><h4>Subscription on NSE: how many times each group bid for its share</h4>
        ${subRows.length ? hbars(subRows, x_, {log: true}) + '<p class="muted small">Bar length on a log scale so 6x and 110x both fit. These are bids placed through NSE only; the final figures (NSE + BSE) can be higher, so compare stocks with each other rather than with news reports.</p>' : '<p class="muted">Not available.</p>'}</div>
      <div><h4>What this means for you</h4><ul class="mean">${ipoMeaning(ipo).map(t => `<li>${t}</li>`).join("")}</ul></div>
    </div>
    <h4>Lock-in calendar <small class="muted">(approx. dates; check the exchange's lock-in notice)</small></h4>
    ${timeline(ipo)}
    <div class="tablewrap mini"><table class="cal"><thead><tr><th>Who can sell</th><th>From</th><th class="num">When</th>
      <th class="num" title="Share of all company shares">% of co.</th><th class="num">Value now</th>
      <th class="num" title="How many days of normal (20-day average) volume these shares equal">Days of volume</th>
      <th class="num" title="Price change in the 10 trading days after the unlock">10 days after</th></tr></thead><tbody>${cal}</tbody></table></div>`;
}

/* ---------- company panel (loaded only when opened) ---------- */
let CO_SYM = null;
function coMeaning(c, prom) {
  const o = [], ap = (c.annual_profit || []).map(x => x.value), qp = (c.quarterly_profit || []).map(x => x.value);
  if (ap.length) o.push(ap.at(-1) > 0 ? `Profitable: ${cr(ap.at(-1))} profit in the last year${ap.length > 1 && ap.at(-2) > 0 ? ` (${pct(ap.at(-1) / ap.at(-2) - 1, 0)} vs the year before)` : ""}.`
    : `Loss-making last year (${cr(ap.at(-1))}). Price moves depend on hope, not profits: keep size small.`);
  if (qp.length >= 2) o.push(qp.at(-1) > qp.at(-2) ? "The latest quarter's profit is higher than the one before: momentum in the business." : "The latest quarter's profit fell vs the previous quarter: watch the next results.");
  if (c.revenueGrowth != null) o.push(`Sales ${pct(c.revenueGrowth, 0)} vs a year ago${c.revenueGrowth >= 0.2 ? ": fast growth, which the market pays up for" : ""}.`);
  if (c.trailingPE != null) o.push(`P/E ${c.trailingPE.toFixed(0)}: you pay ₹${c.trailingPE.toFixed(0)} for every ₹1 of yearly profit. ${c.trailingPE > 60 ? "Expensive; it needs fast growth to justify it, and falls hard on bad news." : c.trailingPE < 20 ? "Cheap compared with most new listings." : "A normal level for a growing company."}`);
  if (c.debtToEquity != null) o.push(c.debtToEquity > 100 ? `Debt is ${(c.debtToEquity / 100).toFixed(1)}x shareholders' money: high. Rising interest costs can eat profits.` : `Debt is low (${(c.debtToEquity / 100).toFixed(2)}x equity).`);
  if (prom != null) o.push(prom >= 50 ? `Promoters own ${prom.toFixed(0)}%: they have a lot at stake. A falling promoter % in later quarters is a warning.` : `Promoters own only ${prom.toFixed(0)}%.`);
  return o;
}

/* Who owns the company: promoters from NSE's latest shareholding; the public part split by the IPO allotment
   (anchor book + shares offered to each category, as a share of all shares). Colours: validated categorical order. */
const OWN_C = {prom: "#257de0", anchor: "#f47230", qib: "#00b894", hni: "#f2a600", retail: "#ee7fac", other: "#d1d5db"};
function ownership(c, prom) {
  if (prom == null) return null;
  const ipo = STOCK.ipo || {}, off = ipo.offered || {}, so = c.sharesOutstanding;
  const pub = 100 - prom;
  if (so && (ipo.anchor?.shares || off.retail)) {
    const p = v => (v || 0) / so * 100;
    let a = p(ipo.anchor?.shares), q = p(off.qib), h = p(off.nii), r = p(off.retail) + p(off.employee);
    const sum = a + q + h + r;
    if (sum > pub && sum > 0) { const f = pub / sum; a *= f; q *= f; h *= f; r *= f; }     // never more than the public part
    return {parts: [
      {k: "Promoters", v: prom, c: OWN_C.prom},
      {k: `Anchor investors${ipo.anchor?.estimated ? " (est.)" : ""}`, v: a, c: OWN_C.anchor},
      {k: "Other big institutions (QIB)", v: q, c: OWN_C.qib},
      {k: "HNIs (rich individuals)", v: h, c: OWN_C.hni},
      {k: "Retail investors", v: r, c: OWN_C.retail},
      {k: "Pre-IPO investors & others", v: Math.max(0, pub - a - q - h - r), c: OWN_C.other}],
      note: `Promoters: NSE shareholding ${esc(ipo.shareholding?.at(-1)?.date || "")}. The public ${pub.toFixed(1)}% is split by what each group got in the IPO
        (anchor book and shares offered, ÷ ${(so / 1e7).toFixed(1)} Cr total shares)${ipo.anchor?.estimated ? "; anchor shares estimated as 60% of the QIB portion" : ""}.
        After the lock-ins end, anchors and pre-IPO investors can sell, so later quarters may differ.`};
  }
  if (c.heldPercentInstitutions != null) {
    const inst = Math.min(pub, c.heldPercentInstitutions * 100);
    return {parts: [{k: "Promoters", v: prom, c: OWN_C.prom}, {k: "Institutions (funds, FIIs, insurers)", v: inst, c: OWN_C.qib},
      {k: "Retail & others", v: Math.max(0, pub - inst), c: OWN_C.retail}], note: "Institutions: Yahoo Finance. Not an NSE IPO, so no anchor / retail allotment to split by."};
  }
  return {parts: [{k: "Promoters", v: prom, c: OWN_C.prom}, {k: "Public & others", v: pub, c: OWN_C.other}], note: ""};
}

async function renderCompanyPanel(force) {
  if (!STOCK || (!force && CO_SYM === STOCK.symbol)) return;
  const sym = STOCK.symbol; CO_SYM = sym;
  $("#coBody").innerHTML = '<p class="muted">Loading company data…</p>';
  let c;
  try { c = await api(`/api/company/${encodeURIComponent(sym)}`); } catch (e) { $("#coBody").innerHTML = `<p class="muted">${esc(e.message)}</p>`; return; }
  if (STOCK.symbol !== sym) return;
  if (c.error) { $("#coBody").innerHTML = `<p class="muted">Company data not available (${esc(c.error)}).</p>`; return; }
  const shp = STOCK.ipo?.shareholding || [];
  const prom = shp.length ? shp.at(-1).promoter : (c.heldPercentInsiders != null ? c.heldPercentInsiders * 100 : null);
  const own = ownership(c, prom);
  const sum = c.longBusinessSummary || "";
  const chips = [c.sector, c.industry, c.city, c.fullTimeEmployees ? `${Number(c.fullTimeEmployees).toLocaleString("en-IN")} employees` : null].filter(Boolean);
  $("#coSum").textContent = [c.industry, c.marketCap ? cr(c.marketCap / 1e7) + " market cap" : null].filter(Boolean).map(x => "· " + x).join(" ");
  $("#coBody").innerHTML = `
    <div class="cochips">${chips.map(x => `<span class="chip">${esc(x)}</span>`).join("")}${c.website ? `<a href="${esc(c.website)}" target="_blank" rel="noopener" class="chip">website ↗</a>` : ""}</div>
    ${sum ? `<p class="cosum">${esc(sum.length > 420 ? sum.slice(0, 420) + "…" : sum)}${sum.length > 420 ? ` <a href="#" id="coMore">more</a>` : ""}</p>` : ""}
    <div class="tiles">
      ${tile("Market cap", c.marketCap ? cr(c.marketCap / 1e7) : "–")}
      ${tile("P/E", c.trailingPE != null ? c.trailingPE.toFixed(1) : "–", "price ÷ yearly profit")}
      ${tile("Price / book", c.priceToBook != null ? c.priceToBook.toFixed(1) : "–")}
      ${tile("ROE", c.returnOnEquity != null ? pct(c.returnOnEquity, 0).replace("+", "") : "–", "profit ÷ shareholder money")}
      ${tile("Debt / equity", c.debtToEquity != null ? (c.debtToEquity / 100).toFixed(2) + "x" : "–", "", c.debtToEquity > 100 ? "neg" : "")}
      ${tile("Profit margin", c.profitMargins != null ? pct(c.profitMargins, 1).replace("+", "") : "–")}
      ${tile("Sales growth", c.revenueGrowth != null ? pct(c.revenueGrowth, 0) : "–", "vs a year ago", c.revenueGrowth >= 0 ? "pos" : "neg")}
      ${tile("Profit growth", c.earningsGrowth != null ? pct(c.earningsGrowth, 0) : "–", "vs a year ago", c.earningsGrowth >= 0 ? "pos" : "neg")}
    </div>
    <div class="cogrid">
      ${vbars(c.annual_revenue, "Yearly sales (₹ Cr)")}
      ${vbars(c.annual_profit, "Yearly profit (₹ Cr)")}
      ${vbars(c.quarterly_profit, "Quarterly profit (₹ Cr)")}
      ${own ? `<div class="ownbox">${donut(own.parts, "Who owns the company")}${own.note ? `<p class="muted small ownnote">${own.note}</p>` : ""}</div>` : ""}
    </div>
    <h4>What this means for you</h4><ul class="mean">${coMeaning(c, prom).map(t => `<li>${t}</li>`).join("")}</ul>
    <p class="muted small">Source: Yahoo Finance (updated ${esc(c.fetched || "")}), NSE shareholding. Today's numbers: the backtest can't test them, so they count only a little in the decision check.</p>`;
  $("#coMore")?.addEventListener("click", e => { e.preventDefault(); e.target.parentElement.textContent = sum; });
}

/* ---------- decision check inside the trade plan ---------- */
function edgeHtml(P, S) {
  const e = P.edge;
  if (!e) return "";
  const qty = S ? Math.floor(S.qty * e.size_mult) : null;
  const icon = f => f.ok === true ? '<b class="pos">✓</b>' : f.ok === false ? '<b class="neg">✗</b>' : '<b class="muted">•</b>';
  return `<div class="edge ${e.level}">
    <div class="eh"><b>Decision check</b> <span class="lvl ${e.level}">${e.level}</span> <span class="muted">score ${e.score >= 0 ? "+" : ""}${e.score}</span></div>
    <p class="msg">${esc(e.message)}</p>
    ${e.factors.length ? `<ul class="facts">${e.factors.map(f => `<li>${icon(f)} ${esc(f.text)}${f.pts ? ` <span class="pt ${f.pts > 0 ? "pos" : "neg"}">${f.pts > 0 ? "+" : ""}${f.pts}</span>` : ""}${f.tested ? "" : ' <span class="muted" title="Cannot be backtested">(not tested)</span>'}</li>`).join("")}</ul>`
      : '<p class="muted small">No IPO or company data for this stock: the chart signal is all you have.</p>'}
    ${S ? `<div class="esize">Suggested size: <b>${qty} shares</b> (${Math.round(e.size_mult * 100)}% of the normal ${S.qty})${qty ? ` ≈ <b>${rs(qty * P.entry)}</b>, max loss <b class="neg">${rs(qty * (P.entry - P.stop))}</b>` : ""}</div>` : ""}
  </div>`;
}

/* ---------- chart helpers ---------- */
function histMarker(h) {
  const short = {"IPO Base": "IPO base BO", "Cup & Handle": "C&H BO", "First-week high": "1st-week BO", "Issue-price reclaim": "IPO-price reclaim",
    "Listing-day high": "Day-1 high BO"}[h.label] || h.label;
  const r = h.plan_result || h.result;
  const done = r && r.exit_reason !== "open";
  const color = !r ? "#16a34a" : !done ? "#2563eb" : r.return > 0 ? "#16a34a" : "#9ca3af";
  const tag = !r ? "" : !done ? " · open" : ` · ${r.return > 0 ? "won" : "failed"} ${pct(r.return, 0)}`;
  return {time: h.breakout_date, position: "belowBar", color, shape: "arrowUp", text: short + tag};
}

function ipoMarkers() {
  const ipo = STOCK?.ipo;
  if (!ipo) return [];
  const first = STOCK.candles[0].time, last = STOCK.candles.at(-1).time;
  const short = {anchor30: "Anchor 50% unlock", anchor90: "Anchor unlock", pre6m: "6-month unlock", prom18m: "Promoter unlock"};
  return (ipo.lockins || []).filter(x => x.passed && x.date >= first && x.date <= last).map(x => {
    const c = STOCK.candles.find(k => k.time >= x.date);
    return c ? {time: c.time, position: "aboveBar", color: IPO_C.alt, shape: "square", text: short[x.key]} : null;
  }).filter(Boolean);
}

function renderIpoPanels(d) {
  renderIpoPanel(d);
  CO_SYM = null;
  $("#coSum").textContent = "";
  $("#coBody").innerHTML = '<p class="muted">Open to load.</p>';
  if ($("#coBox").open) renderCompanyPanel();
}
$("#coBox").addEventListener("toggle", () => { if ($("#coBox").open) renderCompanyPanel(); });

/* ---------- backtest: IPO facts + unlock study ---------- */
function renderIpoBacktest(s) {
  const box = $("#btIpo");
  if (!box) return;
  if (!s.ipo_groups) { box.innerHTML = '<p class="muted">Run the backtest again to see the IPO-fact groups.</p>'; return; }
  const row = ([k, g]) => {
    const a = g.simple, b = g.plan;
    return `<tr><td>${esc(k)}</td><td class="num">${a.trades || 0}</td><td class="num">${a.trades ? (a.win_rate * 100).toFixed(0) + "%" : "–"}</td>
      <td class="num ${cls(a.avg_return)}"><b>${a.trades ? pct(a.avg_return) : "–"}</b></td><td class="num">${b.trades || 0}</td>
      <td class="num">${b.trades ? (b.win_rate * 100).toFixed(0) + "%" : "–"}</td><td class="num ${cls(b.avg_return)}"><b>${b.trades ? pct(b.avg_return) : "–"}</b></td>
      <td class="num">${b.avg_days != null ? b.avg_days.toFixed(0) : "–"}</td></tr>`;
  };
  const U = s.unlock_study || {};
  box.innerHTML = `
    <div class="tablewrap"><table><thead>
      <tr><th rowspan="2">Group (all facts known on the buy date)</th><th colspan="3" class="grp">Simple</th><th colspan="4" class="grp">Full plan</th></tr>
      <tr><th class="num">Trades</th><th class="num">Win rate</th><th class="num">Avg return</th><th class="num">Trades</th><th class="num">Win rate</th><th class="num">Avg return</th><th class="num">Avg days</th></tr>
    </thead><tbody>${Object.entries(s.ipo_groups).map(row).join("")}</tbody></table></div>
    <h3 class="sect">Lock-in expiry study <small class="muted">(every NSE IPO in the data; returns minus the Nifty over the same days)</small></h3>
    <div class="tablewrap"><table><thead><tr><th>Unlock</th><th class="num">Events</th><th class="num">10 days before</th>
      <th class="num">10 days after (avg)</th><th class="num">after (median)</th><th class="num">% that fell after</th></tr></thead>
      <tbody>${Object.values(U).map(u => `<tr><td>${esc(u.label)}</td><td class="num">${u.events}</td>
        <td class="num ${cls(u.before_avg)}">${pct(u.before_avg)}</td><td class="num ${cls(u.after_avg)}"><b>${pct(u.after_avg)}</b></td>
        <td class="num ${cls(u.after_median)}">${pct(u.after_median)}</td><td class="num">${(u.after_down_share * 100).toFixed(0)}%</td></tr>`).join("")}</tbody></table></div>`;
}

/* ---------- Learn: live numbers from the latest backtest ---------- */
async function fillLearnResults() {
  let b;
  try { b = BT || await api("/api/backtest"); } catch (e) { return; }
  const s = b && b.summary;
  if (!s || !s.ipo_groups) return;
  const G = s.ipo_groups;
  const tbl = (keys, note) => {
    const rows = keys.filter(k => G[k] && G[k].plan).map(k => {
      const p = G[k].plan, a = G[k].simple;
      return `<tr><td>${esc(k)}</td><td class="num">${p.trades || 0}</td><td class="num">${p.trades ? (p.win_rate * 100).toFixed(0) + "%" : "–"}</td>
        <td class="num ${cls(p.avg_return)}"><b>${p.trades ? pct(p.avg_return) : "–"}</b></td>
        <td class="num ${cls(a.avg_return)}">${a.trades ? pct(a.avg_return) : "–"}</td></tr>`;
    }).join("");
    return `<h4>Measured in the backtest (${esc(b.run_at)})</h4><table><tr><th>Group</th><th>Trades (plan)</th><th>Win rate</th><th>Avg / trade (plan)</th><th>Simple rule</th></tr>${rows}</table>
      ${note ? `<p class="muted">${note}</p>` : ""}`;
  };
  const U = s.unlock_study || {};
  const ul = $("#learnUnlock");
  if (ul && Object.keys(U).length) ul.innerHTML = `<h4>Measured: price vs Nifty around every unlock</h4><table><tr><th>Unlock</th><th>Events</th><th>10 days before</th><th>10 days after</th><th>% that fell after</th></tr>
    ${Object.values(U).map(u => `<tr><td>${esc(u.label)}</td><td class="num">${u.events}</td><td class="num ${cls(u.before_avg)}">${pct(u.before_avg)}</td>
      <td class="num ${cls(u.after_avg)}"><b>${pct(u.after_avg)}</b></td><td class="num">${(u.after_down_share * 100).toFixed(0)}%</td></tr>`).join("")}</table>
    <p class="muted">Returns are minus the Nifty over the same days, so a falling market isn't blamed on the unlock.</p>`;
  const el = $("#learnEarly");
  if (el) el.innerHTML = tbl(["Listing-day high: real NSE IPO", "Listing-day high: other new listing (SME move, demerger…)", "First-week high: real NSE IPO",
    "First-week high: other new listing (SME move, demerger…)", "First-week high + volume ≥1.4x", "Issue-price reclaim"],
    "Small samples (two years of listings): treat these as a guide, not a promise.");
  const dl = $("#learnDecide");
  if (dl) dl.innerHTML = tbl(["IPO Base: real NSE IPO", "IPO Base: other new listing (SME move, demerger…)", "Listing-day high", "First-week high",
    "90-day anchor unlock within 14 days after buying", "30-day anchor unlock within 14 days after buying", "No unlock in next 14 days",
    "QIB ≥50x", "QIB 10–50x", "QIB 3–10x", "QIB <3x", "Bought above issue price", "Bought below issue price"],
    "Every fact here was known on the day of the trade, so there is no hindsight in these numbers.");
}
const _renderLearn0 = renderLearn;
renderLearn = function () { const first = !learnDone; _renderLearn0(); if (first) fillLearnResults(); };
