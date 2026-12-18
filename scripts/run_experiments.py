"""Run all 4 controlled UR5e interaction experiments and save quantitative metrics & trajectories.

Experiments:
  1. Surface Wiping Under Uncertainty (nominal, +1.5 cm shifted table, 5 deg tilted table):
     Compares Stiff OSC, Fixed Soft Impedance, Hybrid Position/Force, and Stable Variable Impedance.
  2. Controlled Numerical Check: Hooke's Law Verification (F_z = Kp_z * dz) & F/T Sensor Validation.
  3. Variable Impedance Instability & Stabilization (Kronander & Billard, 2016):
     Compares Naive VIC (unstable energy pumping!), Kronander-Billard Lyapunov VIC, and Energy-Tank VIC.
  4. Null-Space Posture Control & Dynamic Consistency (Khatib, 1987):
     Compares No Null-Space, Naive Kinematic Projection, and Khatib Dynamically Consistent Projection.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.env import UR5eInteractionEnv, TableConfig, Q_HOME, R_VERTICAL_DOWN, Z_TABLE_NOMINAL, TABLE_CENTER_XY
from src.trajectories import WipingTrajectory, FreeSpaceCircleTrajectory, ReferencePoint
from src.controllers import (
    StiffOSCController,
    CartesianImpedanceController,
    HybridForcePositionController,
    VariableImpedanceController,
    NullSpaceOSCController,
)


RESULTS_DIR = PROJECT_ROOT / "results"
DATA_DIR = RESULTS_DIR / "data"


def _run_wiping_episode(
    env: UR5eInteractionEnv,
    controller_name: str,
    traj: WipingTrajectory,
) -> dict[str, np.ndarray]:
    """Simulate a full 8.0 s free-space -> approach -> wiping -> retract episode."""
    ref0 = traj.evaluate(0.0)
    env.reset(ee_start_pos=ref0.p_des, ee_start_rot=ref0.R_des)

    if controller_name == "stiff_osc":
        ctrl = StiffOSCController(kp_pos=1200.0, kp_rot=400.0, zeta=1.0)
    elif controller_name == "fixed_impedance":
        ctrl = CartesianImpedanceController(kp_xy=800.0, kp_z=250.0, kp_rot=50.0, zeta=1.0)
    elif controller_name == "hybrid_force":
        ctrl = HybridForcePositionController(
            f_desired=10.0, kp_pos=750.0, kp_rot=350.0,
            k_fp=0.40, k_fi=8.0, k_fv=55.0, force_threshold=0.5,
            use_wrist_sensor=True, dt=env.dt,
        )
    elif controller_name == "stable_vic":
        ctrl = VariableImpedanceController(
            mode="lyapunov", kp_xy=800.0, kp_rot=50.0,
            k_z_init=1400.0, k_z_min=250.0, k_z_max=1400.0,
            zeta_xy=1.0, zeta_z=1.0, alpha_ratio=0.5, dt=env.dt,
        )
    else:
        raise ValueError(f"Unknown controller: {controller_name}")

    ctrl.reset()
    n_steps = int(round(traj.t_total / env.dt))
    log = {
        "t": np.zeros(n_steps),
        "p": np.zeros((n_steps, 3)),
        "p_des": np.zeros((n_steps, 3)),
        "e_pos": np.zeros((n_steps, 3)),
        "f_contact": np.zeros((n_steps, 3)),
        "f_wrist": np.zeros((n_steps, 3)),
        "tau": np.zeros((n_steps, 6)),
        "k_z": np.zeros(n_steps),
        "z_table_true": np.zeros(n_steps),
        "phase_id": np.zeros(n_steps, dtype=int),
    }
    phase_map = {"free_space": 0, "approach": 1, "wiping": 2, "retract": 3}

    for k in range(n_steps):
        state = env.get_state()
        t = state["t"]
        ref = traj.evaluate(t)
        env.set_target_marker(ref.p_des)

        if controller_name == "stable_vic":
            # Task-dependent stiffness schedule (Bogdanovic et al., 2020 / VICES):
            # High stiffness in free space for precision, low stiffness on approach/contact for safety.
            f_z_now = max(0.0, float(state["f_wrist"][2]))
            if ref.phase == "free_space":
                k_z_des = 1400.0
            elif ref.phase == "retract" and f_z_now < 0.5:
                k_z_des = 1400.0
            else:
                k_z_des = 250.0
            tau, info = ctrl.compute_torque(state, ref, k_z_desired=k_z_des)
        else:
            tau, info = ctrl.compute_torque(state, ref)

        tau_applied = env.step(tau)

        log["t"][k] = t
        log["p"][k] = state["p"]
        log["p_des"][k] = ref.p_des
        log["e_pos"][k] = info["e_pos"]
        log["f_contact"][k] = state["f_contact"]
        log["f_wrist"][k] = state["f_wrist"]
        log["tau"][k] = tau_applied
        log["k_z"][k] = info.get("k_z", 0.0)
        log["z_table_true"][k] = env.true_table_height_at(state["p"][0], state["p"][1])
        log["phase_id"][k] = phase_map[ref.phase]

    return log


def run_experiment_1_wiping() -> dict:
    """Experiment 1: Compare 4 controllers across nominal, +1.5 cm shifted, and 5 deg tilted tables."""
    scenarios = {
        "nominal_flat": TableConfig(height_offset=0.0, tilt_y_deg=0.0),
        "shifted_15mm": TableConfig(height_offset=0.015, tilt_y_deg=0.0),
        "tilted_5deg": TableConfig(height_offset=0.0, tilt_y_deg=5.0),
    }
    controllers = ["stiff_osc", "fixed_impedance", "hybrid_force", "stable_vic"]
    traj = WipingTrajectory(f_wipe_desired=10.0)

    env = UR5eInteractionEnv()
    metrics = {}

    for scen_name, cfg in scenarios.items():
        env.configure_table(cfg)
        metrics[scen_name] = {}
        for ctrl_name in controllers:
            log = _run_wiping_episode(env, ctrl_name, traj)
            np.savez_compressed(DATA_DIR / f"exp1_{scen_name}_{ctrl_name}.npz", **log)

            # Free-space metrics (phase 0: t in [0, 1.8])
            m_free = log["phase_id"] == 0
            # Steady wiping metrics (skip ramp-in / ramp-out 0.45 s at start/end of wiping)
            m_wipe = (log["phase_id"] == 2) & (log["t"] >= traj.t_approach_end + 0.45) & (log["t"] <= traj.t_wipe_end - 0.35)
            # Full contact window (approach + wiping) for peak safety force
            m_contact = (log["phase_id"] == 1) | (log["phase_id"] == 2)

            free_rmse_mm = float(np.sqrt(np.mean(np.sum(log["e_pos"][m_free] ** 2, axis=1))) * 1000.0)
            free_z_rmse_mm = float(np.sqrt(np.mean(log["e_pos"][m_free, 2] ** 2)) * 1000.0)
            wipe_xy_rmse_mm = float(np.sqrt(np.mean(np.sum(log["e_pos"][m_wipe, :2] ** 2, axis=1))) * 1000.0)

            fz_contact = log["f_contact"][m_contact, 2]
            fz_wipe = log["f_contact"][m_wipe, 2]
            ft_err_rmse = float(np.sqrt(np.mean((log["f_wrist"][m_wipe, 2] - fz_wipe) ** 2)))
            tau_sat_pct = float(100.0 * np.mean(np.any(np.abs(log["tau"]) >= 0.99 * env.torque_limits, axis=1)))
            contact_maintained_pct = float(100.0 * np.mean(fz_wipe > 1.0))

            metrics[scen_name][ctrl_name] = {
                "free_3d_rmse_mm": round(free_rmse_mm, 2),
                "free_z_rmse_mm": round(free_z_rmse_mm, 2),
                "wipe_xy_rmse_mm": round(wipe_xy_rmse_mm, 2),
                "peak_fz_N": round(float(np.max(fz_contact)), 2),
                "mean_wipe_fz_N": round(float(np.mean(fz_wipe)), 2),
                "std_wipe_fz_N": round(float(np.std(fz_wipe)), 2),
                "contact_maintained_pct": round(contact_maintained_pct, 1),
                "torque_sat_pct": round(tau_sat_pct, 2),
                "wrist_vs_true_fz_rmse_N": round(ft_err_rmse, 3),
            }
    return metrics


def run_experiment_2_hookes_law() -> dict:
    """Experiment 2: Controlled numerical verification of Hooke's law F_z = Kp_z * dz."""
    env = UR5eInteractionEnv(table_cfg=TableConfig(height_offset=0.0, tilt_y_deg=0.0))
    stiffnesses = [100.0, 250.0, 500.0]
    penetrations = [0.005, 0.010, 0.015, 0.020, 0.025]  # 5 mm to 25 mm

    records = []
    summary = {}

    for kp_z in stiffnesses:
        ctrl = CartesianImpedanceController(kp_xy=800.0, kp_z=kp_z, kp_rot=50.0, zeta=1.0)
        dz_list, f_true_list, f_wrist_list = [], [], []
        for dz_cmd in penetrations:
            p_start = np.array([TABLE_CENTER_XY[0], TABLE_CENTER_XY[1], Z_TABLE_NOMINAL + 0.005])
            env.reset(ee_start_pos=p_start, ee_start_rot=R_VERTICAL_DOWN)
            p_des = np.array([TABLE_CENTER_XY[0], TABLE_CENTER_XY[1], Z_TABLE_NOMINAL - dz_cmd])
            ref = ReferencePoint(p_des, R_VERTICAL_DOWN.copy(), np.zeros(6), np.zeros(6), "wiping", True)

            # Settle for 1.5 s (750 steps)
            for _ in range(750):
                state = env.get_state()
                tau, _ = ctrl.compute_torque(state, ref)
                env.step(tau)

            # Average over final 0.2 s
            f_c_buf, f_w_buf, actual_dz_buf = [], [], []
            for _ in range(100):
                state = env.get_state()
                tau, _ = ctrl.compute_torque(state, ref)
                env.step(tau)
                f_c_buf.append(state["f_contact"][2])
                f_w_buf.append(state["f_wrist"][2])
                # Actual virtual spring deflection: z_actual - z_des (since z_actual ~= z_table)
                actual_dz_buf.append(state["p"][2] - p_des[2])

            dz_eff = float(np.mean(actual_dz_buf))
            f_true = float(np.mean(f_c_buf))
            f_wrist = float(np.mean(f_w_buf))
            f_theory = kp_z * dz_eff

            dz_list.append(dz_eff)
            f_true_list.append(f_true)
            f_wrist_list.append(f_wrist)
            records.append({
                "kp_z": kp_z,
                "dz_cmd_mm": dz_cmd * 1000.0,
                "dz_eff_mm": round(dz_eff * 1000.0, 3),
                "f_true_N": round(f_true, 3),
                "f_wrist_N": round(f_wrist, 3),
                "f_theory_N": round(f_theory, 3),
                "rel_err_pct": round(100.0 * abs(f_true - f_theory) / max(f_theory, 1e-6), 3),
            })

        dz_arr = np.array(dz_list)
        f_arr = np.array(f_true_list)
        slope = float(np.dot(dz_arr, f_arr) / np.dot(dz_arr, dz_arr))
        ss_res = float(np.sum((f_arr - kp_z * dz_arr) ** 2))
        ss_tot = float(np.sum((f_arr - np.mean(f_arr)) ** 2))
        r2 = 1.0 - ss_res / max(ss_tot, 1e-12)
        summary[f"kp_{int(kp_z)}"] = {
            "theoretical_slope_N_per_m": kp_z,
            "measured_slope_N_per_m": round(slope, 2),
            "slope_error_pct": round(100.0 * abs(slope - kp_z) / kp_z, 3),
            "r_squared": round(r2, 6),
            "max_wrist_sensor_err_N": round(float(np.max(np.abs(f_arr - np.array(f_wrist_list)))), 4),
        }

    np.savez_compressed(
        DATA_DIR / "exp2_hookes_law.npz",
        kp_z=np.array([r["kp_z"] for r in records]),
        dz_eff_mm=np.array([r["dz_eff_mm"] for r in records]),
        f_true_N=np.array([r["f_true_N"] for r in records]),
        f_wrist_N=np.array([r["f_wrist_N"] for r in records]),
        f_theory_N=np.array([r["f_theory_N"] for r in records]),
    )
    return {"summary": summary, "points": records}


