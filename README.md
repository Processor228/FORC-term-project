# UR5e Operational-Space, Impedance, Hybrid Force-Position, and Stability-Guaranteed Variable Impedance Control

**FORC Term Project — Track 1: Manipulator Motion, Operational Space, and Interaction**

A CPU-scale MuJoCo simulation study investigating the fundamental trade-off between **free-space tracking accuracy** and **safe physical contact interaction** on a torque-controlled **UR5e** manipulator (500 Hz).

> **Central research question:** *When does accurate free-space tracking help during contact, and when does it make interaction unsafe—and when does online stiffness adaptation itself become unstable?*

![UR5e MuJoCo Scene Overview](results/figures/fig5_scene_overview_strip.png)

---

## Key Contributions & Controlled Experiments

1. **Experiment 1 — Surface Wiping Under Uncertainty (Free-Space vs. Contact Trade-Off):**
   Compares **Stiff OSC** (Luh et al., 1980; Khatib, 1987), **Fixed Cartesian Impedance** (Hogan, 1985), **Hybrid Position/Force** (Raibert & Craig, 1981; Khatib, 1987), and **Stability-Guaranteed Variable Impedance** (Bogdanovic et al., 2020; Kronander & Billard, 2016) across a nominal flat table, a **+15 mm shifted table** (Failure Case #1), and a **5° tilted table**.
2. **Experiment 2 — Controlled Numerical Check (Hooke's Law & Wrist F/T Sensor Validation):**
   Verifies steady-state Cartesian impedance $F_z = K_{p,z}\Delta z$ across $K_{p,z} \in \{100, 250, 500\}\text{ N/m}$ ($R^2 = 1.0000$, slope error $< 0.01\%$) and gravity-compensated wrist F/T sensor accuracy against MuJoCo ground-truth contact forces (`< 0.001 N` error).
3. **Experiment 3 — Variable Impedance Instability & Stabilization (Failure Case #2 — Kronander & Billard, 2016):**
   Demonstrates energy pumping ($+\tfrac{1}{2}\dot{K}_z e_z^2 > 0$) under unconstrained stiffness modulation on the UR5e (**40 mm → 455 mm** instability, 11.4× growth) and eliminates it using both **Kronander–Billard Lyapunov rate-limiting** ($\dot{K}_z \le 2\alpha K_z$) and a **Passivity Energy Tank** ($E_{\text{tank}} \ge E_{\min}$).
4. **Experiment 4 — Null-Space Posture Control & Dynamic Consistency (Khatib, 1987):**
   Compares naive kinematic null-space projection $I - J_p^T (J_p^+)^T$ against Khatib's dynamically consistent projector $I - J_p^T \bar{J}_p^T$ on a 3D Cartesian circle with vigorous null-space posture excitation, verifying $\|J_p M^{-1} N_{\text{dyn}}^T\| < 10^{-7}$ and a **10× reduction** in primary-task tracking error.

---

## Quantitative Results Summary

### Experiment 1: Surface Wiping Benchmark (Target Contact Force $F_{z,d} = 10\text{ N}$)

| Scenario | Controller | Free-Space $z$-RMSE [mm] | Wiping $xy$-RMSE [mm] | Peak $F_z$ [N] | Mean Wiping $F_z \pm \sigma$ [N] | Contact Maintained |
|---|---|---:|---:|---:|---:|---:|
| **Nominal Flat** | Stiff OSC | **0.02** | **0.40** | 10.80 | 8.98 ± 0.67 | 100.0% |
| | Fixed Impedance ($K_z=250$) | 5.14 | 5.02 | 13.35 | 10.32 ± 0.87 | 100.0% |
| | Stable VIC ($1400 \to 250$) | 1.46 | 5.02 | 13.35 | 10.32 ± 0.87 | 100.0% |
| | Hybrid Pos/Force | **0.03** | 0.58 | 19.05 | **10.04 ± 0.34** | 100.0% |
| **Shifted +15 mm** | Stiff OSC *(Failure Case)* | 0.02 | 10.84 | **63.79** | **58.75 ± 3.41** | 100.0% |
| | Fixed Impedance | 5.14 | 5.12 | 27.26 | 14.05 ± 0.78 | 100.0% |
| | Stable VIC | 1.46 | 5.12 | 28.23 | 14.05 ± 0.78 | 100.0% |
| | Hybrid Pos/Force | 0.03 | 6.03 | **22.42** | **10.03 ± 0.33** | 100.0% |
| **Tilted 5° Slope** | Stiff OSC *(Contact Loss)* | 0.02 | 3.09 | 34.26 | 10.98 ± 13.18 | **49.0%** |
| | Fixed Impedance | 5.14 | 5.32 | 13.77 | 10.13 ± 1.34 | 100.0% |
| | Stable VIC | 1.46 | 5.32 | 13.77 | 10.13 ± 1.34 | 100.0% |
| | Hybrid Pos/Force | 0.03 | **2.36** | 17.15 | **10.10 ± 0.48** | 100.0% |

![Experiment 1 Wiping Results](results/figures/fig1_wiping_forces_and_tracking.png)

### Experiment 3: Variable Impedance Stability (Initial Vertical Offset = 40 mm, $D_z = 16\text{ N}\cdot\text{s/m}$)

| Controller | Peak $|e_z|$ [mm] | Growth Ratio | Final 1s RMS [mm] | Peak $H_{\text{mech}}$ [J] | Min $E_{\text{tank}}$ [J] | Stable? |
|---|---:|---:|---:|---:|---:|:---:|
| Fixed Low $K_z = 80\text{ N/m}$ | 40.00 | 1.00× | 0.01 | 0.064 | 0.050 | Yes |
| **Naive VIC (Unconstrained)** | **455.05** | **11.38×** | **294.84** | **124.688** | **−426.44** | **NO** |
| **Kronander–Billard Lyapunov VIC** | **40.00** | **1.00×** | **0.00** | 0.093 | 0.020 | **Yes** |
| **Energy-Tank Passivity VIC** | **40.00** | **1.00×** | **0.00** | 0.082 | 0.002 | **Yes** |

![Experiment 3 VIC Stability](results/figures/fig3_vic_stability_kronander_billard.png)

### Experiment 2 & Experiment 4 Figures

| Numerical Hooke's Law Check | Khatib Null-Space Dynamic Consistency |
|---|---|
| ![Hooke Check](results/figures/fig2_hookes_law_check.png) | ![Null-Space Check](results/figures/fig4_nullspace_dynamic_consistency.png) |

---

## Side-by-Side MuJoCo Animations

- `results/videos/exp1_shifted_stiff_vs_hybrid.gif` — Stiff OSC (~51 N unsafe drag) vs. Hybrid Position/Force (smooth 10 N) on the +15 mm shifted table.
- `results/videos/exp3_naive_vs_lyapunov_vic.gif` — Naive Variable Impedance instability (303 mm oscillations) vs. Kronander–Billard Lyapunov stabilization.

---

## Quickstart (CPU-Only, ~20 Seconds)

```bash
pip install -r requirements.txt

# 1. Run all 4 controlled experiments and save results/metrics.json
python scripts/run_experiments.py

# 2. Regenerate publication-grade figures (results/figures/*.png)
python scripts/make_plots.py

# 3. Render MuJoCo snapshots and comparison GIFs (results/videos/*.gif)
python scripts/render_videos.py

# 4. Launch live interactive 3D MuJoCo viewer
python scripts/run_viewer.py --exp exp1 --table shifted --controller hybrid_force
python scripts/run_viewer.py --exp exp3 --vic-mode naive
```

---

## Repository Structure & Equation-to-Code Map

```text
forc_ur5e_interaction/
├── assets/universal_robots_ur5e/   # Official MuJoCo Menagerie UR5e meshes & Apache-2.0 license
├── models/ur5e_wiping_scene.xml    # Torque-controlled UR5e (500 Hz), wiping probe, F/T sensor, table
├── src/
│   ├── kinematics.py               # SO(3) log error, Lambda(q), Khatib N_dyn^T vs kinematic N_kin^T
│   ├── env.py                      # Configurable table (height, tilt, friction, solref), F/T gravity comp
│   ├── trajectories.py             # C^2 4-phase wiping trajectory & 3D null-space circle
│   └── controllers.py              # StiffOSC, CartesianImpedance, HybridForcePosition, VariableImpedance, NullSpaceOSC
├── scripts/
│   ├── run_experiments.py          # Full reproducible benchmark suite
│   ├── make_plots.py               # Generates fig1–fig4
│   └── render_videos.py            # Generates fig5 + comparison GIFs
├── results/                        # metrics.json, figures/, videos/, data/
└── docs/
    ├── PRESENTATION_SLIDES_RU.pdf  # 12-slide presentation deck (10–15 min)
    ├── PRESENTATION_SCRIPT_RU.md   # Slide-by-slide speaker script
    └── DEFENSE_CHEAT_SHEET_RU.pdf  # Individual technical defense guide (formulas -> code lines + Q&A)
```

---

## Literature Surveyed (Catalog + 5 Additional Papers)

**From Course Catalog (Track 1):**
- Luh, Walker & Paul (1980), *Resolved-Acceleration Control of Mechanical Manipulators*
- Hogan (1985), *Impedance Control: An Approach to Manipulation*
- Khatib (1987), *A Unified Approach for Motion and Force Control of Robot Manipulators*
- Cheng et al. (2018/2021), *RMPflow: A Computational Graph for Automatic Motion Policy Generation*
- Bogdanovic, Khadiv & Righetti (2020), *Learning Variable Impedance Control for Contact Sensitive Tasks*

**5 Additional Papers Studied:**
- Raibert & Craig (1981), *Hybrid Position/Force Control of Manipulators* (ASME JDSMC)
- Nakanishi, Cory, Mistry, Peters & Schaal (2008), *Operational Space Control: A Theoretical and Empirical Comparison* (IJRR)
- Ott, Mukherjee & Nakamura (2010), *Unified Impedance and Admittance Control* (IEEE ICRA / JIRS 2015)
- Kronander & Billard (2016), *Stability Considerations for Variable Impedance Control* (IEEE T-RO)
- Martín-Martín et al. (2019), *Variable Impedance Control in End-Effector Space (VICES)* (IEEE/RSJ IROS)

---

## Honest Limitations & Future Work

- **Idealized torque actuation & frictionless joints:** UR5e in real hardware is typically velocity/position-controlled with high-ratio Harmonic Drive friction; torque-level impedance on real industrial arms often requires admittance outer loops (Ott et al., 2010) or joint torque sensors.
- **Known surface normal for Hybrid Control:** Our `HybridForcePositionController` assumes the table normal is approximately world $+z$; on steep or unknown curved surfaces, online normal estimation from contact force / sliding velocity is required.
- **Noise-free state & F/T feedback:** Real wrist F/T sensors exhibit drift, bias, and high-frequency vibration noise requiring low-pass filtering, which introduces phase lag and tightens force-loop stability margins.
- **Discrete-time guarantee gap:** Kronander & Billard's Lyapunov proof is formulated in continuous time; at finite control rates (especially below 200 Hz), discrete integration steps and actuator latency can erode passivity margins.

---

## Attribution

UR5e visual meshes and link inertial parameters are sourced from [Google DeepMind MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie) (`universal_robots_ur5e`, Apache-2.0 / BSD-3-Clause licenses preserved in `assets/universal_robots_ur5e/`).
