import time
import numpy as np
from scipy.optimize import minimize

from linear_maxband import solve_maxband_milp
from non_linear_webster import build_constraints, objective


def run_comparison():
    # =====================================================================
    # 1. CORRIDOR INPUT DATA (4-Intersection Arterial)
    # =====================================================================
    N = 4
    L = 8.0          # Lost time per cycle (seconds)
    p_platoon = 0.7  # Fraction of main-street arrivals in platoons

    # Arrival flows q (veh/hr) for [EB, WB, NB, SB] at each intersection
    q = np.array([
        [850, 700, 250, 220],
        [900, 750, 300, 280],
        [880, 800, 200, 240],
        [820, 780, 260, 230],
    ], dtype=float)

    # Saturation flows s (veh/hr) for [EB, WB, NB, SB]
    s = np.full((N, 4), 1800.0)

    # Travel times between adjacent intersections (length N - 1)
    travel_time = np.array([28.0, 32.0, 25.0])

    inputs = (q, s, N, travel_time, L, p_platoon)
    bounds, lin_con = build_constraints(q, s, L)

    # =====================================================================
    # 2. MODEL A: UNCOORDINATED BASELINE (w = 0)
    # =====================================================================
    bounds_unc, _ = build_constraints(q, s, L)
    bounds_unc.ub[N + 1 :] = 0.0  # Lock all offsets to 0

    t0_unc = time.perf_counter()
    res_unc = minimize(
        objective,
        np.concatenate([[100.0], np.full(N, 50.0), np.zeros(N)]),
        args=(inputs,),
        method="SLSQP",
        bounds=bounds_unc,
        constraints=[lin_con],
    )
    t_unc = time.perf_counter() - t0_unc

    C_unc = res_unc.x[0]
    g_unc = res_unc.x[1 : N + 1]
    w_unc = res_unc.x[N + 1 :]

    # =====================================================================
    # 3. MODEL B: LINEAR MILP (MAXBAND)
    # =====================================================================
    C_milp, g_milp, w_milp, t_milp, res_milp = solve_maxband_milp(
        q, s, travel_time, L
    )
    # Evaluate the MILP timings on the true nonlinear corridor delay function
    x_milp = np.concatenate([[C_milp], g_milp, w_milp])
    delay_milp = objective(x_milp, inputs)

    b_eb_sec = res_milp.x[1] * C_milp
    b_wb_sec = res_milp.x[2] * C_milp

    print("=" * 60)
    print("LINEAR MILP (MAXBAND) SOLUTION")
    print("=" * 60)
    print(f"Solver Status:       {res_milp.message}")
    print(f"Solve Time:          {t_milp * 1000:.2f} ms")
    print(f"True Corridor Delay: {delay_milp:.2f} car-hours/hr")
    print(f"Optimal Cycle C:     {C_milp:.2f} s")
    print(f"Main Green Splits g: {np.round(g_milp, 2)} s")
    print(f"Offsets (seconds):   {np.round(w_milp * C_milp, 2)} s")
    print(f"Green Bandwidths:    EB = {b_eb_sec:.2f} s | WB = {b_wb_sec:.2f} s\n")

    # =====================================================================
    # 4. MODEL C: NONLINEAR NLP (MULTI-START WEBSTER + PLATOON DELAY)
    # =====================================================================
    t0_nlp = time.perf_counter()
    best_nlp = None
    rng = np.random.default_rng(42)

    for _ in range(100):
        w0 = rng.uniform(0.0, 1.0, size=N)
        w0[0] = 0.0
        x0 = np.concatenate([[100.0], np.full(N, 55.0), w0])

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

    C_nlp = best_nlp.x[0]
    g_nlp = best_nlp.x[1 : N + 1]
    w_nlp = best_nlp.x[N + 1 :]

    print("=" * 60)
    print("NONLINEAR NLP (WEBSTER + PLATOON DELAY) SOLUTION")
    print("=" * 60)
    print(f"Solver Status:       {best_nlp.message}")
    print(f"Solve Time (10 runs):{t_nlp * 1000:.2f} ms")
    print(f"True Corridor Delay: {best_nlp.fun:.2f} car-hours/hr")
    print(f"Optimal Cycle C:     {C_nlp:.2f} s")
    print(f"Main Green Splits g: {np.round(g_nlp, 2)} s")
    print(f"Offsets (seconds):   {np.round(w_nlp * C_nlp, 2)} s\n")

    # =====================================================================
    # 5. SIDE-BY-SIDE SUMMARY TABLE
    # =====================================================================
    delay_saved_vs_unc = ((res_unc.fun - best_nlp.fun) / res_unc.fun) * 100.0
    delay_saved_vs_milp = ((delay_milp - best_nlp.fun) / delay_milp) * 100.0

    print("=" * 84)
    print("MODEL COMPARISON SUMMARY")
    print("=" * 84)
    print(f"{'Model':<30} | {'True Delay (veh-hr/hr)':<22} | {'Solve Time (ms)':<15} | {'Cycle C (s)'}")
    print("-" * 84)
    print(f"{'1. Uncoordinated (w = 0)':<30} | {res_unc.fun:<22.2f} | {t_unc * 1000:<15.2f} | {C_unc:.2f}")
    print(f"{'2. Linear MILP (MAXBAND)':<30} | {delay_milp:<22.2f} | {t_milp * 1000:<15.2f} | {C_milp:.2f}")
    print(f"{'3. Nonlinear NLP (SLSQP)':<30} | {best_nlp.fun:<22.2f} | {t_nlp * 1000:<15.2f} | {C_nlp:.2f}")
    print("-" * 84)
    print(f"NLP Delay Reduction vs. Uncoordinated: {delay_saved_vs_unc:.2f}%")
    print(f"NLP Delay Reduction vs. Linear MILP:   {delay_saved_vs_milp:.2f}%")


if __name__ == "__main__":
    run_comparison()