def run_experiment_3_vic_stability() -> dict:
    """Experiment 3: Variable Impedance Instability & Stabilization (Kronander & Billard, 2016).

    In free space (table removed), the UR5e starts displaced by +4.0 cm vertically from
    the equilibrium target p_des = [0.48, 0.0, 0.30]. A state-dependent stiffness policy
    switches desired vertical stiffness between K_min = 80 N/m and K_max = 1200 N/m
    (softening while moving away from equilibrium, stiffening when pulling back), with
    constant moderate damping D_z = 16 N*s/m (which is completely stable for any FIXED K).

    We compare 4 cases:
      - fixed_low_k:  Constant K_z = 80 N/m   (baseline: stable)
      - naive_vic:    Unconstrained K_z(t)    (FAILURE CASE: energy pumping -> grows/diverges!)
      - lyapunov_vic: Kronander-Billard bound K_dot <= 2*alpha*K  (guaranteed decay!)
      - tank_vic:     Passivity Energy-Tank VIC                   (guaranteed bounded & passive!)
    """
    env = UR5eInteractionEnv(table_cfg=TableConfig(present=False))
    p_eq = np.array([TABLE_CENTER_XY[0], TABLE_CENTER_XY[1], 0.30], dtype=float)
    p_start = p_eq + np.array([0.0, 0.0, 0.04], dtype=float)  # +4.0 cm initial vertical offset
    ref = ReferencePoint(p_eq, R_VERTICAL_DOWN.copy(), np.zeros(6), np.zeros(6), "free_space", False)

    k_min, k_max = 80.0, 1200.0
    fixed_d_z = 16.0  # stable for any fixed stiffness in [80, 1200], vulnerable to naive switching
    duration = 6.0
    n_steps = int(round(duration / env.dt))

    modes = [
        ("fixed_low_k", "fixed"),
        ("naive_vic", "naive"),
        ("lyapunov_vic", "lyapunov"),
        ("tank_vic", "energy_tank"),
    ]
    metrics = {}

    for label, mode in modes:
        env.reset(ee_start_pos=p_start, ee_start_rot=R_VERTICAL_DOWN)
        if mode == "fixed":
            ctrl = VariableImpedanceController(
                mode="naive", kp_xy=900.0, kp_rot=60.0,
                k_z_init=k_min, k_z_min=k_min, k_z_max=k_max,
                fixed_d_z=fixed_d_z, dt=env.dt,
            )
        else:
            ctrl = VariableImpedanceController(
                mode=mode, kp_xy=900.0, kp_rot=60.0,
                k_z_init=k_min, k_z_min=k_min, k_z_max=k_max,
                fixed_d_z=fixed_d_z, alpha_ratio=0.5,
                e_tank_init=0.02, e_tank_min=0.002, e_tank_max=0.40,
                dt=env.dt,
            )
        ctrl.reset(k_z_init=k_min)

        log = {
            "t": np.zeros(n_steps),
            "e_z": np.zeros(n_steps),
            "edot_z": np.zeros(n_steps),
            "k_z": np.zeros(n_steps),
            "k_z_des": np.zeros(n_steps),
            "V_alpha": np.zeros(n_steps),
            "H_mech": np.zeros(n_steps),
            "e_tank": np.zeros(n_steps),
            "tau_norm": np.zeros(n_steps),
        }

        for k in range(n_steps):
            state = env.get_state()
            t = state["t"]
            e_z = float(p_eq[2] - state["p"][2])
            edot_z = float(-state["xdot"][2])

            if mode == "fixed":
                k_des = k_min
            else:
                # Classic energy-pumping stiffness modulation:
                # Smoothly soften when error magnitude is growing (e_z * edot_z > 0),
                # stiffen aggressively when returning toward equilibrium (e_z * edot_z < 0).
                s = 1.0 / (1.0 + np.exp(400.0 * (e_z * edot_z)))
                k_des = k_min + (k_max - k_min) * s

            tau, info = ctrl.compute_torque(state, ref, k_z_desired=k_des)
            tau_applied = env.step(tau)

            log["t"][k] = t
            log["e_z"][k] = e_z
            log["edot_z"][k] = edot_z
            log["k_z"][k] = info["k_z"]
            log["k_z_des"][k] = info["k_z_des"]
            log["V_alpha"][k] = info["V_alpha"]
            log["H_mech"][k] = info["H_mech"]
            log["e_tank"][k] = info["e_tank"]
            log["tau_norm"][k] = float(np.linalg.norm(tau_applied))

        np.savez_compressed(DATA_DIR / f"exp3_{label}.npz", **log)

        init_amp_mm = abs(log["e_z"][0]) * 1000.0
        peak_amp_mm = float(np.max(np.abs(log["e_z"]))) * 1000.0
        final_1s_rms_mm = float(np.sqrt(np.mean(log["e_z"][-500:] ** 2))) * 1000.0
        max_H = float(np.max(log["H_mech"]))
        final_H = float(np.mean(log["H_mech"][-250:]))
        max_V = float(np.max(log["V_alpha"]))
        final_V = float(np.mean(log["V_alpha"][-250:]))

        metrics[label] = {
            "init_err_mm": round(init_amp_mm, 2),
            "peak_err_mm": round(peak_amp_mm, 2),
            "final_1s_rms_mm": round(final_1s_rms_mm, 2),
            "amp_growth_ratio": round(peak_amp_mm / max(init_amp_mm, 1e-6), 2),
            "peak_H_mech_J": round(max_H, 4),
            "final_H_mech_J": round(final_H, 5),
            "peak_V_alpha_J": round(max_V, 4),
            "final_V_alpha_J": round(final_V, 5),
            "min_e_tank_J": round(float(np.min(log["e_tank"])), 4),
            "stable": bool(final_1s_rms_mm < 5.0 and peak_amp_mm < 65.0),
        }

    return metrics


