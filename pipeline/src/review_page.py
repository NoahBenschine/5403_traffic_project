"""One local page to review everything built so far -> pipeline/REVIEW.html (regenerated from build/, never hand-edited)."""
import json, re, html, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from common import BUILD, ROOT

REP = BUILD/"report"


def md_to_html(md):
    out, rows = [], []
    def flush():
        if rows:
            head, body = rows[0], [r for r in rows[2:]]
            out.append("<table><thead><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in body) + "</tbody></table>")
            rows.clear()
    for line in md.splitlines():
        if line.startswith("|"):
            rows.append([c.strip() for c in line.strip("|").split("|")])
        else:
            flush()
            if line.startswith("# "):
                continue
            elif line.strip():
                out.append(f"<p>{html.escape(line)}</p>")
    flush()
    return "\n".join(out)


def section(title, body, open_=False):
    return f"<details {'open' if open_ else ''}><summary>{title}</summary><div class='in'>{body}</div></details>"


def main():
    S = json.load(open(BUILD/"results_summary.json"))
    cur = S["county-current"]["delay_mean"]
    best = min(S.items(), key=lambda kv: kv[1]["delay_mean"])
    s1 = json.load(open(BUILD/"study1/summary.json"))
    V = json.load(open(BUILD/"validation.json")); inter = [r for r in V if r["kind"] == "interior"]
    rd = lambda n: (REP/n).read_text() if (REP/n).exists() else ""
    ready = [
        ("Real corridor data (County timing + counts, all 4 lights), verified against printed totals", "ready", "data/measured/, build/report/volumes.md, timing.md"),
        ("Where every number comes from (measured / derived / assumed)", "ready", "build/report/provenance.md"),
        ("SUMO network + traffic demand, checked against counts", "ready", f"validation: {sum(r['geh'] < 5 for r in inter)}/{len(inter)} interior approaches GEH &lt; 5"),
        ("Plan → SUMO pipeline, every plan run with 10 seeds", "ready", "build/results_summary.json, build/report/results.md"),
        ("Baselines: County current (real), equal split, Webster, SUMO coordination", "ready", "plans/"),
        ("Study 1 (simulator-in-the-loop vs formula)", "ready (first full run)", "build/study1/"),
        ("Code package + README rerun (./run_all.sh)", "ready for our part", "pipeline/README.md"),
        ("Michael + Noah's optimizer plugged in", "NOT YET: stand-in used", "src/plans.py::from_their_format, src/to_optimizer.py"),
        ("Group sign-off: corridor switch, model input changes (lost time, capacity), left arrows", "NOT YET", "message the group"),
        ("Written report (8-12 pp): our Data/Setup/Study 1 sections", "NOT YET written", "tables + figures ready to drop in"),
        ("Other members' sections, Contributions lines, final PDF, package email to TA", "NOT YET", "comes after the above"),
    ]
    status_rows = "".join(f"<tr><td>{a}</td><td class='{'ok' if s.startswith('ready') else 'no'}'>{s}</td><td>{w}</td></tr>" for a, s, w in ready)
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Traffic Project Review</title>
<style>
:root{{--bg:#fff;--fg:#111;--mut:#555;--line:#ddd;--ok:#0a7d32;--no:#b3261e;--card:#f6f6f6}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151515;--fg:#eee;--mut:#aaa;--line:#333;--ok:#4cc276;--no:#ff7b72;--card:#1f1f1f}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,Helvetica,Arial,sans-serif;max-width:1050px;margin:24px auto;padding:0 16px}}
h1{{font-size:24px;margin:0}} .sub{{color:var(--mut);margin:2px 0 18px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:14px 0}}
.k{{background:var(--card);padding:12px;border-radius:8px}} .k b{{font-size:22px;display:block}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin:8px 0}} th,td{{border-bottom:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top}}
.ok{{color:var(--ok);font-weight:600}} .no{{color:var(--no);font-weight:600}}
details{{border:1px solid var(--line);border-radius:8px;margin:10px 0}} summary{{cursor:pointer;padding:10px 12px;font-weight:600}}
.in{{padding:0 12px 12px;overflow-x:auto}} img{{max-width:100%;background:#fff;border-radius:6px}}
.figs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}}
</style></head><body>
<h1>CSE 5403 traffic project: our part, review</h1>
<div class="sub">Big Bend Blvd, Forest Park Pkwy → Clayton Rd, PM peak · generated from pipeline/build · not the final report</div>
<div class="kpis">
<div class="k"><b>{cur:.0f}</b>veh-h/h delay, County's current PM timing (simulated)</div>
<div class="k"><b>{best[1]['delay_mean']:.0f}</b>best plan ({best[0]}): {100*(1-best[1]['delay_mean']/cur):.0f}% less delay</div>
<div class="k"><b>{sum(r['geh'] < 5 for r in inter)}/{len(inter)}</b>simulated volumes match County counts (GEH &lt; 5)</div>
<div class="k"><b>{s1['prediction']['spearman']:.2f}</b>formula vs SUMO rank correlation (Study 1, 30 plans)</div>
</div>
<h2>Is it submission-ready?</h2>
<p><b>No.</b> Our technical pieces are done and reproducible; the report and the final package are not written yet, and two things wait on the group.</p>
<table><thead><tr><th>piece</th><th>status</th><th>where</th></tr></thead><tbody>{status_rows}</tbody></table>
<div class="figs"><img src="build/report/results.png" alt="results"><img src="build/report/corridor.png" alt="corridor">
<img src="build/study1/prediction.png" alt="study 1 prediction"><img src="build/study1/convergence.png" alt="study 1 convergence"></div>
{section("Results: every plan (SUMO, 10 seeds)", md_to_html(rd("results.md")), True)}
{section("Validation: simulated vs counted volumes", md_to_html(rd("validation.md")))}
{section("Measured PM volumes and turn shares", md_to_html(rd("volumes.md")))}
{section("County PM timing (from the sheets)", md_to_html(rd("timing.md")))}
{section("Where every number comes from", md_to_html(rd("provenance.md")))}
{section("Study 1 numbers", "<pre>"+html.escape(json.dumps(s1, indent=1))+"</pre>")}
{section("Choices to tell the group", "<ol><li>Simulated network generated from real data (raw OpenStreetMap version jammed on side merges; still available).</li><li>SUMO runs each plan with the County's real phase sequence incl. left arrows, arrows sized to measured left-turn traffic.</li><li><b>Model inputs changed (Michael + Noah to approve):</b> lost time and capacity worked out along the real signal sequence. Switchable back.</li><li>Right turn on red; 90 m left bays (assumed); small mid-block flows for side streets/driveways; design hour 5-6 PM.</li><li>'formula-optimum-standin' is our implementation of their model until signal_opt.py arrives.</li></ol>")}
</body></html>"""
    (ROOT/"REVIEW.html").write_text(page)
    print("wrote", ROOT/"REVIEW.html")


if __name__ == "__main__":
    main()
