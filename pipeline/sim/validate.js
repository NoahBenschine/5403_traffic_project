// Run every plan through the mini-simulator (warm-up + measured hour, several seeds) and compare with SUMO.
// Usage: node sim/validate.js [seeds]   -> build/site/sim/validation.json
const path = require("path"), fs = require("fs");
const S = require("./core.js");
const ROOT = path.join(__dirname, "..");
const data = JSON.parse(fs.readFileSync(path.join(ROOT, "build/site/sim/data.json")));
const seeds = +(process.argv[2] || 5), rows = [];
for (const [name, p] of Object.entries(data.plans)) {
  const res = [];
  for (let s = 1; s <= seeds; s++) res.push(S.runHeadless(data, p, s));
  const m = res.reduce((a, r) => a + r.delay, 0) / seeds;
  const sd = Math.sqrt(res.reduce((a, r) => a + (r.delay - m) ** 2, 0) / Math.max(seeds - 1, 1));
  rows.push({ plan: name, label: p.label, mini: m, mini_sd: sd, sumo: p.sumo_delay, trips: res.reduce((a, r) => a + r.trips, 0) / seeds });
  console.log(`${name.padEnd(24)} mini ${m.toFixed(1).padStart(6)} ± ${sd.toFixed(1).padStart(4)}   SUMO ${p.sumo_delay.toFixed(1).padStart(6)}   trips/h ${(rows.at(-1).trips).toFixed(0)}`);
}
const rank = (k) => { const o = [...rows].sort((a, b) => a[k] - b[k]).map((r) => r.plan); return Object.fromEntries(o.map((p, i) => [p, i + 1])); };
const rm = rank("mini"), rs = rank("sumo"); const n = rows.length;
const d2 = rows.reduce((a, r) => a + (rm[r.plan] - rs[r.plan]) ** 2, 0); const spearman = 1 - (6 * d2) / (n * (n * n - 1));
rows.forEach((r) => { r.rank_mini = rm[r.plan]; r.rank_sumo = rs[r.plan]; });
fs.writeFileSync(path.join(ROOT, "build/site/sim/validation.json"), JSON.stringify({ seeds, spearman, rows }, null, 1));
console.log("rank agreement (Spearman):", spearman.toFixed(2));
