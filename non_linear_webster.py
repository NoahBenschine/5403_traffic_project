import numpy as np
from scipy.optimize import Bounds, LinearConstraint, minimize


def build_constraints(q, s, L, C_min=60.0, C_max=150.0, g_min=10.0, x_max=0.9):
    """
    q, s: NumPy arrays of shape (N, 4) in vehicles/hour [EB, WB, NB, SB]
    L: total lost time per cycle (seconds)
    """
    N = q.shape[0]
    num_vars = 1 + 2 * N  # [C, g_0..g_{N-1}, w_0..w_{N-1}]

    # 1. BOX BOUNDS
    var_lb = np.zeros(num_vars)
    var_ub = np.zeros(num_vars)

    var_lb[0] = C_min
    var_ub[0] = C_max

    var_lb[1 : N + 1] = g_min
    var_ub[1 : N + 1] = C_max - L - g_min

    var_lb[N + 1 :] = 0.0
    var_ub[N + 1 :] = 1.0 - 1e-6
    var_ub[N + 1] = 0.0  # Anchor w_1 = 0

    bounds = Bounds(var_lb, var_ub)

    # 2. LINEAR CONSTRAINTS: A @ x <= ub
    A_rows = []
    ub_rows = []

    # (a) Side-street pedestrian minimum green: -C + g_i <= -L - g_min
    for i in range(N):
        row = np.zeros(num_vars)
        row[0] = -1.0
        row[1 + i] = 1.0
        A_rows.append(row)
        ub_rows.append(-L - g_min)

    # (b) Capacity constraints: q_ia * C <= x_max * s_ia * g_ia
    for i in range(N):
        # Main road (EB=0, WB=1): g_ia = g_i
        for a in [0, 1]:
            row = np.zeros(num_vars)
            row[0] = q[i, a]
            row[1 + i] = -x_max * s[i, a]
            A_rows.append(row)
            ub_rows.append(0.0)

        # Side streets (NB=2, SB=3): g_ia = C - L - g_i
        for a in [2, 3]:
            row = np.zeros(num_vars)
            row[0] = q[i, a] - x_max * s[i, a]
            row[1 + i] = x_max * s[i, a]
            A_rows.append(row)
            ub_rows.append(-x_max * s[i, a] * L)

    A = np.array(A_rows)
    lb = np.full(len(ub_rows), -np.inf)
    ub = np.array(ub_rows)

    return bounds, LinearConstraint(A, lb, ub)


def platoon_delay_exact(phi, g_up, g_down, C):
    """Exact closed-form platoon delay d_P(phi) in seconds/vehicle."""
    r = C - g_down
    u = (phi - g_down) % C

    def red_area(a, b):
        b_clip = np.minimum(b, r)
        width = np.maximum(0.0, b_clip - a)
        return 0.5 * ((r - a) + (r - b_clip)) * width

    area_1 = red_area(u, np.minimum(u + g_up, C))
    area_2 = red_area(0.0, np.maximum(0.0, u + g_up - C))
    return (area_1 + area_2) / g_up