def run_experiment_4_nullspace() -> dict:
    """Experiment 4: 3D Cartesian Tracking + Null-Space Posture Control (Khatib, 1987).

    Primary task: 3D position circle (3 DoFs -> 3 redundant DoFs on 6-DoF UR5e).
    Secondary task: vigorous sinusoidal null-space posture excitation tau_0(t).
    Compares:
      - none:      no null-space posture control
      - kinematic: naive N_kin^T = I - J_p^T (J_p^+)^T  (dynamic coupling leak!)
      - dynamic:   Khatib N_dyn^T = I - J_p^T J_bar_p^T (J_p M^{-1} N_dyn^T == 0!)
    """
    env = UR5eInteractionEnv(table_cfg=TableConfig(present=False))
    traj = FreeSpaceCircleTrajectory(center=np.array([0.48, 0.0, 0.30]), radius=0.07, period=3.0)
    duration = 6.0
    n_steps = int(round(duration / env.dt))

    p0, _, _ = traj.evaluate(0.0)
    metrics = {}

    for mode in ("none", "kinematic", "dynamic"):
        env.reset(ee_start_pos=p0, ee_start_rot=R_VERTICAL_DOWN)
        q_start = env.data.qpos.copy()
        ctrl = NullSpaceOSCController(
            null_mode=mode, kp_pos=300.0, kd_pos=35.0, kp_null=30.0, kd_null=5.0, reg=1e-8
        )

        log = {
            "t": np.zeros(n_steps),
            "p": np.zeros((n_steps, 3)),
            "p_des": np.zeros((n_steps, 3)),
            "e_pos_norm": np.zeros(n_steps),
            "q": np.zeros((n_steps, 6)),
            "q_null_err": np.zeros(n_steps),
            "accel_leak": np.zeros(n_steps),
            "consistency_err": np.zeros(n_steps),
        }

        for k in range(n_steps):
            state = env.get_state()
            t = state["t"]
            p_des, v_des, a_des = traj.evaluate(t)
            env.set_target_marker(p_des)

            # Time-varying elbow/wrist posture target + oscillatory excitation in null-space
            q_null_des = q_start.copy()
            q_null_des[3] += 0.45 * np.sin(2.0 * np.pi * 0.5 * t)
            q_null_des[5] += 0.60 * np.sin(2.0 * np.pi * 0.5 * t)
            tau_null_extra = np.array([0.0, 12.0, -12.0, 6.0, 6.0, 4.0]) * np.sin(2.0 * np.pi * 1.5 * t)

            tau, info = ctrl.compute_torque(
                state, p_des, v_des, a_des, q_null_des, tau_null_extra=tau_null_extra
            )
            env.step(tau)

            log["t"][k] = t
            log["p"][k] = state["p"]
            log["p_des"][k] = p_des
            log["e_pos_norm"][k] = float(np.linalg.norm(info["e_pos"]))
            log["q"][k] = state["q"]
            log["q_null_err"][k] = info["q_null_err"]
            log["accel_leak"][k] = info["accel_leak"]
            log["consistency_err"][k] = info["consistency_err"]

        np.savez_compressed(DATA_DIR / f"exp4_{mode}.npz", **log)

        metrics[mode] = {
            "ee_pos_rmse_mm": round(float(np.sqrt(np.mean(log["e_pos_norm"] ** 2))) * 1000.0, 3),
            "ee_pos_max_mm": round(float(np.max(log["e_pos_norm"])) * 1000.0, 3),
            "mean_accel_leak_m_s2": round(float(np.mean(log["accel_leak"])), 6),
            "max_accel_leak_m_s2": round(float(np.max(log["accel_leak"])), 6),
            "max_consistency_norm": float(f"{np.max(log['consistency_err']):.3e}"),
            "mean_q_null_err_rad": round(float(np.mean(log["q_null_err"])), 3),
        }

    return metrics


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("Running Experiment 1: Surface Wiping (Nominal, Shifted +15 mm, Tilted 5 deg)...")
    m1 = run_experiment_1_wiping()
    print("Running Experiment 2: Hooke's Law Numerical Check & F/T Sensor Verification...")
    m2 = run_experiment_2_hookes_law()
    print("Running Experiment 3: Variable Impedance Instability & Stabilization (Kronander-Billard)...")
    m3 = run_experiment_3_vic_stability()
    print("Running Experiment 4: Null-Space Dynamic Consistency (Khatib 1987)...")
    m4 = run_experiment_4_nullspace()

    all_metrics = {
        "exp1_wiping": m1,
        "exp2_hookes_law": m2,
        "exp3_vic_stability": m3,
        "exp4_nullspace": m4,
    }
    out_path = RESULTS_DIR / "metrics.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_metrics, f, indent=2)

    print(f"\nSaved metrics to {out_path}\n")
    print(json.dumps(all_metrics, indent=2))


if __name__ == "__main__":
    main()
