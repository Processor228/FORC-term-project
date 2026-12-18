"""Smooth C^2 reference trajectories for UR5e free-space, surface wiping, and null-space demos."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from .env import R_VERTICAL_DOWN, Z_TABLE_NOMINAL, TABLE_CENTER_XY


def _smoothstep5(u: float) -> tuple[float, float, float]:
    """C^2 quintic smoothstep s(u) on [0, 1] returning (s, ds/du, d2s/du2)."""
    u = float(np.clip(u, 0.0, 1.0))
    s = 10.0 * u**3 - 15.0 * u**4 + 6.0 * u**5
    ds = 30.0 * u**2 - 60.0 * u**3 + 30.0 * u**4
    d2s = 60.0 * u - 180.0 * u**2 + 120.0 * u**3
    return s, ds, d2s


@dataclass
class ReferencePoint:
    """Desired 6D pose, twist, acceleration, and nominal contact force at time t."""
    p_des: np.ndarray       # [3] world position
    R_des: np.ndarray       # [3, 3] world orientation
    v_des: np.ndarray       # [6] desired spatial velocity [vx, vy, vz, wx, wy, wz]
    a_des: np.ndarray       # [6] desired spatial acceleration
    phase: str              # 'free_space', 'approach', 'wiping', 'retract'
    in_contact_phase: bool  # True when reference expects surface contact
    f_des_z: float = 0.0    # [N] desired downward normal pressing force during contact


class WipingTrajectory:
    """Four-phase C^2 trajectory: free-space wave -> gentle landing -> surface wiping -> retract.

    Timeline (total 8.4 s):
      [0.0, 2.0]: Free-space 3D smooth wave above the table (z in [0.28, 0.315] m).
                  Directly evaluates free-space tracking accuracy (high K vs soft K).
      [2.0, 3.2]: Gentle quintic descent to nominal table height z_nom = 0.200 m (v_z -> 0 at landing).
      [3.2, 7.2]: Smoothly windowed Lissajous surface wiping across x in [0.39, 0.57] m,
                  y in [-0.10, +0.10] m with desired nominal pressing force f_des_z = 10 N.
      [7.2, 8.4]: Smooth unloading and quintic retract back to z = 0.28 m in free space.
    """

    def __init__(
        self,
        z_free: float = 0.28,
        z_table_expected: float = Z_TABLE_NOMINAL,
        f_wipe_desired: float = 10.0,
        amp_x: float = 0.09,
        amp_y: float = 0.10,
        t_free_end: float = 2.0,
        t_approach_end: float = 3.2,
        t_wipe_end: float = 7.2,
        t_total: float = 8.4,
    ):
        self.z_free = z_free
        self.z_surface = z_table_expected
        self.f_wipe_desired = f_wipe_desired
        self.amp_x = amp_x
        self.amp_y = amp_y
        self.t_free_end = t_free_end
        self.t_approach_end = t_approach_end
        self.t_wipe_end = t_wipe_end
        self.t_total = t_total
        self.cx, self.cy = float(TABLE_CENTER_XY[0]), float(TABLE_CENTER_XY[1])

    def _smooth_force_profile(self, t: float) -> float:
        """Ramp desired normal pressing force smoothly: 0 -> f_wipe -> 0."""
        t_up_start = self.t_approach_end - 0.10
        t_up_end = self.t_approach_end + 0.30
        t_dn_start = self.t_wipe_end - 0.25
        t_dn_end = self.t_wipe_end + 0.05
        if t <= t_up_start or t >= t_dn_end:
            return 0.0
        if t < t_up_end:
            s, _, _ = _smoothstep5((t - t_up_start) / (t_up_end - t_up_start))
            return self.f_wipe_desired * s
        if t <= t_dn_start:
            return self.f_wipe_desired
        s, _, _ = _smoothstep5((t - t_dn_start) / (t_dn_end - t_dn_start))
        return self.f_wipe_desired * (1.0 - s)

    def evaluate(self, t: float) -> ReferencePoint:
        p = np.array([self.cx, self.cy, self.z_free], dtype=float)
        v = np.zeros(6, dtype=float)
        a = np.zeros(6, dtype=float)
        f_des = self._smooth_force_profile(t)

        if t < self.t_free_end:
            # Phase 1: Smooth C^2 free-space 3D motion (zero velocity at t=0 and t=t_free_end)
            dur = self.t_free_end
            w = 2.0 * np.pi / dur
            # (1 - cos(w*t))/2 has zero value and zero first derivative at t=0 and t=dur
            p[0] = self.cx + 0.045 * 0.5 * (1.0 - np.cos(w * t))
            v[0] = 0.0225 * w * np.sin(w * t)
            a[0] = 0.0225 * (w**2) * np.cos(w * t)

            # Smooth sinusoidal y motion multiplied by smooth window
            u = t / dur
            env, denv, d2env = _smoothstep5(min(u / 0.25, 1.0)) if u < 0.25 else (
                _smoothstep5(min((1.0 - u) / 0.25, 1.0)) if u > 0.75 else (1.0, 0.0, 0.0)
            )
            if u < 0.25:
                denv /= 0.25 * dur
                d2env /= (0.25 * dur) ** 2
            elif u > 0.75:
                denv = -denv / (0.25 * dur)
                d2env /= (0.25 * dur) ** 2

            sy = 0.06 * np.sin(w * t)
            dsy = 0.06 * w * np.cos(w * t)
            d2sy = -0.06 * (w**2) * np.sin(w * t)
            p[1] = self.cy + env * sy
            v[1] = denv * sy + env * dsy
            a[1] = d2env * sy + 2.0 * denv * dsy + env * d2sy

            # Vertical wave (+3.5 cm peak) to challenge z-axis free-space tracking
            p[2] = self.z_free + 0.035 * 0.5 * (1.0 - np.cos(2.0 * w * t))
            v[2] = 0.0175 * (2.0 * w) * np.sin(2.0 * w * t)
            a[2] = 0.0175 * ((2.0 * w) ** 2) * np.cos(2.0 * w * t)
            return ReferencePoint(p, R_VERTICAL_DOWN.copy(), v, a, "free_space", False, 0.0)

        if t < self.t_approach_end:
            # Phase 2: Gentle quintic descent down to nominal table height z_surface
            dur = self.t_approach_end - self.t_free_end
            u = (t - self.t_free_end) / dur
            s, ds, d2s = _smoothstep5(u)
            dz = self.z_surface - self.z_free
            p[2] = self.z_free + dz * s
            v[2] = dz * ds / dur
            a[2] = dz * d2s / (dur**2)
            return ReferencePoint(p, R_VERTICAL_DOWN.copy(), v, a, "approach", u > 0.90, f_des)

        if t < self.t_wipe_end:
            # Phase 3: C^2-windowed wiping stroke across the table surface
            dur = self.t_wipe_end - self.t_approach_end
            tau = t - self.t_approach_end
            u = tau / dur

            # Smooth 0.45 s ramp-in and ramp-out envelope so horizontal velocity starts/ends at 0
            r = 0.12
            if u < r:
                env, denv, d2env = _smoothstep5(u / r)
                denv /= r * dur
                d2env /= (r * dur) ** 2
            elif u > 1.0 - r:
                env, denv, d2env = _smoothstep5((1.0 - u) / r)
                denv = -denv / (r * dur)
                d2env /= (r * dur) ** 2
            else:
                env, denv, d2env = 1.0, 0.0, 0.0

            wx = 2.0 * np.pi * 1.5 / dur
            wy = 2.0 * np.pi * 1.0 / dur

            sx, dsx, d2sx = self.amp_x * np.sin(wx * tau), self.amp_x * wx * np.cos(wx * tau), -self.amp_x * (wx**2) * np.sin(wx * tau)
            sy, dsy, d2sy = self.amp_y * np.sin(wy * tau), self.amp_y * wy * np.cos(wy * tau), -self.amp_y * (wy**2) * np.sin(wy * tau)

            p[0] = self.cx + env * sx
            v[0] = denv * sx + env * dsx
            a[0] = d2env * sx + 2.0 * denv * dsx + env * d2sx

            p[1] = self.cy + env * sy
            v[1] = denv * sy + env * dsy
            a[1] = d2env * sy + 2.0 * denv * dsy + env * d2sy

            p[2] = self.z_surface
            return ReferencePoint(p, R_VERTICAL_DOWN.copy(), v, a, "wiping", True, f_des)

        # Phase 4: Smooth quintic retract back to z_free in free space
        dur = self.t_total - self.t_wipe_end
        u = np.clip((t - self.t_wipe_end) / dur, 0.0, 1.0)
        s, ds, d2s = _smoothstep5(u)
        dz = self.z_free - self.z_surface
        p[2] = self.z_surface + dz * s
        v[2] = dz * ds / dur
        a[2] = dz * d2s / (dur**2)
        return ReferencePoint(p, R_VERTICAL_DOWN.copy(), v, a, "retract", False, 0.0)


class FreeSpaceCircleTrajectory:
    """Smooth 3D Cartesian circle used for Experiment 4 (Null-Space Dynamic Consistency)."""

    def __init__(self, center: np.ndarray | None = None, radius: float = 0.08, period: float = 3.0):
        self.center = np.array([0.48, 0.0, 0.30], dtype=float) if center is None else center.copy()
        self.radius = radius
        self.omega = 2.0 * np.pi / period

    def evaluate(self, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        w = self.omega
        p = self.center + np.array([
            self.radius * (np.cos(w * t) - 1.0),
            self.radius * np.sin(w * t),
            0.0,
        ])
        v = np.array([
            -self.radius * w * np.sin(w * t),
            self.radius * w * np.cos(w * t),
            0.0,
        ])
        a = np.array([
            -self.radius * (w**2) * np.cos(w * t),
            -self.radius * (w**2) * np.sin(w * t),
            0.0,
        ])
        return p, v, a
