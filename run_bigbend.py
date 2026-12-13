import json
import pathlib
import time
import numpy as np
from scipy.optimize import minimize

from linear_maxband import solve_maxband_milp
from non_linear_webster import build_constraints, objective


def load_bigbend_data(json_path="pipeline/build/optimizer_input.json"):
    """
    Loads build/optimizer_input.json and formats arrays for the solvers.
    Maps Big Bend main road [NB, SB] -> cols [0, 1] and cross streets [EB, WB] -> cols [2, 3].
    """
    path = pathlib.Path(json_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Could not find {path}. Run `python3 src/derive.py && python3 src/to_optimizer.py` first."
        )

    data = json.loads(path.read_text())
    lights = data["lights"]
    links = data["links"]
    params = data["params"]

    N = len(lights)
    # Order approaches as [Main_1 (NB), Main_2 (SB), Side_1 (EB), Side_2 (WB)]
    dirs = ["NB", "SB", "EB", "WB"]

    q = np.array([[light["q"][d] for d in dirs] for light in lights], dtype=float)
    s = np.array([[light["s"][d] for d in dirs] for light in lights], dtype=float)
    travel_time = np.array([link["tau_s"] for link in links], dtype=float)

    return {
        "lights": [f"{l['id']} ({l['name']})" for l in lights],
        "N": N,
        "q": q,
        "s": s,
        "travel_time": travel_time,
        "L": float(params["L_s"]),
        "p_platoon": float(params["p"]),
        "g_min": float(params["g_min_s"]),
        "C_min": float(params["C_min_s"]),
        "C_max": float(params["C_max_s"]),
        "x_max": float(params["x_max"]),
    }


def run_bigbend_comparison(json_path="pipeline/build/optimizer_input.json"):
    cfg = load_bigbend_data(json_path)
    N = cfg["N"]
    q, s, travel_time = cfg["q"], cfg["s"], cfg["travel_time"]
    L, p_platoon = cfg["L"], cfg["p_platoon"]
    C_min, C_max, g_min, x_max = cfg["C_min"], cfg["C_max"], cfg["g_min"], cfg["x_max"]

    print("Loaded Big Bend Corridor Data:")
    for idx, name in enumerate(cfg["lights"]):
        print(f"  {idx}: {name:<25} | q [NB,SB,EB,WB] = {q[idx].astype(int)} | s = {s[idx].astype(int)}")
    print(f"  Travel times (s): {travel_time} | Lost time L = {L} s | p_platoon = {p_platoon}\n")

    inputs = (q, s, N, travel_time, L, p_platoon)
    bounds, lin_con = build_constraints(
        q, s, L, C_min=C_min, C_max=C_max, g_min=g_min, x_max=x_max
    )

    # Smart feasible initial guess (proportional splits near C_max)
    y_main = np.maximum(q[:, 0] / s[:, 0], q[:, 1] / s[:, 1])
    y_side = np.maximum(q[:, 2] / s[:, 2], q[:, 3] / s[:, 3])
    alpha = y_main / (y_main + y_side)
    C_init = 120.0
    g_init = np.clip(alpha * (C_init - L), g_min + 1.0, C_init - L - g_min - 1.0)

    # =====================================================================
    # 1. UNCOORDINATED BASELINE (w = 0)
    # =====================================================================
    bounds_unc, _ = build_constraints(
        q, s, L, C_min=C_min, C_max=C_max, g_min=g_min, x_max=x_max
    )
    bounds_unc.ub[N + 1 :] = 0.0

    t0_unc = time.perf_counter()
    res_unc = minimize(
        objective,
        np.concatenate([[C_init], g_init, np.zeros(N)]),
        args=(inputs,),
        method="SLSQP",
        bounds=bounds_unc,
        constraints=[lin_con],
    )
    t_unc = time.perf_counter() - t0_unc

    # =====================================================================
    # 2. LINEAR MILP (MAXBAND)
    # =====================================================================
    C_milp, g_milp, w_milp, t_milp, res_milp = solve_maxband_milp(
        q, s, travel_time, L, C_min=C_min, C_max=C_max, g_min=g_min, x_max=x_max
    )
    delay_milp = objective(np.concatenate([[C_milp], g_milp, w_milp]), inputs)

    # =====================================================================
    # 3. NONLINEAR NLP (MULTI-START SLSQP)
    # =====================================================================
    t0_nlp = time.perf_counter()
    best_nlp = None
    rng = np.random.default_rng(42)

    for _ in range(100):
        C0 = rng.uniform(max(C_min, 90.0), C_max)
        g0 = np.clip(alpha * (C0 - L), g_min + 0.5, C0 - L - g_min - 0.5)
        w0 = rng.uniform(0.0, 1.0, size=N)
        w0[0] = 0.0
        x0 = np.concatenate([[C0], g0, w0])

        res = minimize(
            objective,
            x0,
            args=(inputs,),
            method="SLSQP",
            bounds=bounds,
            constraints=[lin_con],
            options={"maxiter": 500, "ftol": 1e-8},
        )
        if res.success and (best_nlp is None or res.fun < best_nlp.fun):
            best_nlp = res

    t_nlp = time.perf_counter() - t0_nlp

    # =====================================================================
    # 4. SUMMARY & EXPORT-READY TIMING PLAN
    # =====================================================================
    print("=" * 84)
    print("BIG BEND CORRIDOR COMPARISON SUMMARY")
    print("=" * 84)
    print(f"{'Model':<30} | {'Delay (veh-hr/hr)':<20} | {'Solve Time (ms)':<15} | {'Cycle C (s)'}")
    print("-" * 84)
    print(f"{'1. Uncoordinated (w = 0)':<30} | {res_unc.fun:<20.2f} | {t_unc * 1000:<15.2f} | {res_unc.x[0]:.2f}")
    print(f"{'2. Linear MILP (MAXBAND)':<30} | {delay_milp:<20.2f} | {t_milp * 1000:<15.2f} | {C_milp:.2f}")
    if best_nlp is not None:
        C_nlp = best_nlp.x[0]
        g_nlp = best_nlp.x[1 : N + 1]
        w_nlp = best_nlp.x[N + 1 :]
        print(f"{'3. Nonlinear NLP (SLSQP)':<30} | {best_nlp.fun:<20.2f} | {t_nlp * 1000:<15.2f} | {C_nlp:.2f}")
        print("-" * 84)
        print("\nOptimal NLP Plan (for plans.py / SUMO):")
        print(f"  Cycle C:        {C_nlp:.2f} s")
        print(f"  Big Bend green: {np.round(g_nlp, 2)} s")
        print(f"  Offsets (s):    {np.round(w_nlp * C_nlp, 2)} s")
    else:
        print("3. Nonlinear NLP (SLSQP)       | FAILED TO CONVERGE (check feasibility / x_max)")


if __name__ == "__main__":
    run_bigbend_comparison()