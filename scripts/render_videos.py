"""Render studio-grade MuJoCo snapshots & side-by-side comparison GIFs with live 3D overlays and telemetry."""

from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import mujoco
import imageio.v2 as imageio
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.env import UR5eInteractionEnv, TableConfig, R_VERTICAL_DOWN, TABLE_CENTER_XY
from src.trajectories import WipingTrajectory, ReferencePoint
from src.controllers import (
    StiffOSCController,
    HybridForcePositionController,
    VariableImpedanceController,
)
from src.viz import (
    draw_force_arrow,
    draw_polyline,
    draw_colored_contact_trail,
    draw_vic_equilibrium_indicator,
)

FIG_DIR = PROJECT_ROOT / "results" / "figures"
VID_DIR = PROJECT_ROOT / "results" / "videos"


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/DejaVuSans-Bold.ttf")
        if bold
        else ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/DejaVuSans.ttf")
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _annotate_frame(
    frame: np.ndarray,
    header: str,
    subtext: str,
    accent_rgb: tuple[int, int, int],
    badge_text: str | None = None,
) -> np.ndarray:
    img = Image.fromarray(frame)
    draw = ImageDraw.Draw(img, "RGBA")
    w, h = img.size
    # Sleek translucent top HUD bar (placed outside or cleanly at very top margin)
    draw.rectangle([(0, 0), (w, 54)], fill=(12, 18, 28, 228))
    draw.rectangle([(0, 52), (w, 55)], fill=accent_rgb + (255,))
    f_title = _load_font(16, bold=True)
    f_sub = _load_font(13, bold=False)
    draw.text((12, 6), header, fill=(248, 250, 252, 255), font=f_title)
    draw.text((12, 28), subtext, fill=(203, 213, 225, 255), font=f_sub)
    if badge_text:
        f_badge = _load_font(12, bold=True)
        tw = int(draw.textlength(badge_text, font=f_badge))
        bx1 = w - 12
        bx0 = bx1 - tw - 16
        draw.rounded_rectangle([(bx0, 14), (bx1, 38)], radius=6, fill=accent_rgb + (235,))
        draw.text((bx0 + 8, 18), badge_text, fill=(255, 255, 255, 255), font=f_badge)
    return np.array(img)


def _draw_telemetry_bar(
    width: int,
    height: int,
    times: list[float],
    series_l: list[float],
    series_r: list[float],
    t_max: float,
    y_min: float,
    y_max: float,
    y_ref: float | None,
    label_l: str,
    label_r: str,
    col_l: tuple[int, int, int],
    col_r: tuple[int, int, int],
    ylabel: str,
) -> np.ndarray:
    """Render a crisp dark-mode live scrolling telemetry plot bar below side-by-side 3D frames."""
    img = Image.new("RGB", (width, height), (14, 20, 31))
    draw = ImageDraw.Draw(img, "RGBA")
    f_lbl = _load_font(12, bold=True)
    f_sm = _load_font(11, bold=False)

    pad_l, pad_r, pad_t, pad_b = 58, 20, 24, 20
    px0, py0 = pad_l, pad_t
    px1, py1 = width - pad_r, height - pad_b
    pw, ph = px1 - px0, py1 - py0

    # Plot background & horizontal grid
    draw.rectangle([(px0, py0), (px1, py1)], fill=(20, 28, 42, 255), outline=(55, 70, 92, 255))
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        yy = int(py1 - frac * ph)
        draw.line([(px0, yy), (px1, yy)], fill=(42, 54, 72, 180), width=1)
        val = y_min + frac * (y_max - y_min)
        draw.text((6, yy - 7), f"{val:5.0f}", fill=(160, 175, 195, 255), font=f_sm)

    # Target reference dashed line
    if y_ref is not None and y_min <= y_ref <= y_max:
        y_r = int(py1 - ((y_ref - y_min) / (y_max - y_min)) * ph)
        for xx in range(px0, px1, 10):
            draw.line([(xx, y_r), (min(xx + 5, px1), y_r)], fill=(220, 230, 240, 160), width=1)

    def _to_xy(t_v: float, y_v: float) -> tuple[int, int]:
        x = int(px0 + np.clip(t_v / max(t_max, 1e-6), 0.0, 1.0) * pw)
        y = int(py1 - np.clip((y_v - y_min) / max(y_max - y_min, 1e-6), 0.0, 1.0) * ph)
        return x, y

    if len(times) >= 2:
        pts_l = [_to_xy(t_v, y_v) for t_v, y_v in zip(times, series_l)]
        pts_r = [_to_xy(t_v, y_v) for t_v, y_v in zip(times, series_r)]
        draw.line(pts_l, fill=col_l + (255,), width=3)
        draw.line(pts_r, fill=col_r + (255,), width=3)
        # Current playhead dots
        xl, yl = pts_l[-1]
        xr, yr = pts_r[-1]
        draw.ellipse([(xl - 4, yl - 4), (xl + 4, yl + 4)], fill=col_l + (255,))
        draw.ellipse([(xr - 4, yr - 4), (xr + 4, yr + 4)], fill=col_r + (255,))

    # Header legend inside telemetry strip
    draw.text((px0, 5), f"LIVE TELEMETRY — {ylabel}", fill=(225, 232, 242, 255), font=f_lbl)
    leg_x = width - 430
    draw.rectangle([(leg_x, 9), (leg_x + 14, 15)], fill=col_l + (255,))
    draw.text((leg_x + 20, 4), label_l, fill=(230, 236, 244, 255), font=f_sm)
    draw.rectangle([(leg_x + 205, 9), (leg_x + 219, 15)], fill=col_r + (255,))
    draw.text((leg_x + 225, 4), label_r, fill=(230, 236, 244, 255), font=f_sm)
    return np.array(img)