def objective(vars, inputs):
    """
    Total corridor delay in car-hours per hour.
    inputs: (q_vph, s_vph, N, travel_time, L, p_platoon)
    """
    q_vph, s_vph, N, travel_time, L, p_platoon = inputs

    # Unpack decision variables
    C = vars[0]
    g = vars[1 : N + 1]
    w = vars[N + 1 :]

    # Convert flows from veh/hr to veh/sec so delay formulas output seconds
    q_vps = q_vph / 3600.0
    s_vps = s_vph / 3600.0

    # Build (N, 4) matrix of effective green times [EB, WB, NB, SB]
    g_side = C - L - g
    g_all = np.column_stack([g, g, g_side, g_side])  # shape (N, 4)

    # Standard Webster terms for all (N, 4) approaches
    lam = g_all / C                    # Green split ratio (g / C)
    y = q_vps / s_vps                  # Flow ratio (q / s)
    x = y / lam                        # Degree of saturation (q*C / s*g)

    # Guard against tiny numerical violations of x < 1 during line search
    x_safe = np.minimum(x, 0.995)

    uniform_delay = (C * (1.0 - lam) ** 2) / (2.0 * (1.0 - y))
    overflow_delay = (x_safe ** 2) / (2.0 * q_vps * (1.0 - x_safe))

    # Platoon delay on internal coordinated links
    offset = w * C  # shape (N,)

    # Eastbound: leaves light i ([:-1]), arrives at light i+1 ([1:])
    phi_EB = (offset[:-1] + travel_time - offset[1:]) % C
    dP_EB = platoon_delay_exact(phi_EB, g_up=g[:-1], g_down=g[1:], C=C)

    # Westbound: leaves light i+1 ([1:]), arrives at light i ([:-1])
    phi_WB = (offset[1:] + travel_time - offset[:-1]) % C
    dP_WB = platoon_delay_exact(phi_WB, g_up=g[1:], g_down=g[:-1], C=C)

    # Start with uncoordinated delay (p = 0) everywhere
    total_delay_sec = uniform_delay + overflow_delay

    # Blend platoon delay on coordinated internal main-road approaches
    # EB at intersections 1..N-1 (indices 1:)
    total_delay_sec[1:, 0] = (
        (1.0 - p_platoon) * uniform_delay[1:, 0]
        + p_platoon * dP_EB
        + overflow_delay[1:, 0]
    )
    # WB at intersections 0..N-2 (indices :-1)
    total_delay_sec[:-1, 1] = (
        (1.0 - p_platoon) * uniform_delay[:-1, 1]
        + p_platoon * dP_WB
        + overflow_delay[:-1, 1]
    )

    # Objective: sum(q_ia * d_ia) in car-hours per hour
    # (veh/hr * sec/veh) / 3600 = car-hours/hr
    total_car_hours = np.sum(q_vph * total_delay_sec) / 3600.0
    return total_car_hours


# =====================================================================
# EXAMPLE USAGE (4-intersection corridor)
# =====================================================================
if __name__ == "__main__":
    N = 4
    L = 8.0          # Lost time per cycle (seconds)
    p_platoon = 0.7  # 70% of main-street arrivals are in platoons

    # Arrival flows q (veh/hr) for [EB, WB, NB, SB] at each light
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

    bounds, lin_con = build_constraints(q, s, L)
    inputs = (q, s, N, travel_time, L, p_platoon)

    K = 100
    runs = []
    rng = np.random.default_rng(42)
    for k in range(K):
        w0 = rng.uniform(0.0, 1.0, size=N); w0[0] = 0.0
        x0 = np.concatenate([[100.0], np.full(N, 57.0), w0])
        res = minimize(objective, x0, args=(inputs,), method="SLSQP",
                    bounds=bounds, constraints=[lin_con],
                    options={"maxiter": 500, "ftol": 1e-8})
        if res.success:
            runs.append(res)

    if not runs:
        raise RuntimeError("No start converged")

    vals = np.array([r.fun for r in runs])
    best_res = runs[int(np.argmin(vals))]
    distinct = np.unique(np.round(vals, 3))
    hits = np.sum(np.isclose(vals, best_res.fun, atol=1e-3))

    print(f"Converged runs: {len(runs)}/{K}")
    print(f"Distinct local minima: {len(distinct)}")
    print(f"Best found in {hits}/{len(runs)} runs")

    # Shadow prices (needs a SciPy version that returns them)
    mu = getattr(best_res, "multipliers", None)
    if mu is not None:
        slack = lin_con.ub - lin_con.A @ best_res.x
        for j, (m, sl) in enumerate(zip(np.ravel(mu), slack)):
            if sl < 1e-6:
                print(f"Rule {j}: binding, mu = {m:.4f} car-h/h per unit")

    C_opt = best_res.x[0]
    g_opt = best_res.x[1 : N + 1]
    w_opt = best_res.x[N + 1 :]

    print(f"Optimal Total Delay: {best_res.fun:.2f} car-hours/hr")
    print(f"Optimal Cycle C:     {C_opt:.2f} s")
    print(f"Main Green Splits g: {np.round(g_opt, 2)} s")
    print(f"Offsets (seconds):   {np.round(w_opt * C_opt, 2)} s")



