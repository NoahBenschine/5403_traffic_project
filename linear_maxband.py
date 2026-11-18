import time
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp, minimize


def solve_maxband_milp(q, s, travel_time, L, C_min=60.0, C_max=150.0, g_min=10.0, x_max=0.9):
    """
    Solves Little's MAXBAND Mixed-Integer Linear Program using scipy.optimize.milp (HiGHS).
    Returns C_opt, g_opt, w_opt (normalized offsets in [0, 1)), solve_time, and milp_result.
    """
    t0 = time.perf_counter()
    N = q.shape[0]

    # Critical flow ratios per phase at each intersection
    y_main = np.maximum(q[:, 0] / s[:, 0], q[:, 1] / s[:, 1])  # max(EB, WB)
    y_side = np.maximum(q[:, 2] / s[:, 2], q[:, 3] / s[:, 3])  # max(NB, SB)
    alpha = y_main / (y_main + y_side)  # Proportional green-split weight

    # Compute valid z = 1/C bounds from C_min, C_max, g_min, and x_max
    z_min = 1.0 / C_max
    z_max = 1.0 / C_min

    for i in range(N):
        # g_main >= g_min  =>  alpha_i * (1 - L*z) >= g_min * z
        z_max = min(z_max, alpha[i] / (g_min + alpha[i] * L))
        # g_side >= g_min  =>  (1 - alpha_i) * (1 - L*z) >= g_min * z
        z_max = min(z_max, (1.0 - alpha[i]) / (g_min + (1.0 - alpha[i]) * L))
        # Capacity x <= x_max  =>  y <= x_max * lambda
        z_max = min(z_max, (1.0 - y_main[i] / (x_max * alpha[i])) / L)
        z_max = min(z_max, (1.0 - y_side[i] / (x_max * (1.0 - alpha[i]))) / L)

    # Decision vector layout (total = 3*N + 2 variables):
    # [0]: z = 1/C
    # [1]: b_EB
    # [2]: b_WB
    # [3 .. N+2]: w_0 .. w_{N-1}
    # [N+3 .. 2N+2]: w_bar_0 .. w_bar_{N-1}
    # [2N+3 .. 3N+1]: m_0 .. m_{N-2} (integers)
    num_vars = 3 * N + 2
    idx_z = 0
    idx_b_eb = 1
    idx_b_wb = 2
    idx_w = lambda i: 3 + i
    idx_wbar = lambda i: 3 + N + i
    idx_m = lambda i: 3 + 2 * N + i

    # Objective: maximize k_EB * b_EB + k_WB * b_WB  (milp minimizes, so negate)
    k_eb = np.sum(q[:, 0])
    k_wb = np.sum(q[:, 1])
    c_obj = np.zeros(num_vars)
    c_obj[idx_b_eb] = -k_eb
    c_obj[idx_b_wb] = -k_wb

    # Variable bounds & integrality flags
    lb = np.zeros(num_vars)
    ub = np.ones(num_vars)
    lb[idx_z], ub[idx_z] = z_min, z_max
    for i in range(N - 1):
        lb[idx_m(i)], ub[idx_m(i)] = -10.0, 10.0

    integrality = np.zeros(num_vars)
    for i in range(N - 1):
        integrality[idx_m(i)] = 1  # Integer loop variables

    A_rows, b_l, b_u = [], [], []

    # 1. Band fits inside main green:
    # r_i = 1 - alpha_i * (1 - L*z) = (1 - alpha_i) + alpha_i * L * z
    # w_i + b_EB + r_i <= 1  =>  w_i + b_EB + (alpha_i * L) * z <= alpha_i
    for i in range(N):
        # EB band
        row_eb = np.zeros(num_vars)
        row_eb[idx_w(i)] = 1.0
        row_eb[idx_b_eb] = 1.0
        row_eb[idx_z] = alpha[i] * L
        A_rows.append(row_eb)
        b_l.append(-np.inf)
        b_u.append(alpha[i])

        # WB band
        row_wb = np.zeros(num_vars)
        row_wb[idx_wbar(i)] = 1.0
        row_wb[idx_b_wb] = 1.0
        row_wb[idx_z] = alpha[i] * L
        A_rows.append(row_wb)
        b_l.append(-np.inf)
        b_u.append(alpha[i])

    # 2. Loop closure equality constraints between adjacent intersections (i, i+1):
    # (w_i - w_{i+1}) + (wbar_i - wbar_{i+1}) + (t_EB + t_WB)*z + (r_i - r_{i+1}) - m_i = 0
    # Note: r_i - r_{i+1} = (alpha_{i+1} - alpha_i) + (alpha_i - alpha_{i+1}) * L * z
    for i in range(N - 1):
        row = np.zeros(num_vars)
        row[idx_w(i)] = 1.0
        row[idx_w(i + 1)] = -1.0
        row[idx_wbar(i)] = 1.0
        row[idx_wbar(i + 1)] = -1.0
        row[idx_z] = 2.0 * travel_time[i] + (alpha[i] - alpha[i + 1]) * L
        row[idx_m(i)] = -1.0

        rhs = alpha[i] - alpha[i + 1]
        A_rows.append(row)
        b_l.append(rhs)
        b_u.append(rhs)

    res = milp(
        c=c_obj,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(np.array(A_rows), b_l, b_u),
    )
    elapsed = time.perf_counter() - t0

    # Convert MILP solution back to physical (C, g, w) coordinates
    z_opt = res.x[idx_z]
    C_opt = 1.0 / z_opt
    g_opt = alpha * (C_opt - L)

    # Start of green at light i relative to light 0:
    # Red starts at 0, lasts r_i * C; EB band starts at (r_i + w_i) * C
    r_opt = 1.0 - g_opt / C_opt
    w_eb_vals = np.array([res.x[idx_w(i)] for i in range(N)])
    green_starts = (r_opt + w_eb_vals) % 1.0
    w_opt = (green_starts - green_starts[0]) % 1.0

    return C_opt, g_opt, w_opt, elapsed, res