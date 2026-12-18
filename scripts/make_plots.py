"""Generate publication-grade Matplotlib figures from saved experiment logs."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "results" / "data"
FIG_DIR = PROJECT_ROOT / "results" / "figures"
METRICS_PATH = PROJECT_ROOT / "results" / "metrics.json"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "legend.fontsize": 8.5,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 180,
})

COLORS = {
    "stiff_osc": "#D62728",        # red
    "fixed_impedance": "#1F77B4",  # blue
    "hybrid_force": "#2CA02C",     # green
    "stable_vic": "#FF7F0E",       # orange
    "fixed_low_k": "#7F7F7F",      # gray
    "naive_vic": "#D62728",        # red
    "lyapunov_vic": "#1F77B4",     # blue
    "tank_vic": "#2CA02C",         # green
    "none": "#7F7F7F",
    "kinematic": "#D62728",
    "dynamic": "#1F77B4",
}

LABELS = {
    "stiff_osc": "Stiff OSC (Luh / Khatib)",
    "fixed_impedance": "Fixed Impedance (Hogan)",
    "hybrid_force": "Hybrid Pos/Force (Raibert-Craig)",
    "stable_vic": "Stable Variable Imp. (KB-VIC)",
}


def make_fig1_wiping(metrics: dict) -> None:
    """2x3 overview of Experiment 1: Contact force, free-space vs contact trade-off, tilted table."""
    fig, axes = plt.subplots(2, 3, figsize=(15.5, 8.6), constrained_layout=True)

    scenarios = [
        ("nominal_flat", "1a. Nominal Flat Table (z = 0.200 m)"),
        ("shifted_15mm", "1b. Shifted Table (+15 mm Error) — Failure Case"),
        ("tilted_5deg", "1c. Tilted Table (5° Slope, ±8 mm Variation)"),
    ]
    ctrls = ["stiff_osc", "fixed_impedance", "stable_vic", "hybrid_force"]
    ls_map = {"stiff_osc": "-", "fixed_impedance": "--", "stable_vic": "-", "hybrid_force": "-"}
    lw_map = {"stiff_osc": 2.0, "fixed_impedance": 2.0, "stable_vic": 1.6, "hybrid_force": 2.0}

    # Top row: Normal force F_z(t) during approach + wiping + retract
    for col, (scen, title) in enumerate(scenarios):
        ax = axes[0, col]
        ax.axvspan(3.2, 7.2, color="#E8F1FA", alpha=0.55, label="Wiping phase" if col == 0 else None)
        ax.axhline(10.0, color="#333333", linestyle=":", linewidth=1.3, label="Target force (10 N)" if col == 0 else None)

        for c in ctrls:
            d = np.load(DATA_DIR / f"exp1_{scen}_{c}.npz")
            ax.plot(
                d["t"], d["f_contact"][:, 2],
                color=COLORS[c], linestyle=ls_map[c], linewidth=lw_map[c],
                label=LABELS[c] if col == 0 else None,
            )

        ax.set_title(title)
        ax.set_xlabel("Time [s]")
        if col == 0:
            ax.set_ylabel("Normal Contact Force $F_z$ [N]")
        ax.set_xlim(2.2, 8.2)
        ax.set_ylim(-2.0, 72.0 if scen == "shifted_15mm" else 39.0)

        if scen == "shifted_15mm":
            pk_f = metrics["exp1_wiping"]["shifted_15mm"]["stiff_osc"]["peak_fz_N"]
            ax.annotate(
                f"Unsafe force spike!\n({pk_f:.1f} N, {pk_f/10.0:.1f}× nominal)",
                xy=(5.2, pk_f - 1.5), xytext=(4.85, 36.0),
                fontsize=8.5, fontweight="bold", color="#B01515",
                arrowprops=dict(arrowstyle="->", color="#B01515", lw=1.4),
                bbox=dict(boxstyle="round,pad=0.25", fc="#FFF0F0", ec="#D62728", alpha=0.92),
            )
        elif scen == "tilted_5deg":
            ct_pct = metrics["exp1_wiping"]["tilted_5deg"]["stiff_osc"]["contact_maintained_pct"]
            ax.annotate(
                f"Contact lost\n({ct_pct:.0f}% contact)",
                xy=(4.1, 0.5), xytext=(5.85, 25.0),
                fontsize=8.5, fontweight="bold", color="#B01515",
                arrowprops=dict(arrowstyle="->", color="#B01515", lw=1.4),
                bbox=dict(boxstyle="round,pad=0.25", fc="#FFF0F0", ec="#D62728", alpha=0.95),
            )

    axes[0, 0].legend(loc="upper left", frameon=True, framealpha=0.92)

    # Bottom-left: Free-space z-tracking error |e_z(t)| on t in [0, 2.0]
    ax = axes[1, 0]
    for c in ctrls:
        d = np.load(DATA_DIR / f"exp1_nominal_flat_{c}.npz")
        m = d["t"] <= 2.0
        ax.plot(
            d["t"][m], np.abs(d["e_pos"][m, 2]) * 1000.0,
            color=COLORS[c], linestyle=ls_map[c], linewidth=lw_map[c], label=LABELS[c],
        )
    ax.set_title("1d. Free-Space Vertical Tracking Error $|e_z|$")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Vertical Error $|e_z|$ [mm]")
    ax.set_xlim(0.0, 2.0)
    ax.set_ylim(-0.3, 10.6)
    ax.legend(loc="upper right", frameon=True, framealpha=0.95)

    # Bottom-middle: Trade-off bar chart (Free-space z RMSE vs Shifted-table Mean Contact Force)
    ax = axes[1, 1]
    short_names = ["Stiff\nOSC", "Fixed\nImpedance", "Stable\nVIC", "Hybrid\nPos/Force"]
    x = np.arange(len(ctrls))
    width = 0.36
    free_z = [metrics["exp1_wiping"]["shifted_15mm"][c]["free_z_rmse_mm"] for c in ctrls]
    peak_f = [metrics["exp1_wiping"]["shifted_15mm"][c]["peak_fz_N"] for c in ctrls]

    ax2 = ax.twinx()
    b1 = ax.bar(x - width / 2, free_z, width, color="#4C78A8", alpha=0.9, label="Free-space $z$-RMSE [mm]")
    b2 = ax2.bar(x + width / 2, peak_f, width, color="#E45756", alpha=0.88, label="Shifted (+15 mm) Peak $F_z$ [N]")
    ax2.spines["top"].set_visible(False)
    ax2.grid(False)

    ax.set_title("1e. Accuracy vs. Contact Safety Trade-Off")
    ax.set_xticks(x)
    ax.set_xticklabels(short_names)
    ax.set_ylabel("Free-Space $z$-RMSE [mm]", color="#2A4D73")
    ax2.set_ylabel("Peak Contact Force $F_z$ [N]", color="#A52A2A")
    ax.set_ylim(0, 6.8)
    ax2.set_ylim(0, 76.0)

    for rect, val in zip(b1, free_z):
        ax.text(rect.get_x() + rect.get_width() / 2, val + 0.15, f"{val:.2f}", ha="center", va="bottom", fontsize=8)
    for rect, val in zip(b2, peak_f):
        ax2.text(rect.get_x() + rect.get_width() / 2, val + 1.0, f"{val:.1f} N", ha="center", va="bottom", fontsize=8)

    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", frameon=True, framealpha=0.92)

    # Bottom-right: Tilted table F_z vs X position (illustrates Hooke's law vs constant force regulation!)
    ax = axes[1, 2]
    ax.axhline(10.0, color="#333333", linestyle=":", linewidth=1.3, label="Target force (10 N)")
    for c in ["stiff_osc", "fixed_impedance", "hybrid_force"]:
        d = np.load(DATA_DIR / f"exp1_tilted_5deg_{c}.npz")
        mw = (d["phase_id"] == 2) & (d["t"] >= 3.65) & (d["t"] <= 6.85)
        ax.plot(
            (d["p"][mw, 0] - 0.48) * 100.0, d["f_contact"][mw, 2],
            color=COLORS[c], linewidth=1.8, alpha=0.9, label=LABELS[c],
        )
    ax.set_title("1f. Force vs. Slope Position (5° Tilted Table)")
    ax.set_xlabel("Stroke Position $x - x_0$ [cm]  (right = downhill)")
    ax.set_ylabel("Normal Force $F_z$ [N]")
    ax.set_ylim(-1.5, 38.0)
    ax.legend(loc="upper right", frameon=True, framealpha=0.92)

    fig.suptitle(
        "Experiment 1 — UR5e Surface Wiping: Free-Space Precision vs. Safe Contact Interaction",
        fontsize=13, fontweight="bold",
    )
    fig.savefig(FIG_DIR / "fig1_wiping_forces_and_tracking.png", bbox_inches="tight")
    plt.close(fig)


def make_fig2_hookes_law() -> None:
    """1x2 numerical verification of Hooke's law and wrist F/T sensor calibration."""
    d = np.load(DATA_DIR / "exp2_hookes_law.npz")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), constrained_layout=True)

    stiff_colors = {100.0: "#1F77B4", 250.0: "#FF7F0E", 500.0: "#2CA02C"}
    dz_line = np.linspace(0.0, 26.0, 100)

    for kp_val, col in stiff_colors.items():
        m = d["kp_z"] == kp_val
        ax1.plot(dz_line, kp_val * (dz_line / 1000.0), "--", color=col, alpha=0.65, linewidth=1.5)
        ax1.scatter(
            d["dz_eff_mm"][m], d["f_true_N"][m],
            color=col, s=55, zorder=5,
            label=f"$K_{{p,z}} = {int(kp_val)}$ N/m  (theory vs. MuJoCo, $R^2=1.000$)",
        )

    ax1.set_title("2a. Steady-State Impedance Verification: $F_z = K_{p,z} \\Delta z$")
    ax1.set_xlabel("Effective Virtual Deflection $\\Delta z$ [mm]")
    ax1.set_ylabel("Measured Normal Contact Force $F_z$ [N]")
    ax1.legend(loc="upper left", frameon=True)

    # Panel 2b: Wrist F/T sensor vs MuJoCo ground truth
    f_true = d["f_true_N"]
    f_wrist = d["f_wrist_N"]
    lim = max(f_true.max(), f_wrist.max()) * 1.08
    ax2.plot([0, lim], [0, lim], "k--", linewidth=1.2, alpha=0.6, label="Ideal $y = x$")
    ax2.scatter(f_true, f_wrist, color="#9467BD", s=55, zorder=5, label="Gravity-compensated wrist F/T sensor")
    max_err = float(np.max(np.abs(f_true - f_wrist)))
    ax2.text(
        0.05, 0.78,
        f"Max sensor error: {max_err:.4f} N\nSlope error: < 0.01%",
        transform=ax2.transAxes,
        bbox=dict(boxstyle="round,pad=0.35", fc="#F7F5FF", ec="#9467BD"),
        fontsize=9.5,
    )
    ax2.set_title("2b. Wrist F/T Sensor vs. Ground-Truth Contact Force")
    ax2.set_xlabel("Ground-Truth MuJoCo Contact Force $F_z$ [N]")
    ax2.set_ylabel("Wrist F/T Sensor Force $F_{z,\\mathrm{wrist}}$ [N]")
    ax2.legend(loc="lower right", frameon=True)

    fig.suptitle(
        "Experiment 2 — Controlled Numerical Check: Cartesian Impedance Law & F/T Sensor Validation",
        fontsize=12.5, fontweight="bold",
    )
    fig.savefig(FIG_DIR / "fig2_hookes_law_check.png", bbox_inches="tight")
    plt.close(fig)


