"""Interactive 3D MuJoCo viewer with live 3D force arrows, trajectories, and wiped surface trails.

Examples:
    python scripts/run_viewer.py --exp exp1 --table shifted --controller stiff_osc --loop
    python scripts/run_viewer.py --exp exp1 --table shifted --controller hybrid_force --loop
    python scripts/run_viewer.py --exp exp1 --table tilted  --controller fixed_impedance --loop
    python scripts/run_viewer.py --exp exp3 --vic-mode naive --loop
    python scripts/run_viewer.py --exp exp3 --vic-mode lyapunov --loop
    python scripts/run_viewer.py --exp exp4 --null-mode kinematic --loop
    python scripts/run_viewer.py --exp exp4 --null-mode dynamic --loop
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
import numpy as np
import mujoco
import mujoco.viewer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.env import UR5eInteractionEnv, TableConfig, R_VERTICAL_DOWN, TABLE_CENTER_XY
from src.trajectories import WipingTrajectory, FreeSpaceCircleTrajectory, ReferencePoint
from src.controllers import (
    StiffOSCController,
    CartesianImpedanceController,
    HybridForcePositionController,
    VariableImpedanceController,
    NullSpaceOSCController,
)
from src.viz import (
    draw_force_arrow,
    draw_polyline,
    draw_colored_contact_trail,
    draw_vic_equilibrium_indicator,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Live 3D MuJoCo viewer for UR5e FORC Track 1 experiments.")
    p.add_argument("--exp", choices=["exp1", "exp3", "exp4"], default="exp1",
                   help="Which experiment to visualize live (default: exp1)")
    p.add_argument("--table", choices=["flat", "shifted", "tilted"], default="shifted",
                   help="Experiment 1 table scenario (default: shifted +15 mm)")
    p.add_argument("--controller", choices=["stiff_osc", "fixed_impedance", "hybrid_force", "stable_vic"],
                   default="hybrid_force", help="Experiment 1 controller (default: hybrid_force)")
    p.add_argument("--vic-mode", choices=["fixed", "naive", "lyapunov", "energy_tank"], default="naive",
                   help="Experiment 3 variable impedance mode (default: naive)")
    p.add_argument("--null-mode", choices=["none", "kinematic", "dynamic"], default="dynamic",
                   help="Experiment 4 null-space projector mode (default: dynamic)")
    p.add_argument("--loop", action="store_true", help="Loop the simulation continuously until window is closed")
    p.add_argument("--headless-check", action="store_true", help="Run 20 steps without GUI to verify setup")
    return p.parse_args()


def _setup_exp(args: argparse.Namespace):
    if args.exp == "exp1":
        table_map = {
            "flat": TableConfig(height_offset=0.0, tilt_y_deg=0.0),
            "shifted": TableConfig(height_offset=0.015, tilt_y_deg=0.0),
            "tilted": TableConfig(height_offset=0.0, tilt_y_deg=5.0),
        }
        env = UR5eInteractionEnv(table_cfg=table_map[args.table])
        traj = WipingTrajectory(f_wipe_desired=10.0)
        ref0 = traj.evaluate(0.0)
        env.reset(ee_start_pos=ref0.p_des, ee_start_rot=ref0.R_des)

        # Precompute 3D reference wiping curve projected cleanly onto the physical table surface
        ts = np.linspace(traj.t_approach_end, traj.t_wipe_end, 110)
        ref_curve = []
        for t_s in ts:
            p_r = traj.evaluate(float(t_s)).p_des.copy()
            p_r[2] = env.true_table_height_at(p_r[0], p_r[1]) + 0.0025
            ref_curve.append(p_r)

        if args.controller == "stiff_osc":
            ctrl = StiffOSCController(kp_pos=1200.0, kp_rot=400.0, zeta=1.0)
        elif args.controller == "fixed_impedance":
            ctrl = CartesianImpedanceController(kp_xy=800.0, kp_z=250.0, kp_rot=50.0, zeta=1.0)
        elif args.controller == "hybrid_force":
            ctrl = HybridForcePositionController(
                f_desired=10.0, kp_pos=750.0, kp_rot=350.0,
                k_fp=0.40, k_fi=8.0, k_fv=55.0, force_threshold=0.5,
                use_wrist_sensor=True, dt=env.dt,
            )
        else:
            ctrl = VariableImpedanceController(
                mode="lyapunov", kp_xy=800.0, kp_rot=50.0,
                k_z_init=1400.0, k_z_min=250.0, k_z_max=1400.0,
                zeta_xy=1.0, zeta_z=1.0, alpha_ratio=0.5, dt=env.dt,
            )
        return env, ctrl, {"traj": traj, "ref_curve": ref_curve}, traj.t_total

    if args.exp == "exp3":
        env = UR5eInteractionEnv(table_cfg=TableConfig(present=False))
        p_eq = np.array([TABLE_CENTER_XY[0], TABLE_CENTER_XY[1], 0.30], dtype=float)
        p_start = p_eq + np.array([0.0, 0.0, 0.04], dtype=float)
        env.reset(ee_start_pos=p_start, ee_start_rot=R_VERTICAL_DOWN)
        env.set_target_marker(p_eq)
        ctrl_mode = "naive" if args.vic_mode == "fixed" else args.vic_mode
        ctrl = VariableImpedanceController(
            mode=ctrl_mode, kp_xy=900.0, kp_rot=60.0,
            k_z_init=80.0, k_z_min=80.0, k_z_max=1200.0,
            fixed_d_z=16.0, alpha_ratio=0.5,
            e_tank_init=0.02, e_tank_min=0.002, e_tank_max=0.40, dt=env.dt,
        )
        ref = ReferencePoint(p_eq, R_VERTICAL_DOWN.copy(), np.zeros(6), np.zeros(6), "free_space", False)
        return env, ctrl, {"ref": ref}, 6.0

    # exp4
    env = UR5eInteractionEnv(table_cfg=TableConfig(present=False))
    traj = FreeSpaceCircleTrajectory(center=np.array([0.48, 0.0, 0.30]), radius=0.07, period=3.0)
    p0, _, _ = traj.evaluate(0.0)
    env.reset(ee_start_pos=p0, ee_start_rot=R_VERTICAL_DOWN)
    ctrl = NullSpaceOSCController(
        null_mode=args.null_mode, kp_pos=300.0, kd_pos=35.0, kp_null=30.0, kd_null=5.0, reg=1e-8
    )
    ref_circle = [traj.evaluate(float(t_s))[0] for t_s in np.linspace(0.0, 3.0, 80)]
    return env, ctrl, {"traj": traj, "q_start": env.data.qpos.copy(), "ref_circle": ref_circle}, 6.0


def _step_once(args: argparse.Namespace, env: UR5eInteractionEnv, ctrl, ctx: dict, trail: dict, step_idx: int):
    st = env.get_state()
    t = st["t"]

    if args.exp == "exp1":
        ref = ctx["traj"].evaluate(t)
        env.set_target_marker(ref.p_des)
        if args.controller == "stable_vic":
            f_z_now = max(0.0, float(st["f_wrist"][2]))
            k_des = 1400.0 if (ref.phase == "free_space" or (ref.phase == "retract" and f_z_now < 0.5)) else 250.0
            tau, _ = ctrl.compute_torque(st, ref, k_z_desired=k_des)
        else:
            tau, _ = ctrl.compute_torque(st, ref)
        env.step(tau)
        if step_idx % 12 == 0 and ref.phase in ("approach", "wiping"):
            trail["pts"].append(st["p"].copy())
            trail["fz"].append(float(st["f_contact"][2]))
            if len(trail["pts"]) > 260:
                trail["pts"].pop(0); trail["fz"].pop(0)
        msg = (f"t={t:4.2f}s | phase={ref.phase:10s} | Fz={st['f_contact'][2]:5.1f} N | "
               f"e_xy={np.linalg.norm(ref.p_des[:2]-st['p'][:2])*1000:4.1f} mm")
        return msg, st, {"k_z": 0.0}

    if args.exp == "exp3":
        ref = ctx["ref"]
        e_z = float(ref.p_des[2] - st["p"][2])
        edot_z = float(-st["xdot"][2])
        k_des = 80.0 if args.vic_mode == "fixed" else 80.0 + (1200.0 - 80.0) / (1.0 + np.exp(400.0 * (e_z * edot_z)))
        tau, info = ctrl.compute_torque(st, ref, k_z_desired=k_des)
        env.step(tau)
        msg = (f"t={t:4.2f}s | e_z={e_z*1000:+6.1f} mm | Kz={info['k_z']:6.1f} N/m | "
               f"V_a={info['V_alpha']:.4f} J | tank={info['e_tank']:.3f} J")
        return msg, st, info

    traj = ctx["traj"]
    p_des, v_des, a_des = traj.evaluate(t)
    env.set_target_marker(p_des)
    q_null = ctx["q_start"].copy()
    q_null[3] += 0.45 * np.sin(2.0 * np.pi * 0.5 * t)
    q_null[5] += 0.60 * np.sin(2.0 * np.pi * 0.5 * t)
    tau_extra = np.array([0.0, 12.0, -12.0, 6.0, 6.0, 4.0]) * np.sin(2.0 * np.pi * 1.5 * t)
    tau, info = ctrl.compute_torque(st, p_des, v_des, a_des, q_null, tau_null_extra=tau_extra)
    env.step(tau)
    if step_idx % 10 == 0:
        trail["pts"].append(st["p"].copy())
        if len(trail["pts"]) > 220:
            trail["pts"].pop(0)
    msg = f"t={t:4.2f}s | |e_p|={np.linalg.norm(info['e_pos'])*1000:5.2f} mm | leak={info['accel_leak']:6.3f} m/s^2"
    return msg, st, info


def _update_user_overlays(args: argparse.Namespace, user_scn: mujoco.MjvScene, ctx: dict, trail: dict, st: dict, info: dict) -> None:
    user_scn.ngeom = 0
    if args.exp == "exp1":
        draw_polyline(user_scn, ctx["ref_curve"], np.array([0.45, 0.85, 1.0, 0.38], dtype=np.float32), radius=0.0018)
        draw_colored_contact_trail(user_scn, trail["pts"], trail["fz"], radius=0.0046)
        draw_force_arrow(user_scn, st["p"], st["f_contact"])
    elif args.exp == "exp3":
        draw_vic_equilibrium_indicator(
            user_scn, ctx["ref"].p_des, st["p"], info.get("k_z", 80.0),
            is_unstable_color=(args.vic_mode == "naive"),
        )
    else:
        draw_polyline(user_scn, ctx["ref_circle"], np.array([0.45, 0.85, 1.0, 0.45], dtype=np.float32), radius=0.0020)
        col = np.array([0.96, 0.24, 0.24, 0.92], dtype=np.float32) if args.null_mode == "kinematic" else np.array([0.16, 0.74, 0.96, 0.92], dtype=np.float32)
        draw_polyline(user_scn, trail["pts"], col, radius=0.0038)


def main() -> None:
    args = parse_args()
    env, ctrl, ctx, t_total = _setup_exp(args)
    trail = {"pts": [], "fz": []}

    if args.headless_check:
        for k in range(20):
            msg, _, _ = _step_once(args, env, ctrl, ctx, trail, k)
        print("Headless check OK:", msg)
        return

    print(f"Launching studio 3D MuJoCo viewer: exp={args.exp} (close window to exit)...")
    with mujoco.viewer.launch_passive(env.model, env.data) as viewer:
        viewer.cam.lookat[:] = [0.34, 0.0, 0.22]
        viewer.cam.distance = 1.55
        viewer.cam.azimuth = 132.0
        viewer.cam.elevation = -20.0

        step_count = 0
        while viewer.is_running():
            t0 = time.perf_counter()
            if env.data.time >= t_total:
                if args.loop:
                    env, ctrl, ctx, t_total = _setup_exp(args)
                    trail = {"pts": [], "fz": []}
                    step_count = 0
                else:
                    viewer.sync()
                    time.sleep(0.02)
                    continue

            msg, st, info = _step_once(args, env, ctrl, ctx, trail, step_count)
            step_count += 1
            if step_count % 5 == 0:
                _update_user_overlays(args, viewer.user_scn, ctx, trail, st, info)
            if step_count % 100 == 0:
                print(msg)

            viewer.sync()
            dt_sleep = env.dt - (time.perf_counter() - t0)
            if dt_sleep > 0:
                time.sleep(dt_sleep)


if __name__ == "__main__":
    main()
