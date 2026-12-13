"""Export what the browser mini-simulator needs -> build/site/sim/data.json.

Same sources as the SUMO pipeline: build/corridor.json (measured volumes, turn shares, lanes, spacing, speeds),
build/sumo/demand.json (mid-block balancing flows), data/measured/county_timing.json (County phase sequence),
plans/*.json (the timing plans), build/results_summary.json (SUMO delay per plan, for comparison).
"""
import json, tomllib, datetime, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from common import ROOT, BUILD, corridor
import plans as P

LABELS = {"county-current": "County's current timing (real)", "formula-optimum-standin": "Math model's best (stand-in)",
          "study1-sumo-loop": "Optimized in SUMO (Study 1)", "sumo-coordinated": "SUMO's built-in tool",
          "webster-common": "Webster (common cycle)", "webster-per-light": "Webster (per light)", "equal-split": "Equal split"}
ORDER = ["county-current", "formula-optimum-standin", "study1-sumo-loop", "sumo-coordinated", "webster-common", "equal-split"]


def main():
    cor = corridor(); cfg = tomllib.load(open(ROOT/"config/corridor.toml", "rb"))
    dem = json.load(open(BUILD/"sumo/demand.json")); raw = json.load(open(ROOT/"data/measured/county_timing.json"))
    S = json.load(open(BUILD/"results_summary.json"))
    END, SIDE = 300.0, 200.0
    s = END; lights = []
    for i, l in enumerate(cor["lights"]):
        if i > 0:
            s += cor["links"][i-1]["length_m"]
        A = l["approaches"]
        lights.append(dict(id=l["id"], name=l["name"], cross=l["cross_street"], s=round(s, 1),
                           approaches={d: dict(q=A[d]["q_vph"], L=A[d]["turn_share"]["L"], T=A[d]["turn_share"]["T"], R=A[d]["turn_share"]["R"],
                                               nt=(2 if d in ("NB", "SB") else max(A[d]["lanes"]-1, 1))) for d in A}))
    side_speed = {"Forest Park Parkway": 17.88, "Clayton Road": 15.65}
    timing = {}
    for l in cor["lights"]:
        T = l["timing"]; ph = raw[l["id"]]["phases"]
        timing[l["id"]] = dict(phases={k: dict(movement=v["movement"], yellow=v["yellow"], all_red=v["all_red"] or 0.0,
                                               min_green=v.get("min_green") or 4.0) for k, v in ph.items()},
                               splits=T["splits"], main_phases=T["main_phases"], clearance_main=T["clearance_main_s"], L=T["L_s"],
                               C=T["C_s"], offset_county=T["offset_county_s"])
    plans = {}
    for name in ORDER:
        try:
            p = P.load(name)
        except FileNotFoundError:
            continue
        plans[name] = dict(label=LABELS.get(name, name), C=p["C"],
                           lights={k: dict(g_main=v["g_main"], offset=v["offset_s"]) for k, v in p["lights"].items()},
                           sumo_delay=S.get(name, {}).get("delay_mean"), sumo_sd=S.get(name, {}).get("delay_sd"))
    out = dict(meta=dict(built=datetime.date.today().isoformat(), design_hour=cor["meta"].get("design_hour", "17:00"),
                         warmup_s=dem["warmup_s"], measure_s=dem["measure_s"], right_on_red=cfg.get("sumo", {}).get("right_on_red", True)),
               geometry=dict(end_len=END, side_len=SIDE, bay=cfg.get("network", {}).get("bay_m", 90.0),
                             link_speed=[k["speed_mps"] for k in cor["links"]], side_speed={l["id"]: side_speed.get(l["cross_street"], 13.41) for l in cor["lights"]}),
               lights=lights, balancing=[dict(link=b["link"], dir=b["direction"], vph=b["balance_vph"]) for b in dem["balancing"]],
               timing=timing, plans=plans, model=dict(g_min=cor["params"]["g_min_s"], C_min=cor["params"]["C_min_s"], C_max=cor["params"]["C_max_s"]))
    d = BUILD/"site/sim"; d.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(d/"data.json", "w"), indent=1)
    print(f"wrote sim/data.json: {len(lights)} lights, {len(plans)} plans")


if __name__ == "__main__":
    main()