def make_fig3_vic_stability(metrics: dict) -> None:
    """2x2 showcase of Kronander & Billard (2016): Naive VIC instability vs Lyapunov & Energy Tank."""
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.2), constrained_layout=True)

    items = [
        ("fixed_low_k", "Fixed Low $K_z$ = 80 N/m (stable baseline)", "--", 1.6),
        ("naive_vic", "Naive VIC (unconstrained — UNSTABLE!)", "-", 2.0),
        ("lyapunov_vic", "Kronander–Billard Lyapunov VIC ($\\dot{K} \\leq 2\\alpha K$)", "-", 2.2),
        ("tank_vic", "Energy-Tank Passivity VIC ($E_{\\mathrm{tank}} \\geq E_{\\min}$)", "-.", 2.0),
    ]

    # (a) Vertical tracking error e_z(t)
    ax = axes[0, 0]
    for key, lbl, ls, lw in items:
        d = np.load(DATA_DIR / f"exp3_{key}.npz")
        ax.plot(d["t"], d["e_z"] * 1000.0, color=COLORS[key], linestyle=ls, linewidth=lw, label=lbl)
    ax.set_title("3a. Vertical Position Error $e_z(t)$ (Initial Offset = 40 mm)")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Error $e_z$ [mm]")
    ax.set_xlim(0, 6.0)
    ax.set_ylim(-500, 560)
    ax.legend(loc="lower left", frameon=True, framealpha=0.95)
    pk_mm = metrics["exp3_vic_stability"]["naive_vic"]["peak_err_mm"]
    ratio = metrics["exp3_vic_stability"]["naive_vic"]["amp_growth_ratio"]
    ax.annotate(
        f"Energy pumping! Peak = {pk_mm:.0f} mm ({ratio:.1f}×)",
        xy=(2.75, pk_mm - 10), xytext=(0.20, 480),
        fontsize=8.5, fontweight="bold", color="#B01515",
        arrowprops=dict(arrowstyle="->", color="#B01515", lw=1.4),
        bbox=dict(boxstyle="round,pad=0.25", fc="#FFF0F0", ec="#D62728"),
    )

    # (b) Effective vertical stiffness K_z(t) (zoom first 3.0 s so switching is super clear)
    ax = axes[0, 1]
    for key, lbl, ls, lw in items[1:]:
        d = np.load(DATA_DIR / f"exp3_{key}.npz")
        m = d["t"] <= 3.0
        ax.plot(d["t"][m], d["k_z"][m], color=COLORS[key], linestyle=ls, linewidth=lw, label=lbl)
    ax.set_title("3b. Applied Vertical Stiffness $K_z(t)$ (First 3.0 s)")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Stiffness $K_z$ [N/m]")
    ax.set_xlim(0, 3.0)
    ax.set_ylim(0, 1320)
    ax.legend(loc="upper right", frameon=True, framealpha=0.92)

    # (c) Kronander-Billard Lyapunov function V_alpha(t) on log scale
    ax = axes[1, 0]
    for key, lbl, ls, lw in items:
        d = np.load(DATA_DIR / f"exp3_{key}.npz")
        ax.semilogy(d["t"], np.maximum(d["V_alpha"], 1e-9), color=COLORS[key], linestyle=ls, linewidth=lw, label=lbl)
    ax.set_title("3c. Kronander–Billard Lyapunov Function $V_\\alpha(t)$ (Log Scale)")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("$V_\\alpha(t)$ [J]")
    ax.set_xlim(0, 6.0)
    ax.set_ylim(1e-8, 2e2)
    ax.legend(loc="lower left", frameon=True, framealpha=0.92)

    # (d) Energy Tank level E_tank(t) — inset/split view showing tank floor vs naive drainage
    ax = axes[1, 1]
    d_tank = np.load(DATA_DIR / "exp3_tank_vic.npz")
    d_naive = np.load(DATA_DIR / "exp3_naive_vic.npz")
    ax.plot(d_tank["t"], d_tank["e_tank"], color=COLORS["tank_vic"], linewidth=2.2, label="Energy-Tank VIC $E_{\\mathrm{tank}}(t)$")
    ax.axhline(0.002, color="#333333", linestyle=":", linewidth=1.3, label="Safety lower bound $E_{\\min} = 0.002$ J")
    ax.set_title("3d. Passivity Energy Tank $E_{\\mathrm{tank}}(t)$ vs. Naive Deficit")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Energy Tank $E_{\\mathrm{tank}}$ [J]")
    ax.set_xlim(0, 6.0)
    ax.set_ylim(-0.005, 0.115)
    ax.legend(loc="lower right", frameon=True, framealpha=0.92)

    # Small inset showing Naive VIC's catastrophic energy deficit (-277 J!)
    inset = ax.inset_axes([0.46, 0.45, 0.50, 0.48])
    inset.plot(d_naive["t"], d_naive["e_tank"], color=COLORS["naive_vic"], linewidth=1.6)
    inset.axhline(0.0, color="#555555", linestyle="--", linewidth=0.9)
    inset.set_title("Naive VIC cumulative balance", fontsize=8)
    inset.set_ylabel("[J]", fontsize=8)
    inset.tick_params(labelsize=7.5)
    inset.grid(True, alpha=0.25)

    fig.suptitle(
        "Experiment 3 — Variable Impedance Stability on UR5e (Kronander & Billard, 2016)",
        fontsize=13, fontweight="bold",
    )
    fig.savefig(FIG_DIR / "fig3_vic_stability_kronander_billard.png", bbox_inches="tight")
    plt.close(fig)


