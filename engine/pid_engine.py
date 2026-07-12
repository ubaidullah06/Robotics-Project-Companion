import control as ctrl
import numpy as np
from scipy.optimize import minimize

SYSTEM_PRESETS = {
    "settling": {
        "name": "Naturally Settling System",
        "numerator": [1],
        "denominator": [1, 1],
    },
    "unstable": {
        "name": "Unstable Without Control",
        "numerator": [1],
        "denominator": [1, 0, -1],
    },
    "motor": {
        "name": "Damped Motor Position",
        "numerator": [1],
        "denominator": [1, 1, 0],
    },
}

TAU_HINTS = {
    "settling": "Bina control ke, system apni final value tak (takreeban) kitne second mein pohanch jata hai?",
    "unstable": "Bina control ke, system kitne second mein noticeably gir/diverge ho jata hai?",
    "motor": "Bina control ke, motor apni target speed tak kitne second mein pohanchta hai?",
}


def _time_scale_coeffs(coeffs, tau):
    """Substitutes s -> tau*s in a polynomial given as highest-power-first coefficients."""
    n = len(coeffs) - 1
    return [c * (tau ** (n - i)) for i, c in enumerate(coeffs)]


def get_open_loop_system(category_key: str, tau: float = 1.0):
    preset = SYSTEM_PRESETS[category_key]
    numerator = _time_scale_coeffs(preset["numerator"], tau)
    denominator = _time_scale_coeffs(preset["denominator"], tau)
    return ctrl.tf(numerator, denominator)


def simulate_open_loop(category_key: str, tau: float = 1.0, sim_time: float = 10.0):
    G = get_open_loop_system(category_key, tau)
    effective_time = sim_time * max(tau, 1.0)
    t = np.linspace(0, effective_time, 500)
    time, response = ctrl.step_response(G, T=t)
    return time, response


def ziegler_nichols_gains(G):
    gm, pm, sm, wg, wp, ws = ctrl.stability_margins(G)

    if gm is None or wg is None or wg == 0 or np.isinf(gm):
        raise ValueError("Could not determine ultimate gain for this system.")

    Ku = gm
    Pu = 2 * np.pi / wg

    Kp = 0.6 * Ku
    Ti = Pu / 2
    Td = Pu / 8
    Ki = Kp / Ti
    Kd = Kp * Td

    return {"Ku": Ku, "Pu": Pu, "Kp": Kp, "Ki": Ki, "Kd": Kd}


def get_closed_loop_system(G, Kp, Ki, Kd):
    C = ctrl.tf([Kd, Kp, Ki], [1, 0])
    open_loop = ctrl.series(C, G)
    closed_loop = ctrl.feedback(open_loop, 1)
    return closed_loop


def simulate_closed_loop(category_key: str, Kp: float, Ki: float, Kd: float, tau: float = 1.0, sim_time: float = 30.0):
    G = get_open_loop_system(category_key, tau)
    closed_loop = get_closed_loop_system(G, Kp, Ki, Kd)
    effective_time = sim_time * max(tau, 1.0)
    t = np.linspace(0, effective_time, 500)
    time, response = ctrl.step_response(closed_loop, T=t)
    return time, response


def compute_performance_metrics(time, response, target: float = 1.0):
    time = np.asarray(time)
    response = np.asarray(response)

    peak = np.max(response)
    percent_overshoot = max(0.0, (peak - target) / target * 100)

    tolerance = 0.02 * target
    settled_mask = np.abs(response - target) <= tolerance
    settling_time = None
    for i in range(len(settled_mask) - 1, -1, -1):
        if not settled_mask[i]:
            if i + 1 < len(time):
                settling_time = time[i + 1]
            break
    if settling_time is None:
        settling_time = 0.0 if settled_mask.all() else time[-1]

    steady_state_error = abs(target - response[-1])

    return {
        "percent_overshoot": round(float(percent_overshoot), 2),
        "settling_time": round(float(settling_time), 2),
        "steady_state_error": round(float(steady_state_error), 4),
    }


def _is_stable(closed_loop):
    poles = ctrl.poles(closed_loop)
    return np.all(np.real(poles) < 0)


def _stability_penalty(closed_loop):
    poles = ctrl.poles(closed_loop)
    max_real = np.max(np.real(poles))
    if max_real >= 0:
        return 1e4 * (max_real + 1) ** 2
    return 0.0


def optimize_pid_gains(category_key: str, tau: float = 1.0, sim_time: float = 10.0):
    G = get_open_loop_system(category_key, tau)
    effective_time = sim_time * max(tau, 1.0)
    t = np.linspace(0, effective_time, 500)
    bounds = [(0, 50), (0, 50), (0, 50)]
    EFFORT_WEIGHT = 0.01

    def cost(gains):
        Kp, Ki, Kd = gains
        closed_loop = get_closed_loop_system(G, Kp, Ki, Kd)

        penalty = _stability_penalty(closed_loop)
        if penalty > 0:
            return penalty

        _, y = ctrl.step_response(closed_loop, T=t)
        error = 1 - y
        ise = np.sum(error ** 2)
        metrics = compute_performance_metrics(t, y)
        overshoot_penalty = metrics["percent_overshoot"] ** 2
        effort_penalty = EFFORT_WEIGHT * (Kp**2 + Ki**2 + Kd**2)
        return ise + overshoot_penalty + effort_penalty

    starting_points = [
        [1.0, 0.5, 0.5],
        [5.0, 1.0, 1.0],
        [10.0, 2.0, 5.0],
        [20.0, 0.5, 10.0],
    ]

    best_result = None
    for x0 in starting_points:
        result = minimize(cost, x0=x0, method="Nelder-Mead", bounds=bounds)
        if best_result is None or result.fun < best_result.fun:
            best_result = result

    Kp, Ki, Kd = best_result.x
    closed_loop = get_closed_loop_system(G, Kp, Ki, Kd)

    if not _is_stable(closed_loop):
        raise RuntimeError(
            f"No stabilizing PID gains found for '{category_key}' within bounds Kp,Ki,Kd in [0, 50]."
        )

    return {
        "Kp": max(Kp, 0), "Ki": max(Ki, 0), "Kd": max(Kd, 0),
        "method": "optimization (multi-start, bounded + overshoot + effort-penalized)",
    }


def auto_tune(category_key: str, tau: float = 1.0):
    G = get_open_loop_system(category_key, tau)
    try:
        gains = ziegler_nichols_gains(G)
        if not all(np.isfinite([gains["Kp"], gains["Ki"], gains["Kd"]])):
            raise ValueError("Non-finite gains from Ziegler-Nichols")
        gains["method"] = "ziegler-nichols"
        return gains
    except (ValueError, ZeroDivisionError):
        return optimize_pid_gains(category_key, tau=tau)


if __name__ == "__main__":
    for key in SYSTEM_PRESETS:
        for tau in (1.0, 2.5):
            try:
                gains = auto_tune(key, tau=tau)
                t, y = simulate_closed_loop(key, gains["Kp"], gains["Ki"], gains["Kd"], tau=tau)
                metrics = compute_performance_metrics(t, y)
                print(f"{key} (tau={tau}): {gains} | {metrics}")
            except RuntimeError as e:
                print(f"{key} (tau={tau}): FAILED -> {e}")