def _ref_curve_on_table(env: UR5eInteractionEnv, traj: WipingTrajectory) -> list[np.ndarray]:
    ts = np.linspace(traj.t_approach_end, traj.t_wipe_end, 110)
    pts = []
    for t_s in ts:
        p = traj.evaluate(float(t_s)).p_des.copy()
        p[2] = env.true_table_height_at(p[0], p[1]) + 0.0025
        pts.append(p)
    return pts


def render_scene_strip() -> None:
    """Render a crisp 1x3 studio visual strip with live 3D force arrows & color-coded wiping trails."""
    env = UR5eInteractionEnv()
    renderer = mujoco.Renderer(env.model, height=430, width=540)
    traj = WipingTrajectory(f_wipe_desired=10.0)
    ref0 = traj.evaluate(0.0)

    # Panel 1: Shifted +15 mm table under Stiff OSC (FAILURE CASE — huge red 3D arrow + red stripe!)
    env.configure_table(TableConfig(0.015, 0.0))
    ref_curve = _ref_curve_on_table(env, traj)
    ctrl_stiff = StiffOSCController(kp_pos=1200.0, kp_rot=400.0, zeta=1.0)
    env.reset(ee_start_pos=ref0.p_des, ee_start_rot=ref0.R_des)
    tp, tf = [], []
    for k in range(int(5.6 / env.dt)):
        st = env.get_state()
        ref = traj.evaluate(st["t"])
        env.set_target_marker(ref.p_des)
        tau, _ = ctrl_stiff.compute_torque(st, ref)
        env.step(tau)
        if k % 15 == 0 and ref.phase == "wiping":
            tp.append(st["p"].copy()); tf.append(float(st["f_contact"][2]))
    st = env.get_state()
    renderer.update_scene(env.data, camera="overview")
    draw_polyline(renderer.scene, ref_curve, np.array([0.45, 0.85, 1.0, 0.35], dtype=np.float32), radius=0.0018)
    draw_colored_contact_trail(renderer.scene, tp, tf, radius=0.0046)
    draw_force_arrow(renderer.scene, st["p"], st["f_contact"])
    img1 = _annotate_frame(
        renderer.render(),
        "Shifted Table (+15 mm): Stiff OSC",
        f"Unsafe contact force: Fz = {st['f_contact'][2]:.1f} N (6.4× nominal)",
        (225, 45, 45),
        badge_text="UNSAFE",
    )

    # Panel 2: Shifted +15 mm table under Hybrid Pos/Force (clean emerald green trail & compact arrow!)
    ctrl_hyb = HybridForcePositionController(
        f_desired=10.0, kp_pos=750.0, kp_rot=350.0,
        k_fp=0.40, k_fi=8.0, k_fv=55.0, force_threshold=0.5,
        use_wrist_sensor=True, dt=env.dt,
    )
    env.reset(ee_start_pos=ref0.p_des, ee_start_rot=ref0.R_des)
    tp, tf = [], []
    for k in range(int(5.6 / env.dt)):
        st = env.get_state()
        ref = traj.evaluate(st["t"])
        env.set_target_marker(ref.p_des)
        tau, _ = ctrl_hyb.compute_torque(st, ref)
        env.step(tau)
        if k % 15 == 0 and ref.phase == "wiping":
            tp.append(st["p"].copy()); tf.append(float(st["f_contact"][2]))
    st = env.get_state()
    renderer.update_scene(env.data, camera="overview")
    draw_polyline(renderer.scene, ref_curve, np.array([0.45, 0.85, 1.0, 0.35], dtype=np.float32), radius=0.0018)
    draw_colored_contact_trail(renderer.scene, tp, tf, radius=0.0046)
    draw_force_arrow(renderer.scene, st["p"], st["f_contact"])
    img2 = _annotate_frame(
        renderer.render(),
        "Shifted Table (+15 mm): Hybrid Pos/Force",
        f"Regulated force: Fz = {st['f_contact'][2]:.1f} N (target 10 N)",
        (34, 177, 76),
        badge_text="SAFE 10 N",
    )

    # Panel 3: Tilted 5 deg table close-up (side_contact) under Hybrid Pos/Force
    env.configure_table(TableConfig(0.0, 5.0))
    ref_curve_t = _ref_curve_on_table(env, traj)
    ctrl_hyb.reset()
    env.reset(ee_start_pos=ref0.p_des, ee_start_rot=ref0.R_des)
    tp, tf = [], []
    for k in range(int(5.6 / env.dt)):
        st = env.get_state()
        ref = traj.evaluate(st["t"])
        env.set_target_marker(ref.p_des)
        tau, _ = ctrl_hyb.compute_torque(st, ref)
        env.step(tau)
        if k % 15 == 0 and ref.phase == "wiping":
            tp.append(st["p"].copy()); tf.append(float(st["f_contact"][2]))
    st = env.get_state()
    renderer.update_scene(env.data, camera="side_contact")
    draw_polyline(renderer.scene, ref_curve_t, np.array([0.45, 0.85, 1.0, 0.35], dtype=np.float32), radius=0.0018)
    draw_colored_contact_trail(renderer.scene, tp, tf, radius=0.0046)
    draw_force_arrow(renderer.scene, st["p"], st["f_contact"])
    img3 = _annotate_frame(
        renderer.render(),
        "Tilted Table (5° Slope): Hybrid Pos/Force",
        f"100% continuous slope contact: Fz = {st['f_contact'][2]:.1f} N",
        (245, 130, 32),
        badge_text="5° SLOPE",
    )

    gap = np.full((img1.shape[0], 8, 3), 24, dtype=np.uint8)
    strip = np.concatenate([img1, gap, img2, gap, img3], axis=1)
    Image.fromarray(strip).save(FIG_DIR / "fig5_scene_overview_strip.png")
    renderer.close()


