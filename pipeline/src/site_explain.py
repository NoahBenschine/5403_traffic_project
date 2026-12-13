"""Short explanations for the public page: one collapsible "Explain" block per section.
Direct and concise by request. Numbers are filled in from the current results. site_page.py inserts each block under its heading.
"""

EXPLAIN = {
"summary": """
<p><b>Question:</b> can the four lights on Big Bend Blvd be timed so drivers wait less at evening rush hour?</p>
<p><b>Split:</b> Michael + Noah build the math model and optimizer. Gabriel + Diego get real data, simulate the street, and test every timing.</p>
<p><b>Delay</b> = total time all drivers lose at the lights in one hour (veh-h/h). Today's County timing: {cur:.0f}. Best found: {sl:.0f}.</p>
<p><b>Status:</b> data, simulation and tests done. Report and the group's own optimizer still to come.</p>""",

"1": """
<p>The four intersections we study, the traffic at each, and the distance between them.</p>
<p>Lights this close affect each other: timed well, cars from one light arrive on green at the next.</p>
<p><b>Terms:</b> NB/SB/EB/WB = northbound/southbound/eastbound/westbound. Approach = traffic arriving from one direction. τ = drive time between lights.</p>""",

"2": """
<p>The County emailed one document per light: the light's timing settings and hand-counted traffic (direction and turn of every car).</p>
<p>Scanned count sheets were typed in, then checked by program against the sheet totals. Everything matched.</p>
<p>Every number is tagged <b>measured</b> (real source), <b>derived</b> (calculated from measured) or <b>assumed</b> (textbook value).</p>
<p><b>Terms:</b> L/T/R = share turning left/straight/right. Cycle = one full round of a light (120 s here). Split = seconds a phase gets. Offset = how the lights' cycles are staggered. Lost time = seconds per cycle spent on yellow and all-red.</p>""",

"3": """
<p><b>Workflow:</b></p>
<ol>
<li>Read and check the County documents.</li>
<li>Build one data file, every number tagged with its source.</li>
<li>Give the math team its input.</li>
<li>Build the virtual street (lights, lanes, distances, speed limits).</li>
<li>Add traffic matching the real counts.</li>
<li>Prepare timing plans: County, textbook methods, optimized.</li>
<li>Simulate each plan; measure delay.</li>
<li>Check the simulation against the counts.</li>
<li>Produce tables, charts and this site.</li>
</ol>
<p>One command reruns all of it (~2 min).</p>
<p><b>Model:</b> chooses cycle length, Big Bend's green time, and offsets to minimize total delay, within limits (60–150 s cycle, minimum green, no road over 90% full). Michael + Noah's part.</p>
<p><b>Simulation:</b> SUMO, a traffic simulator that moves every car individually. Each plan runs 10 times (random arrivals) and is averaged; 15 min warm-up, then one measured hour. Lights run the County's real sequence including left arrows; right turn on red allowed; small flows between lights stand in for side streets.</p>
<p><b>Where it runs:</b> Gabriel's laptop (<code>pipeline/</code> folder). This site only displays results.</p>""",

"4": """
<p>Simulated car counts vs the County's real counts.</p>
<p>The test is the six points between lights, where the simulation must produce the right traffic on its own.</p>
<p><b>Result:</b> {ok} of {n_inter} match (GEH under 5, the standard threshold). The simulation reproduces the real street.</p>""",

"5": """
<p>Every timing plan, ranked by delay.</p>
<ul>
<li><b>study1-sumo-loop</b> ({sl:.0f}): best timing found by searching inside the simulation.</li>
<li><b>formula-optimum-standin</b> ({fo:.0f}): the math model's best (our stand-in for Michael + Noah's code).</li>
<li><b>sumo-coordinated</b>: SUMO's built-in timing tool.</li>
<li><b>webster</b>: 1958 textbook formula.</li>
<li><b>county-current</b> ({cur:.0f}): what runs on Big Bend today.</li>
<li><b>equal-split</b>: equal green for both streets (naive baseline).</li>
</ul>
<p><b>Columns:</b> vs County = % change from today (negative is better). Stops/veh = average stops per car. Throughput = cars served (same for all plans, so the comparison is fair).</p>
<p><b>Result:</b> the model's timing cuts delay {pct_fo:.0f}% vs today. Provisional until Michael + Noah's code is plugged in.</p>""",

"6": """
<p>Two ways to find a timing: the <b>formula</b> (~1 s, simplified) vs <b>searching inside the simulation</b> (~7 min, realistic).</p>
<p><b>Left chart:</b> 30 random timings. If the formula judged like the simulation, the dots would form a rising line. They don't (Spearman {rho:.2f}; 1 = perfect agreement).</p>
<p><b>Right chart:</b> the simulation search improving, then levelling off.</p>
<p><b>Result:</b> the formula gets close fast but can't reliably rank timings. Simulation search finds ~5% better timings at ~300× the compute.</p>""",

"7": """
<p>The files passed between our part and Michael + Noah's: we send traffic data; they send back timings; we simulate them.</p>
<p>If their format differs, one small file changes.</p>""",

"8": """
<p>Choices that affect the report's claims. The group should agree.</p>
<ol>
<li><b>Real lost time and capacity</b> (21–27 s per cycle, from the County's sequence) fed to the model. Needed for its timings to work. Michael + Noah to approve.</li>
<li><b>Left-turn arrows:</b> all four real lights have them. Revisit "future work".</li>
<li><b>Simplified virtual street:</b> the full map jammed the simulation; we built a clean one from real distances and lanes.</li>
<li><b>Assumptions</b> where nothing was measured (e.g. left-turn lane length), all labelled.</li>
</ol>""",

"9": """
<p><b>Done:</b> data, simulation, testing, Study 1.</p>
<p><b>Open:</b> Michael + Noah's optimizer, group sign-off on section 8, our report sections, final report and submission.</p>""",

"10": """
<p>The commands the grader uses to rerun everything from the original County documents.</p>
<p><b>Appendix:</b> the source of every number (measured / derived / assumed, with evidence).</p>""",
}


def block(key, **vals):
    return ('<details class="explain"><summary>Explain this section</summary><div class="exp">'
            + EXPLAIN[key].format(**vals) + "</div></details>")
