/* Back navigation: every tab change and every stock opened becomes a browser-history step.
   The ← Back button (top bar and chart header) and the browser's own back button both work. */
const NAV = {silent: false, n: 0};
const VIEW_NAME = {scanner: "Scanner", chart: "Chart", trades: "My Trades", backtest: "Backtest",
                   s1: "Strategy 1", s2: "Strategy 2", learn: "Learn"};
const curView = () => ($(".view.active")?.id || "view-scanner").replace("view-", "");

function navPush(state, hash, y = window.scrollY) {
  if (NAV.silent) return;
  const cur = history.state || {};
  if (cur.view === state.view && cur.sym === state.sym) return;        // same page: no new step
  history.replaceState({...cur, y}, "");                  // remember where you were on this page
  state.n = (cur.n || 0) + 1;
  state.from = cur.sym ? cur.sym : VIEW_NAME[cur.view] || "";
  history.pushState(state, "", hash);
  navButtons();
}

const _showNav = show;
show = function (view) {
  const y = window.scrollY;                              // position on the page we are leaving
  _showNav(view);
  if (view !== "chart" || !STOCK) navPush({view}, `#${view}`, y);
  else navPush({view, sym: STOCK.symbol}, `#chart/${STOCK.symbol}`, y);
};

const _openNav = openStock;
openStock = async function (sym, focusDate) {
  const S = String(sym).toUpperCase();
  const was = NAV.silent, y = window.scrollY;
  NAV.silent = true;                                     // openStock calls show("chart") itself: one step only
  const p = _openNav(sym, focusDate);
  NAV.silent = was;
  navPush({view: "chart", sym: S, d: focusDate || null}, `#chart/${encodeURIComponent(S)}`, y);
  return p;
};

/* links written as href="#" are buttons, not page changes */
document.addEventListener("click", e => { if (e.target.closest?.('a[href="#"]')) e.preventDefault(); }, true);

function fromHash() {
  const [v, sym] = decodeURIComponent(location.hash.slice(1)).split("/");
  if (v === "chart" && sym) return {view: "chart", sym: sym.toUpperCase()};
  return {view: VIEW_NAME[v] && v !== "chart" ? v : "scanner"};
}

window.addEventListener("popstate", async e => {
  const st = e.state || fromHash();           // no saved state: the address was typed or edited by hand
  NAV.silent = true;
  try {
    if (st.sym) { if (!(STOCK && STOCK.symbol === st.sym && curView() === "chart")) await openStock(st.sym, st.d || undefined); else show("chart"); }
    else show(st.view || "scanner");
  } finally { NAV.silent = false; }
  navButtons();
  if (st.y != null) setTimeout(() => window.scrollTo(0, st.y), 60);   // back to the same place on the page
});

function navButtons() {
  const st = history.state || {};
  const can = (st.n || 0) > 0;
  const b = $("#navBack");
  b.disabled = !can;
  b.title = can ? `Back to ${st.from || "the previous page"}` : "Nothing to go back to";
  const cb = $("#chartBack");
  if (cb) { cb.classList.toggle("hidden", !can); cb.textContent = `← Back${st.from ? " to " + st.from : ""}`; }
}

/* buttons */
(function () {
  const b = document.createElement("button");
  b.id = "navBack"; b.className = "navback"; b.textContent = "← Back"; b.disabled = true;
  b.onclick = () => history.back();
  $(".top nav").before(b);
  const cb = document.createElement("button");
  cb.id = "chartBack"; cb.className = "chartback hidden";
  cb.onclick = () => history.back();
  $(".stockhead")?.prepend(cb);
})();

/* first load: open what the address says (#s1, #chart/ANJALILAB, ...) so links can be shared and reloads keep the page */
(function () {
  const st = location.hash ? fromHash() : null;
  history.replaceState({view: "scanner", n: 0}, "", location.pathname + location.search);
  if (!st) return;
  if (st.sym) openStock(st.sym);
  else if (st.view !== "scanner") show(st.view);
})();