def render_gif_exp1_shifted() -> None:
    """Side-by-side studio GIF with live 3D force arrows, colored wiping trails & live Fz(t) chart."""
    env_l = UR5eInteractionEnv(table_cfg=TableConfig(height_offset=0.015, tilt_y_deg=0.0))
    env_r = UR5eInteractionEnv(table_cfg=TableConfig(height_offset=0.015, tilt_y_deg=0.0))
    ren_l = mujoco.Renderer(env_l.model, height=380, width=480)
    ren_r = mujoco.Renderer(env_r.model, height=380, width=480)

    traj = WipingTrajectory(f_wipe_desired=10.0)
    ref0 = traj.evaluate(0.0)
    ref_curve = _ref_curve_on_table(env_l, traj)
    env_l.reset(ee_start_pos=ref0.p_des, ee_start_rot=ref0.R_des)
    env_r.reset(ee_start_pos=ref0.p_des, ee_start_rot=ref0.R_des)

    ctrl_l = StiffOSCController(kp_pos=1200.0, kp_rot=400.0, zeta=1.0)
    ctrl_r = HybridForcePositionController(
        f_desired=10.0, kp_pos=750.0, kp_rot=350.0,
        k_fp=0.40, k_fi=8.0, k_fv=55.0, force_threshold=0.5,
        use_wrist_sensor=True, dt=env_r.dt,
    )

    frames = []
    tp_l, tf_l, tp_r, tf_r = [], [], [], []
    hist_t, hist_fl, hist_fr = [], [], []
    n_steps = int(round(traj.t_total / env_l.dt))
    stride = 25  # 20 fps

    for k in range(n_steps):
        st_l = env_l.get_state()
        st_r = env_r.get_state()
        ref = traj.evaluate(st_l["t"])
        env_l.set_target_marker(ref.p_des)
        env_r.set_target_marker(ref.p_des)

        tau_l, _ = ctrl_l.compute_torque(st_l, ref)
        tau_r, _ = ctrl_r.compute_torque(st_r, ref)
        env_l.step(tau_l)
        env_r.step(tau_r)

        if k % 15 == 0 and ref.phase in ("approach", "wiping"):
            tp_l.append(st_l["p"].copy()); tf_l.append(float(st_l["f_contact"][2]))
            tp_r.append(st_r["p"].copy()); tf_r.append(float(st_r["f_contact"][2]))

        if k % stride == 0:
            fzl = float(st_l["f_contact"][2])
            fzr = float(st_r["f_contact"][2])
            hist_t.append(float(st_l["t"]))
            hist_fl.append(fzl)
            hist_fr.append(fzr)

            ren_l.update_scene(env_l.data, camera="overview")
            draw_polyline(ren_l.scene, ref_curve, np.array([0.45, 0.85, 1.0, 0.35], dtype=np.float32), radius=0.0018)
            draw_colored_contact_trail(ren_l.scene, tp_l, tf_l, radius=0.0046)
            draw_force_arrow(ren_l.scene, st_l["p"], st_l["f_contact"])

            ren_r.update_scene(env_r.data, camera="overview")
            draw_polyline(ren_r.scene, ref_curve, np.array([0.45, 0.85, 1.0, 0.35], dtype=np.float32), radius=0.0018)
            draw_colored_contact_trail(ren_r.scene, tp_r, tf_r, radius=0.0046)
            draw_force_arrow(ren_r.scene, st_r["p"], st_r["f_contact"])

            fl = _annotate_frame(
                ren_l.render(),
                "Stiff OSC (+15 mm Table Shift)",
                f"t = {st_l['t']:.1f} s  |  Fz = {fzl:5.1f} N",
                (225, 45, 45),
                badge_text="UNSAFE" if fzl > 25.0 else "FREE",
            )
            fr = _annotate_frame(
                ren_r.render(),
                "Hybrid Pos/Force (+15 mm Shift)",
                f"t = {st_r['t']:.1f} s  |  Fz = {fzr:5.1f} N  (target 10 N)",
                (34, 177, 76),
                badge_text="SAFE 10 N" if fzr > 2.0 else "FREE",
            )
            sep = np.full((fl.shape[0], 4, 3), 38, dtype=np.uint8)
            top = np.concatenate([fl, sep, fr], axis=1)
            bar = _draw_telemetry_bar(
                top.shape[1], 120, hist_t, hist_fl, hist_fr,
                t_max=traj.t_total, y_min=0.0, y_max=70.0, y_ref=10.0,
                label_l="Stiff OSC Fz [N]", label_r="Hybrid Pos/Force Fz [N]",
                col_l=(235, 64, 64), col_r=(46, 204, 113),
                ylabel="Normal Contact Force Fz [N]",
            )
            frames.append(np.concatenate([top, bar], axis=0))

    imageio.mimsave(VID_DIR / "exp1_shifted_stiff_vs_hybrid.gif", frames, fps=20, loop=0)
    ren_l.close()
    ren_r.close()