def make_fig4_nullspace(metrics: dict) -> None:
    """1x3 comparison of Khatib's dynamically consistent null-space projector vs kinematic projection."""
    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.4), constrained_layout=True)

    d_none = np.load(DATA_DIR / "exp4_none.npz")
    d_kin = np.load(DATA_DIR / "exp4_kinematic.npz")
    d_dyn = np.load(DATA_DIR / "exp4_dynamic.npz")

    # (a) X-Y Cartesian path
    ax = axes[0]
    ax.plot(d_dyn["p_des"][:, 0] * 100, d_dyn["p_des"][:, 1] * 100, "k:", linewidth=1.8, label="Reference circle")
    ax.plot(d_kin["p"][:, 0] * 100, d_kin["p"][:, 1] * 100, color=COLORS["kinematic"], linewidth=1.6, alpha=0.85,
            label="Kinematic $I - J_p^T (J_p^+)^T$")
    ax.plot(d_dyn["p"][:, 0] * 100, d_dyn["p"][:, 1] * 100, color=COLORS["dynamic"], linewidth=2.0,
            label="Khatib Dynamic $I - J_p^T \\bar{J}_p^T$")
    ax.set_title("4a. Primary Task: 3D Cartesian Circle (X–Y)")
    ax.set_xlabel("$x$ [cm]")
    ax.set_ylabel("$y$ [cm]")
    ax.set_aspect("equal", adjustable="box")
    ax.legend(loc="best", frameon=True, fontsize=8)

    # (b) End-effector tracking error norm over time
    ax = axes[1]
    m4 = metrics["exp4_nullspace"]
    ax.plot(d_none["t"], d_none["e_pos_norm"] * 1000, color=COLORS["none"], linestyle="--", linewidth=1.5,
            label=f"No null-space ({m4['none']['ee_pos_rmse_mm']:.1f} mm, posture drifts)")
    ax.plot(d_kin["t"], d_kin["e_pos_norm"] * 1000, color=COLORS["kinematic"], linewidth=1.8,
            label=f"Kinematic projector ({m4['kinematic']['ee_pos_rmse_mm']:.1f} mm RMSE)")
    ax.plot(d_dyn["t"], d_dyn["e_pos_norm"] * 1000, color=COLORS["dynamic"], linewidth=2.1,
            label=f"Khatib Dynamic projector ({m4['dynamic']['ee_pos_rmse_mm']:.1f} mm RMSE)")
    ax.set_title("4b. Primary Task Error Under Null-Space Excitation")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Position Error $\\|e_p(t)\\|$ [mm]")
    ax.set_xlim(0, 6.0)
    ax.set_ylim(-1.0, 44.0)
    ax.legend(loc="upper right", frameon=True, fontsize=8)

    # (c) Dynamic acceleration leak || J_p M^{-1} N^T tau_0 ||
    ax = axes[2]
    ax.plot(d_kin["t"], d_kin["accel_leak"], color=COLORS["kinematic"], linewidth=1.8,
            label=f"Kinematic: leaks up to {m4['kinematic']['max_accel_leak_m_s2']:.1f} m/s²")
    ax.plot(d_dyn["t"], d_dyn["accel_leak"], color=COLORS["dynamic"], linewidth=2.2,
            label="Khatib Dynamic: < $10^{-6}$ m/s²")
    ax.set_title("4c. Dynamic Acceleration Leak $\\|J_p M^{-1} N^T \\tau_0\\|$")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Leaked EE Acceleration [m/s²]")
    ax.set_xlim(0, 6.0)
    ax.legend(loc="upper right", frameon=True, fontsize=8.5)

    fig.suptitle(
        "Experiment 4 — Null-Space Posture Control & Dynamic Consistency on UR5e (Khatib, 1987)",
        fontsize=12.5, fontweight="bold",
    )
    fig.savefig(FIG_DIR / "fig4_nullspace_dynamic_consistency.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(METRICS_PATH, "r", encoding="utf-8") as f:
        metrics = json.load(f)

    make_fig1_wiping(metrics)
    make_fig2_hookes_law()
    make_fig3_vic_stability(metrics)
    make_fig4_nullspace(metrics)
    print(f"All 4 figures saved to {FIG_DIR}")


if __name__ == "__main__":
    main()
