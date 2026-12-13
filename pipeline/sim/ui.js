/* Page code for the mini-simulator: drawing, controls, live counters. Engine: core.js (window.MiniSim). */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const COL = { G: "#1f9d3a", g: "#8fd18f", y: "#e0b000", r: "#c0392b", s: "#c0392b" };
  let data, sim, plan, running = false, speed = 5, acc = 0, last = 0, zoomLight = null;

  function planFromControls() {
    const base = data.plans[$("ms-plan").value] || data.plans["county-current"];
    if (!$("ms-custom").checked) return base;
    const C = +$("ms-cycle").value, share = +$("ms-share").value / 100, lights = {};
    for (const l of data.lights) {
      const L = data.timing[l.id].L, gmin = data.model.g_min;
      const g = Math.min(Math.max(share * (C - L), gmin), C - L - gmin);
      lights[l.id] = { g_main: g, offset: (base.lights[l.id].offset / base.C) * C };
    }
    return { label: "Custom", C, lights };
  }

  function reset() {
    plan = planFromControls();
    try { sim = new MiniSim.Sim(data, plan, +$("ms-seed").value || 1); $("ms-err").textContent = ""; }
    catch (e) { $("ms-err").textContent = "This timing is not possible: " + e.message; sim = null; }
    draw(); stats();
  }

  /* ---------- drawing ---------- */
  function drawOverview() {
    const c = $("ms-overview"), x = c.getContext("2d"), W = c.width, H = c.height, L = data.lights;
    const tot = L[L.length - 1].s + data.geometry.end_len, ys = (s) => 24 + (s * (H - 48)) / tot, cx = 105, k = 60 / data.geometry.side_len;
    x.fillStyle = "#fff"; x.fillRect(0, 0, W, H);
    x.strokeStyle = "#bbb"; x.lineWidth = 12; x.beginPath(); x.moveTo(cx, ys(0)); x.lineTo(cx, ys(tot)); x.stroke();
    for (const l of L) { x.beginPath(); x.moveTo(cx - 64, ys(l.s)); x.lineTo(cx + 64, ys(l.s)); x.stroke(); }
    x.fillStyle = "#000"; x.font = "12px Times New Roman"; x.textAlign = "left";
    L.forEach((l, i) => { x.fillText(`${i + 1}. ${l.name}`, cx + 68, ys(l.s) + 4);
      if (sim) { x.fillStyle = COL[sim.signal(l.id, "SB_T", sim.t)] || COL.r; x.fillRect(cx - 9, ys(l.s) - 14, 5, 5);
        x.fillStyle = COL[sim.signal(l.id, "NB_T", sim.t)] || COL.r; x.fillRect(cx + 4, ys(l.s) + 9, 5, 5); x.fillStyle = "#000"; } });
    x.fillText("N ↑", 8, 16);
    if (!sim) return;
    for (const key in sim.links) {
      const lk = sim.links[key], l = L[lk.i];
      for (const ln of lk.lanes) for (const v of ln) {
        let px, py;
        if (lk.dir === "SB") { px = cx - 3; py = ys(l.s - lk.len + v.pos); }
        else if (lk.dir === "NB") { px = cx + 3; py = ys(l.s + lk.len - v.pos); }
        else if (lk.dir === "EB") { px = cx - (lk.len - v.pos) * k; py = ys(l.s) + 3; }
        else { px = cx + (lk.len - v.pos) * k; py = ys(l.s) - 3; }
        x.fillStyle = v.v < 0.5 ? "#c0392b" : "#000"; x.fillRect(px - 1.5, py - 1.5, 3, 3);
      }
    }
  }

  function drawZoom() {
    const c = $("ms-zoom"), x = c.getContext("2d"), W = c.width, H = c.height, z = 2.2, w = 3.2, cx = W / 2, cy = H / 2;
    const li = data.lights.findIndex((l) => l.id === zoomLight), l = data.lights[li];
    x.fillStyle = "#fff"; x.fillRect(0, 0, W, H);
    const A = l.approaches, hi = 14;
    const wid = (d) => (A[d].nt + 1) * w;
    x.fillStyle = "#d9d9d9";
    const nsW = (wid("SB") + wid("NB")) * z, ewW = (wid("EB") + wid("WB")) * z;
    x.fillRect(cx - wid("SB") * z, 0, nsW, H); x.fillRect(0, cy - wid("WB") * z, W, ewW);
    x.strokeStyle = "#fff"; x.lineWidth = 1; x.setLineDash([6, 6]);
    x.beginPath(); x.moveTo(cx, 0); x.lineTo(cx, cy - hi * z); x.moveTo(cx, cy + hi * z); x.lineTo(cx, H);
    x.moveTo(0, cy); x.lineTo(cx - hi * z, cy); x.moveTo(cx + hi * z, cy); x.lineTo(W, cy); x.stroke(); x.setLineDash([]);
    // where a car sits on screen: distance from the stop line (dist), lane offset from the centre line (off, metres)
    const place = (dir, dist, off) => {
      const d = (dist + hi) * z, o = off * z;
      if (dir === "SB") return [cx - o, cy - d, 0]; if (dir === "NB") return [cx + o, cy + d, 0];
      if (dir === "EB") return [cx - d, cy + o, 1]; return [cx + d, cy - o, 1];
    };
    const laneOff = (lk, k) => (k === lk.nt ? 0.5 * w : (lk.nt - k + 0.5) * w);
    if (sim) {
      const L = data.lights;
      const drawCar = (dir, dist, off, v) => {
        const [px, py, horiz] = place(dir, dist, off); if (px < -10 || px > W + 10 || py < -10 || py > H + 10) return;
        x.fillStyle = v.v < 0.5 ? "#c0392b" : "#111";
        if (horiz) x.fillRect(px - 2.5 * z, py - 1 * z, 5 * z, 2 * z); else x.fillRect(px - 1 * z, py - 2.5 * z, 2 * z, 5 * z);
      };
      for (const d of ["NB", "SB", "EB", "WB"]) {
        const lk = sim.links[l.id + "_" + d];
        lk.lanes.forEach((ln, k) => ln.forEach((v) => drawCar(d, lk.len - v.pos, laneOff(lk, k), v)));
        // signal heads at the stop line: left, through
        ["L", "T"].forEach((m, j) => { const st = sim.signal(l.id, d + "_" + m, sim.t);
          const [px, py, horiz] = place(d, -1.5, (m === "L" ? 0.5 : 1.5 + j * 0) * w + (m === "T" ? 0 : 0));
          x.fillStyle = COL[st] || COL.r; if (horiz) x.fillRect(px - 1.5, py - 3, 3, 6); else x.fillRect(px - 3, py - 1.5, 6, 3); });
      }
      // cars that just left this intersection on Big Bend (they are on the next light's approach)
      if (li + 1 < L.length) { const lk = sim.links[L[li + 1].id + "_SB"]; lk.lanes.forEach((ln, k) => ln.forEach((v) => { if (v.pos < 160) drawCar("NB", -2 * hi - v.pos, -laneOff(lk, k), v); })); }
      if (li - 1 >= 0) { const lk = sim.links[L[li - 1].id + "_NB"]; lk.lanes.forEach((ln, k) => ln.forEach((v) => { if (v.pos < 160) drawCar("SB", -2 * hi - v.pos, -laneOff(lk, k), v); })); }
    }
    x.fillStyle = "#000"; x.font = "14px Times New Roman"; x.textAlign = "left";
    x.fillText(`${li + 1}. Big Bend & ${l.name}`, 8, 18); x.font = "12px Times New Roman";
    x.fillText("Big Bend ↑ N", cx + nsW / 2 + 4, 34); x.fillText(l.cross, 8, cy - wid("WB") * z - 6);
    x.fillText("■ moving   ", 8, H - 10); x.fillStyle = "#c0392b"; x.fillText("■ stopped", 70, H - 10);
  }

  function draw() { drawOverview(); drawZoom(); }

  function clock(t) {
    const W = data.meta.warmup_s, sec = Math.max(0, t - W), base = 17 * 3600 + sec - (t < W ? (W - t) : 0);
    const h = Math.floor(base / 3600), m = Math.floor((base % 3600) / 60), s = Math.floor(base % 60);
    return `${((h + 11) % 12) + 1}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")} PM`;
  }

  function stats() {
    if (!sim) return;
    const W = data.meta.warmup_s, meas = Math.max(0, sim.t - W), hrs = meas / 3600;
    $("ms-clock").textContent = clock(sim.t) + (sim.t < W ? " (warming up: the road fills before 5:00 PM)" : "");
    $("ms-cars").textContent = sim.vehicles();
    const wait = Object.values(sim.pending).reduce((a, q) => a + q.length, 0);
    $("ms-waiting").textContent = wait;
    $("ms-delay").textContent = hrs > 0.02 ? ((sim.stats.loss + sim.stats.waitEnter) / 3600 / hrs).toFixed(0) : "–";
    $("ms-trips").textContent = hrs > 0.02 ? (sim.stats.trips / hrs).toFixed(0) : "–";
    $("ms-plan-label").textContent = plan.label + ` · cycle ${plan.C.toFixed(0)} s`;
  }

  function frame(ts) {
    if (running && sim) {
      acc += ((ts - last) / 1000) * speed; let n = 0;
      while (acc >= 1 && n < 400) { sim.step(sim.t >= data.meta.warmup_s); acc -= 1; n++; }
      if (sim.t >= data.meta.warmup_s + data.meta.measure_s) running = false;
      draw(); stats();
    }
    last = ts; requestAnimationFrame(frame);
  }

  function runFull() {
    const p = planFromControls(); const btn = $("ms-full"); btn.disabled = true; btn.textContent = "Running…";
    setTimeout(() => {
      try {
        const seeds = [1, 2, 3], r = seeds.map((s) => MiniSim.runHeadless(data, p, s));
        const m = r.reduce((a, x) => a + x.delay, 0) / r.length;
        const sumo = p.sumo_delay ? p.sumo_delay.toFixed(0) : "not run in SUMO";
        const row = document.createElement("tr");
        row.innerHTML = `<td>${p.label}</td><td>${p.C.toFixed(0)}</td><td>${m.toFixed(0)}</td><td>${sumo}</td>`;
        $("ms-results").appendChild(row); $("ms-results-wrap").hidden = false;
      } catch (e) { $("ms-err").textContent = "This timing is not possible: " + e.message; }
      btn.disabled = false; btn.textContent = "Run the full hour instantly";
    }, 30);
  }

  function init(d) {
    data = d; zoomLight = data.lights[data.lights.length - 1].id;
    const sel = $("ms-plan"); for (const [k, p] of Object.entries(data.plans)) { const o = document.createElement("option"); o.value = k; o.textContent = p.label; sel.appendChild(o); }
    const zs = $("ms-zoomsel"); data.lights.forEach((l, i) => { const o = document.createElement("option"); o.value = l.id; o.textContent = `${i + 1}. ${l.name}`; zs.appendChild(o); });
    zs.value = zoomLight;
    const syncCustom = () => { const on = $("ms-custom").checked; $("ms-cycle").disabled = !on; $("ms-share").disabled = !on;
      $("ms-cycle-v").textContent = $("ms-cycle").value + " s"; $("ms-share-v").textContent = $("ms-share").value + "%"; };
    ["ms-plan", "ms-custom", "ms-cycle", "ms-share", "ms-seed"].forEach((id) => $(id).addEventListener("input", () => { syncCustom(); reset(); }));
    zs.addEventListener("input", () => { zoomLight = zs.value; draw(); });
    $("ms-play").addEventListener("click", () => { running = !running; $("ms-play").textContent = running ? "Pause" : "Play"; });
    $("ms-reset").addEventListener("click", () => { running = false; $("ms-play").textContent = "Play"; reset(); });
    $("ms-skip").addEventListener("click", () => { if (!sim) return; while (sim.t < data.meta.warmup_s) sim.step(false); draw(); stats(); });
    document.querySelectorAll("[data-speed]").forEach((b) => b.addEventListener("click", () => {
      speed = +b.dataset.speed; document.querySelectorAll("[data-speed]").forEach((x) => x.classList.toggle("on", x === b)); }));
    $("ms-full").addEventListener("click", runFull);
    syncCustom(); reset(); requestAnimationFrame(frame);
    if (location.hash === "#demo" && sim) { while (sim.t < data.meta.warmup_s + 1800) sim.step(sim.t >= data.meta.warmup_s); draw(); stats(); }
  }

  fetch("sim/data.json").then((r) => r.json()).then(init).catch((e) => { $("ms-err").textContent = "Could not load the simulator data: " + e; });
})();
