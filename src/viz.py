"""Reusable real-time 3D MuJoCo visual overlays (force vectors, reference paths, wiped trails).

Works identically for both:
  - interactive 3D viewer (`viewer.user_scn` in `scripts/run_viewer.py`)
  - offscreen studio renderer (`renderer.scene` in `scripts/render_videos.py`)
"""

from __future__ import annotations

import numpy as np
import mujoco


def force_color_rgba(fz: float) -> np.ndarray:
    """Map normal contact force F_z [N] to intuitive traffic-light RGBA color.

      - Fz <= 15 N:  Emerald green (safe nominal wiping ~10 N)
      - 15..26 N:    Amber / gold  (elevated compliant force)
      - Fz > 26 N:   Glowing red   (unsafe contact force spike!)
    """
    if fz <= 15.0:
        return np.array([0.12, 0.86, 0.45, 0.95], dtype=np.float32)
    if fz <= 26.0:
        u = (fz - 15.0) / 11.0
        return np.array([0.12 + 0.85 * u, 0.86 - 0.28 * u, 0.45 - 0.35 * u, 0.95], dtype=np.float32)
    return np.array([0.96, 0.18, 0.18, 0.98], dtype=np.float32)


def add_connector(
    scene: mujoco.MjvScene,
    geom_type: int,
    radius: float,
    p_from: np.ndarray,
    p_to: np.ndarray,
    rgba: np.ndarray,
) -> None:
    """Append a single capsule / arrow / line connector to a MuJoCo MjvScene safely."""
    if scene.ngeom >= scene.maxgeom:
        return
    p_from = np.asarray(p_from, dtype=np.float64)
    p_to = np.asarray(p_to, dtype=np.float64)
    if np.linalg.norm(p_to - p_from) < 1e-6:
        return
    g = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(
        g,
        geom_type,
        np.zeros(3, dtype=np.float64),
        np.zeros(3, dtype=np.float64),
        np.eye(3, dtype=np.float64).flatten(),
        np.asarray(rgba, dtype=np.float32),
    )
    mujoco.mjv_connector(g, geom_type, float(radius), p_from, p_to)
    scene.ngeom += 1


def add_sphere(
    scene: mujoco.MjvScene,
    pos: np.ndarray,
    radius: float,
    rgba: np.ndarray,
) -> None:
    """Append a glowing visual sphere marker to a MuJoCo MjvScene."""
    if scene.ngeom >= scene.maxgeom:
        return
    g = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(
        g,
        mujoco.mjtGeom.mjGEOM_SPHERE,
        np.array([radius, 0.0, 0.0], dtype=np.float64),
        np.asarray(pos, dtype=np.float64),
        np.eye(3, dtype=np.float64).flatten(),
        np.asarray(rgba, dtype=np.float32),
    )
    scene.ngeom += 1


def draw_force_arrow(
    scene: mujoco.MjvScene,
    contact_pos: np.ndarray,
    f_world: np.ndarray,
    scale: float = 0.0046,
    max_len: float = 0.32,
) -> None:
    """Draw a clearly visible 3D contact force arrow beside the wiping tip + glowing contact halo."""
    f_norm = float(np.linalg.norm(f_world))
    if f_norm < 0.8:
        return
    fz = float(max(0.0, f_world[2]))
    rgba = force_color_rgba(fz)
    length = min(max_len, max(0.042, f_norm * scale))
    direction = f_world / f_norm

    # Offset slightly toward the viewer (+x, -y) so the tool shaft never occludes the 3D force arrow
    offset = np.array([0.042, -0.038, 0.004])
    p_start = contact_pos + offset
    p_end = p_start + direction * length
    radius = 0.0085 if fz <= 25.0 else 0.0125
    add_connector(scene, mujoco.mjtGeom.mjGEOM_ARROW, radius, p_start, p_end, rgba)

    # Subtle glowing contact-force halo marker at the actual contact apex
    halo_r = 0.014 if fz <= 25.0 else 0.022
    halo_rgba = rgba.copy()
    halo_rgba[3] = 0.38
    add_sphere(scene, contact_pos + np.array([0.0, 0.0, 0.002]), halo_r, halo_rgba)


def draw_polyline(
    scene: mujoco.MjvScene,
    points: list[np.ndarray] | np.ndarray,
    rgba: np.ndarray,
    radius: float = 0.0022,
    stride: int = 1,
) -> None:
    """Draw a smooth 3D tube polyline (e.g., reference trajectory or actual EE path)."""
    n = len(points)
    if n < 2:
        return
    for i in range(0, n - stride, stride):
        add_connector(scene, mujoco.mjtGeom.mjGEOM_CAPSULE, radius, points[i], points[i + stride], rgba)


def draw_colored_contact_trail(
    scene: mujoco.MjvScene,
    trail_pts: list[np.ndarray],
    trail_fz: list[float],
    radius: float = 0.0042,
) -> None:
    """Draw a live force-colored wiping ribbon directly on the contact surface.

    Breaks automatically whenever contact is lost (fz < 0.8 N), visually revealing
    surface contact loss on tilted tables and red danger zones under Stiff OSC!
    """
    n = len(trail_pts)
    if n < 2:
        return
    z_lift = np.array([0.0, 0.0, 0.0018])
    for i in range(n - 1):
        f_mid = 0.5 * (trail_fz[i] + trail_fz[i + 1])
        if f_mid < 0.8:
            continue
        p0 = trail_pts[i] + z_lift
        p1 = trail_pts[i + 1] + z_lift
        if np.linalg.norm(p1 - p0) > 0.03:
            continue
        r = radius if f_mid <= 25.0 else radius * 1.45
        add_connector(scene, mujoco.mjtGeom.mjGEOM_CAPSULE, r, p0, p1, force_color_rgba(f_mid))


def draw_vic_equilibrium_indicator(
    scene: mujoco.MjvScene,
    p_eq: np.ndarray,
    p_cur: np.ndarray,
    k_z: float,
    is_unstable_color: bool = False,
) -> None:
    """Draw equilibrium reference marker + live vertical error spring bar for Experiment 3."""
    add_sphere(scene, p_eq, 0.011, np.array([0.15, 0.88, 0.55, 0.90], dtype=np.float32))
    # Horizontal reference crosshair at equilibrium height
    bar_rgba = np.array([0.20, 0.85, 0.95, 0.70], dtype=np.float32)
    add_connector(scene, mujoco.mjtGeom.mjGEOM_CAPSULE, 0.0025,
                  p_eq - np.array([0.06, 0, 0]), p_eq + np.array([0.06, 0, 0]), bar_rgba)
    add_connector(scene, mujoco.mjtGeom.mjGEOM_CAPSULE, 0.0025,
                  p_eq - np.array([0, 0.06, 0]), p_eq + np.array([0, 0.06, 0]), bar_rgba)

    # Vertical spring bar connecting equilibrium to current tip (thickness/color reflect stiffness K_z)
    u = float(np.clip((k_z - 80.0) / (1200.0 - 80.0), 0.0, 1.0))
    if is_unstable_color:
        col = np.array([0.96, 0.22 + 0.40 * (1.0 - u), 0.18, 0.95], dtype=np.float32)
    else:
        col = np.array([0.18, 0.58 + 0.30 * (1.0 - u), 0.95, 0.95], dtype=np.float32)
    rad = 0.004 + 0.006 * u
    add_connector(scene, mujoco.mjtGeom.mjGEOM_CAPSULE, rad, p_eq, p_cur, col)
