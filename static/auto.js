/* Automatic daily update: shows when data was last updated, the next run (3:50 pm IST, Mon–Fri),
   and a live banner while an update is running. Reloads the scan and strategies when it finishes. */
(function () {
  const bar = document.createElement("div");
  bar.id = "autoBar"; bar.className = "autobar hidden";
  $("#view-scanner").prepend(bar);
  let wasRunning = false;

  async function tick() {
    let a;
    try { a = await api("/api/auto"); } catch (e) { return setTimeout(tick, 60000); }
    const j = a.job || {};
    if (j.running) {
      wasRunning = true;
      const what = j.name === "daily" ? "Automatic daily update" : j.name === "strategies" ? "Re-testing strategies" : j.name === "backtest" ? "Backtest" : "Scan";
      bar.className = "autobar";
      bar.innerHTML = `<span class="spin"></span><b>${what} running</b>${j.started ? ` (started ${esc(j.started)})` : ""}
        <span class="muted">${esc(a.last_line || "")}</span><span class="spacer"></span><span class="muted">You can keep using the site. The old data shows until it finishes.</span>`;
      return setTimeout(tick, 4000);
    }
    if (wasRunning) {                        // just finished: reload fresh data
      wasRunning = false;
      if (typeof STRAT !== "undefined") STRAT = null;
      try { await loadScan(); } catch (e) { /* ignore */ }
      bar.className = "autobar done";
      bar.innerHTML = `✔ <b>Data updated.</b> Last update ${esc(a.last_scan || "")}. Next automatic update: ${esc(a.next_run)}.`;
      setTimeout(() => bar.classList.add("hidden"), 15000);
    } else if (a.due) {
      bar.className = "autobar";
      bar.innerHTML = `<span class="spin"></span>Today's update is about to start automatically (it runs after the market closes, ${esc(a.run_at)}).`;
    } else {
      bar.classList.add("hidden");
    }
    const m = $("#autoMeta");
    if (m) m.textContent = `Updates automatically every weekday at 3:50 pm IST · next: ${a.next_run}${a.last_error ? " · " + a.last_error : ""}`;
    setTimeout(tick, a.due ? 15000 : 120000);
  }

  tick();
})();