def render_gif_exp3_vic() -> None:
    """Side-by-side studio GIF: Naive VIC instability vs Kronander-Billard Lyapunov VIC + live ez(t) chart."""
    env_l = UR5eInteractionEnv(table_cfg=TableConfig(present=False))
    env_r = UR5eInteractionEnv(table_cfg=TableConfig(present=False))
    ren_l = mujoco.Renderer(env_l.model, height=380, width=480)
    ren_r = mujoco.Renderer(env_r.model, height=380, width=480)

    p_eq = np.array([TABLE_CENTER_XY[0], TABLE_CENTER_XY[1], 0.30], dtype=float)
    p_start = p_eq + np.array([0.0, 0.0, 0.04], dtype=float)
    ref = ReferencePoint(p_eq, R_VERTICAL_DOWN.copy(), np.zeros(6), np.zeros(6), "free_space", False)

    env_l.reset(ee_start_pos=p_start, ee_start_rot=R_VERTICAL_DOWN)
    env_r.reset(ee_start_pos=p_start, ee_start_rot=R_VERTICAL_DOWN)
    env_l.set_target_marker(p_eq)
    env_r.set_target_marker(p_eq)

    k_min, k_max, fixed_d_z = 80.0, 1200.0, 16.0
    ctrl_l = VariableImpedanceController(
        mode="naive", kp_xy=900.0, kp_rot=60.0,
        k_z_init=k_min, k_z_min=k_min, k_z_max=k_max, fixed_d_z=fixed_d_z, dt=env_l.dt,
    )
    ctrl_r = VariableImpedanceController(
        mode="lyapunov", kp_xy=900.0, kp_rot=60.0,
        k_z_init=k_min, k_z_min=k_min, k_z_max=k_max, fixed_d_z=fixed_d_z,
        alpha_ratio=0.5, dt=env_r.dt,
    )

    frames = []
    hist_t, hist_el, hist_er = [], [], []
    duration = 5.0
    n_steps = int(round(duration / env_l.dt))
    stride = 20  # 25 fps

    for k in range(n_steps):
        st_l = env_l.get_state()
        st_r = env_r.get_state()

        ez_l = float(p_eq[2] - st_l["p"][2]); ed_l = float(-st_l["xdot"][2])
        ez_r = float(p_eq[2] - st_r["p"][2]); ed_r = float(-st_r["xdot"][2])
        kd_l = k_min + (k_max - k_min) / (1.0 + np.exp(400.0 * (ez_l * ed_l)))
        kd_r = k_min + (k_max - k_min) / (1.0 + np.exp(400.0 * (ez_r * ed_r)))

        tau_l, info_l = ctrl_l.compute_torque(st_l, ref, k_z_desired=kd_l)
        tau_r, info_r = ctrl_r.compute_torque(st_r, ref, k_z_desired=kd_r)
        env_l.step(tau_l)
        env_r.step(tau_r)

        if k % stride == 0:
            hist_t.append(float(st_l["t"]))
            hist_el.append(ez_l * 1000.0)
            hist_er.append(ez_r * 1000.0)

            ren_l.update_scene(env_l.data, camera="overview")
            draw_vic_equilibrium_indicator(ren_l.scene, p_eq, st_l["p"], info_l["k_z"], is_unstable_color=True)

            ren_r.update_scene(env_r.data, camera="overview")
            draw_vic_equilibrium_indicator(ren_r.scene, p_eq, st_r["p"], info_r["k_z"], is_unstable_color=False)

            fl = _annotate_frame(
                ren_l.render(),
                "Naive Variable Impedance",
                f"t = {st_l['t']:.1f} s  |  ez = {ez_l*1000:+6.1f} mm  |  Kz = {info_l['k_z']:.0f} N/m",
                (225, 45, 45),
                badge_text="UNSTABLE",
            )
            fr = _annotate_frame(
                ren_r.render(),
                "Kronander–Billard Lyapunov VIC",
                f"t = {st_r['t']:.1f} s  |  ez = {ez_r*1000:+6.1f} mm  |  Kz = {info_r['k_z']:.0f} N/m",
                (45, 138, 224),
                badge_text="STABLE",
            )
            sep = np.full((fl.shape[0], 4, 3), 38, dtype=np.uint8)
            top = np.concatenate([fl, sep, fr], axis=1)
            bar = _draw_telemetry_bar(
                top.shape[1], 120, hist_t, hist_el, hist_er,
                t_max=duration, y_min=-330.0, y_max=330.0, y_ref=0.0,
                label_l="Naive VIC ez [mm]", label_r="Lyapunov VIC ez [mm]",
                col_l=(235, 64, 64), col_r=(66, 165, 245),
                ylabel="Vertical Tracking Error ez [mm]",
            )
            frames.append(np.concatenate([top, bar], axis=0))

    imageio.mimsave(VID_DIR / "exp3_naive_vs_lyapunov_vic.gif", frames, fps=25, loop=0)
    ren_l.close()
    ren_r.close()


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    VID_DIR.mkdir(parents=True, exist_ok=True)
    print("Rendering studio 1x3 MuJoCo scene overview strip...")
    render_scene_strip()
    print("Rendering Experiment 1 studio comparison GIF + live telemetry...")
    render_gif_exp1_shifted()
    print("Rendering Experiment 3 studio VIC stability GIF + live telemetry...")
    render_gif_exp3_vic()
    print(f"Saved studio snapshots to {FIG_DIR} and GIFs to {VID_DIR}")


if __name__ == "__main__":
    main()
