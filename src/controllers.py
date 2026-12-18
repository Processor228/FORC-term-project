"""Manipulator Operational-Space, Impedance, Hybrid, and Variable Impedance Controllers.

Each controller maps transparently to the equations in the reference literature:
  1. StiffOSCController             — Luh, Walker & Paul (1980); Khatib (1987)
  2. CartesianImpedanceController   — Hogan (1985); Khatib (1987)
  3. HybridForcePositionController  — Raibert & Craig (1981); Khatib (1987)
  4. VariableImpedanceController    — Bogdanovic et al. (2020); Martin-Martin et al. (2019);
                                      Kronander & Billard (2016) [Naive / Lyapunov / Energy-Tank]
  5. NullSpaceOSCController         — Khatib (1987) dynamic consistency vs. kinematic projection
"""

from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np

from .kinematics import (
    rotation_error_world,
    operational_space_inertia,
    dynamically_consistent_nullspace,
    kinematic_nullspace,
)
from .trajectories import ReferencePoint


def _pose_error_6d(p_des: np.ndarray, R_des: np.ndarray, p: np.ndarray, R: np.ndarray) -> np.ndarray:
    """Return 6D Cartesian pose error [p_des - p; e_rot_world]."""
    return np.concatenate([p_des - p, rotation_error_world(R_des, R)])


class StiffOSCController:
    """Stiff Operational-Space Motion Controller (Luh et al., 1980; Khatib, 1987).

    Control law:
        a_cmd = a_des + Kp_acc * e_x + Kd_acc * (v_des - xdot)
        tau   = J^T * Lambda(q) * a_cmd + h(q, dq)

    Achieves millimeter-level tracking in free space, but produces large unsafe
    contact forces whenever the physical surface deviates from the expected model.
    """

    def __init__(
        self,
        kp_pos: float = 900.0,
        kp_rot: float = 400.0,
        zeta: float = 1.0,
        reg: float = 1e-4,
    ):
        self.kp = np.array([kp_pos, kp_pos, kp_pos, kp_rot, kp_rot, kp_rot], dtype=float)
        self.kd = 2.0 * zeta * np.sqrt(self.kp)
        self.reg = reg

    def reset(self) -> None:
        pass

    def compute_torque(self, state: dict, ref: ReferencePoint) -> tuple[np.ndarray, dict]:
        J = state["J"]
        M_inv = np.linalg.inv(state["M"])
        Lambda = operational_space_inertia(J, M_inv, reg=self.reg)

        e_x = _pose_error_6d(ref.p_des, ref.R_des, state["p"], state["R"])
        e_v = ref.v_des - state["xdot"]

        a_cmd = ref.a_des + self.kp * e_x + self.kd * e_v
        F_cmd = Lambda @ a_cmd
        # Nominal feedforward preload during contact (equivalent to virtual penetration F_d / K_eff)
        if ref.f_des_z > 0.0:
            F_cmd[2] -= ref.f_des_z
        tau = J.T @ F_cmd + state["h"]

        info = {
            "e_pos": e_x[:3],
            "F_cmd": F_cmd,
            "k_z": float(Lambda[2, 2] * self.kp[2]),
            "d_z": float(Lambda[2, 2] * self.kd[2]),
        }
        return tau, info


class CartesianImpedanceController:
    """Fixed Cartesian Impedance Controller (Hogan, 1985; Khatib, 1987).

    Control law (passivity-preserving virtual spring-damper in end-effector space):
        F_imp = Kp * e_x + Kd * (v_des - xdot)
        tau   = J^T * F_imp + h(q, dq)

    where Kd_i = 2 * zeta * sqrt(Lambda_ii * Kp_i) matches damping to instantaneous
    Cartesian apparent inertia Lambda_ii(q).
    In steady-state contact with penetration dz, normal force obeys Hooke's law:
        F_z ~= Kp_z * dz.
    """

    def __init__(
        self,
        kp_xy: float = 800.0,
        kp_z: float = 180.0,
        kp_rot: float = 45.0,
        zeta: float = 1.0,
        use_feedforward_acc: bool = False,
        reg: float = 1e-4,
    ):
        self.kp = np.array([kp_xy, kp_xy, kp_z, kp_rot, kp_rot, kp_rot], dtype=float)
        self.zeta = zeta
        self.use_feedforward_acc = use_feedforward_acc
        self.reg = reg

    def reset(self) -> None:
        pass

    def compute_torque(self, state: dict, ref: ReferencePoint) -> tuple[np.ndarray, dict]:
        J = state["J"]
        M_inv = np.linalg.inv(state["M"])
        Lambda = operational_space_inertia(J, M_inv, reg=self.reg)

        e_x = _pose_error_6d(ref.p_des, ref.R_des, state["p"], state["R"])
        e_v = ref.v_des - state["xdot"]

        # Inertia-matched Cartesian damping along each diagonal axis
        diag_L = np.maximum(np.diag(Lambda), 1e-3)
        kd = 2.0 * self.zeta * np.sqrt(diag_L * self.kp)

        F_imp = self.kp * e_x + kd * e_v
        if self.use_feedforward_acc:
            F_imp = F_imp + Lambda @ ref.a_des
        # Nominal feedforward preload during contact (Hogan 1985: F = -F_d + Kp*(x_nom - x))
        if ref.f_des_z > 0.0:
            F_imp[2] -= ref.f_des_z

        tau = J.T @ F_imp + state["h"]

        info = {
            "e_pos": e_x[:3],
            "F_cmd": F_imp,
            "k_z": float(self.kp[2]),
            "d_z": float(kd[2]),
        }
        return tau, info


class HybridForcePositionController:
    """Hybrid Position/Force Controller (Raibert & Craig, 1981; Khatib, 1987).

    Splits 6D task space via orthogonal selection matrices:
        S     = diag(1, 1, 0, 1, 1, 1)  -> position & orientation axes
        S_bar = diag(0, 0, 1, 0, 0, 0)  -> normal force axis (world z)

    During contact wiping:
        F_motion = S * (Lambda * (a_des + Kp_acc * e_x + Kd_acc * e_v))
        F_force  = S_bar * (-[F_d + K_fp*(F_d - F_meas) + K_fi*int(F_d - F_meas)] - K_fv*xdot_z)
        tau      = J^T * (F_motion + F_force) + h(q, dq)

    During free space & retract, uses smooth motion control; automatically latches
    force control when entering the contact phase or detecting surface contact.
    """

    def __init__(
        self,
        f_desired: float = 15.0,
        kp_pos: float = 700.0,
        kp_rot: float = 350.0,
        k_fp: float = 0.35,
        k_fi: float = 4.0,
        k_fv: float = 45.0,
        force_threshold: float = 0.8,
        use_wrist_sensor: bool = True,
        dt: float = 0.002,
        reg: float = 1e-4,
    ):
        self.f_desired = f_desired
        self.kp = np.array([kp_pos, kp_pos, 400.0, kp_rot, kp_rot, kp_rot], dtype=float)
        self.kd = 2.0 * np.sqrt(self.kp)
        self.k_fp = k_fp
        self.k_fi = k_fi
        self.k_fv = k_fv
        self.force_threshold = force_threshold
        self.use_wrist_sensor = use_wrist_sensor
        self.dt = dt
        self.reg = reg

        self.S = np.array([1.0, 1.0, 0.0, 1.0, 1.0, 1.0], dtype=float)
        self.S_bar = 1.0 - self.S
        self._f_int = 0.0
        self._force_mode_active = False

    def reset(self) -> None:
        self._f_int = 0.0
        self._force_mode_active = False

    def compute_torque(self, state: dict, ref: ReferencePoint) -> tuple[np.ndarray, dict]:
        J = state["J"]
        M_inv = np.linalg.inv(state["M"])
        Lambda = operational_space_inertia(J, M_inv, reg=self.reg)

        e_x = _pose_error_6d(ref.p_des, ref.R_des, state["p"], state["R"])
        e_v = ref.v_des - state["xdot"]

        # Measured upward reaction force (= downward pressing force)
        f_vec = state["f_wrist"] if self.use_wrist_sensor else state["f_contact"]
        f_meas_z = float(max(0.0, f_vec[2]))

        # Mode switching: enter hybrid force control as soon as contact occurs during approach/wiping,
        # exit cleanly during retract or initial free space.
        if ref.phase in ("free_space", "retract"):
            self._force_mode_active = False
            self._f_int = 0.0
        elif ref.in_contact_phase or (ref.phase == "approach" and f_meas_z > self.force_threshold):
            self._force_mode_active = True

        # Motion wrench in task space
        a_cmd = ref.a_des + self.kp * e_x + self.kd * e_v
        F_motion_all = Lambda @ a_cmd

        if self._force_mode_active:
            f_target = ref.f_des_z if ref.f_des_z > 0.0 else self.f_desired
            f_err = f_target - f_meas_z
            self._f_int = float(np.clip(self._f_int + f_err * self.dt, -15.0, 15.0))
            # Negative world z pushes downward onto the table
            fz_cmd = -(f_target + self.k_fp * f_err + self.k_fi * self._f_int) - self.k_fv * state["xdot"][2]
            F_force = np.zeros(6)
            F_force[2] = fz_cmd
            F_cmd = self.S * F_motion_all + self.S_bar * F_force
        else:
            # Gentle guarded descent in approach phase: cap downward force before touching table
            F_cmd = F_motion_all.copy()
            if ref.phase == "approach":
                F_cmd[2] = np.clip(F_cmd[2], -self.f_desired * 1.2, 60.0)

        tau = J.T @ F_cmd + state["h"]

        info = {
            "e_pos": e_x[:3],
            "F_cmd": F_cmd,
            "force_mode": float(self._force_mode_active),
            "f_meas_z": f_meas_z,
        }
        return tau, info


class VariableImpedanceController:
    """Variable Cartesian Impedance Controller with optional stability guarantees.

    Supports three modes for controlled comparison (Bogdanovic et al., 2020;
    Martin-Martin et al., 2019; Kronander & Billard, 2016):

      - mode='naive':
            Directly applies desired time-varying stiffness K_z(t) without any
            stability or passivity constraint. Can inject energy (+0.5 * K_dot * e^2 > 0)
            and destabilize the manipulator!

      - mode='lyapunov' (Kronander & Billard, 2016, Theorem 1):
            Modified Lyapunov candidate along z:
                V_alpha = 0.5 * m * (e_dot + alpha * e)^2
                        + 0.5 * (K + alpha * D - alpha^2 * m) * e^2
            Enforces state-independent exponential stability:
                alpha = alpha_ratio * (D / m),  with 0 < alpha_ratio < 1
                K_dot(t) <= 2 * alpha * K(t) - alpha * D_dot(t)
            Decreasing stiffness (K_dot < 0) is always allowed immediately;
            increasing stiffness (K_dot > 0) is strictly rate-limited.

      - mode='energy_tank' (Passivity-based VIC; Kronander & Billard, 2016):
            Maintains virtual energy tank E_tank in [E_min, E_max]:
                dE_tank = D * e_dot^2 * dt  -  0.5 * dK * e^2
            Clamps stiffness increase dK > 0 whenever the tank would drop below E_min,
            guaranteeing strict passivity of the closed-loop storage function H + E_tank.
    """

    def __init__(
        self,
        mode: str = "lyapunov",
        kp_xy: float = 800.0,
        kp_rot: float = 45.0,
        k_z_init: float = 1200.0,
        k_z_min: float = 80.0,
        k_z_max: float = 1400.0,
        zeta_xy: float = 1.0,
        zeta_z: float | None = 0.9,
        fixed_d_z: float | None = None,
        alpha_ratio: float = 0.5,
        e_tank_init: float = 0.05,
        e_tank_min: float = 0.002,
        e_tank_max: float = 0.5,
        dt: float = 0.002,
        reg: float = 1e-4,
    ):
        assert mode in ("naive", "lyapunov", "energy_tank")
        self.mode = mode
        self.kp_xy = kp_xy
        self.kp_rot = kp_rot
        self.k_z_init = k_z_init
        self.k_z_min = k_z_min
        self.k_z_max = k_z_max
        self.zeta_xy = zeta_xy
        self.zeta_z = zeta_z
        self.fixed_d_z = fixed_d_z
        self.alpha_ratio = alpha_ratio
        self.e_tank_init = e_tank_init
        self.e_tank_min = e_tank_min
        self.e_tank_max = e_tank_max
        self.dt = dt
        self.reg = reg

        self.k_z = k_z_init
        self.d_z_prev = fixed_d_z if fixed_d_z is not None else 20.0
        self.e_tank = e_tank_init

    def reset(self, k_z_init: float | None = None) -> None:
        self.k_z = self.k_z_init if k_z_init is None else k_z_init
        self.d_z_prev = self.fixed_d_z if self.fixed_d_z is not None else 20.0
        self.e_tank = self.e_tank_init

    def _compute_dz(self, m_z: float, k_z: float) -> float:
        if self.fixed_d_z is not None:
            return float(self.fixed_d_z)
        assert self.zeta_z is not None
        return float(2.0 * self.zeta_z * np.sqrt(max(m_z, 1e-3) * max(k_z, 1.0)))

    def compute_torque(
        self,
        state: dict,
        ref: ReferencePoint,
        k_z_desired: float,
    ) -> tuple[np.ndarray, dict]:
        J = state["J"]
        M_inv = np.linalg.inv(state["M"])
        Lambda = operational_space_inertia(J, M_inv, reg=self.reg)
        diag_L = np.maximum(np.diag(Lambda), 1e-3)
        m_z = float(diag_L[2])

        e_x = _pose_error_6d(ref.p_des, ref.R_des, state["p"], state["R"])
        e_v = ref.v_des - state["xdot"]
        e_z = float(e_x[2])
        edot_z = float(e_v[2])

        k_z_des = float(np.clip(k_z_desired, self.k_z_min, self.k_z_max))
        k_z_prev = self.k_z
        d_z_curr = self._compute_dz(m_z, k_z_prev)

        # Update k_z according to stability mode
        if self.mode == "naive":
            k_z_new = k_z_des
            d_z_new = self._compute_dz(m_z, k_z_new)
            # Track virtual tank passively just for diagnostics
            dissipation = d_z_new * (edot_z**2) * self.dt
            injection = 0.5 * (k_z_new - k_z_prev) * (e_z**2)
            self.e_tank = self.e_tank + dissipation - injection

        elif self.mode == "lyapunov":
            # Kronander & Billard (2016) Theorem 1:
            # Choose alpha = alpha_ratio * (d_z / m_z) < d_z / m_z
            alpha = self.alpha_ratio * (d_z_curr / m_z)
            if k_z_des <= k_z_prev:
                # Decreasing stiffness never injects energy -> immediately safe
                k_z_new = k_z_des
            else:
                # Enforce k_dot + alpha * d_dot <= 2 * alpha * k
                # When d_z = 2*zeta*sqrt(m*k), d_dot = (d/(2k))*k_dot, so:
                # k_dot * (1 + alpha*d/(2k)) <= 2 * alpha * k
                if self.fixed_d_z is not None:
                    max_k_dot = 2.0 * alpha * k_z_prev
                else:
                    max_k_dot = (2.0 * alpha * k_z_prev) / (1.0 + alpha * d_z_curr / (2.0 * max(k_z_prev, 1.0)))
                k_z_new = min(k_z_des, k_z_prev + max(0.0, max_k_dot) * self.dt)
            d_z_new = self._compute_dz(m_z, k_z_new)

        else:  # energy_tank
            # Damping fills the virtual tank; stiffness increase drains 0.5 * dK * e_z^2
            dissipation = d_z_curr * (edot_z**2) * self.dt
            tank_after_damp = min(self.e_tank_max, self.e_tank + dissipation)

            if k_z_des <= k_z_prev:
                # Decreasing stiffness removes potential energy (passive!)
                k_z_new = k_z_des
                self.e_tank = tank_after_damp
            else:
                dK_want = k_z_des - k_z_prev
                energy_needed = 0.5 * dK_want * (e_z**2)
                available = max(0.0, tank_after_damp - self.e_tank_min)
                if energy_needed <= available or e_z**2 < 1e-10:
                    k_z_new = k_z_des
                    self.e_tank = tank_after_damp - energy_needed
                else:
                    # Clamp stiffness increase to what the tank can safely pay for
                    dK_allowed = 2.0 * available / (e_z**2)
                    k_z_new = k_z_prev + dK_allowed
                    self.e_tank = self.e_tank_min
            d_z_new = self._compute_dz(m_z, k_z_new)

        self.k_z = float(np.clip(k_z_new, self.k_z_min, self.k_z_max))
        k_dot_actual = (self.k_z - k_z_prev) / self.dt
        self.d_z_prev = d_z_new

        # Compute Kronander-Billard Lyapunov value V_alpha and mechanical energy H for diagnostics
        alpha_diag = self.alpha_ratio * (d_z_new / m_z)
        beta_diag = self.k_z + alpha_diag * d_z_new - (alpha_diag**2) * m_z
        V_alpha = 0.5 * m_z * (edot_z + alpha_diag * e_z) ** 2 + 0.5 * max(beta_diag, 0.0) * (e_z**2)
        H_mech = 0.5 * m_z * (edot_z**2) + 0.5 * self.k_z * (e_z**2)

        kp = np.array([self.kp_xy, self.kp_xy, self.k_z, self.kp_rot, self.kp_rot, self.kp_rot], dtype=float)
        kd = 2.0 * self.zeta_xy * np.sqrt(diag_L * kp)
        kd[2] = d_z_new

        F_imp = kp * e_x + kd * e_v
        if ref.f_des_z > 0.0:
            F_imp[2] -= ref.f_des_z
        tau = J.T @ F_imp + state["h"]

        info = {
            "e_pos": e_x[:3],
            "F_cmd": F_imp,
            "k_z": self.k_z,
            "k_z_des": k_z_des,
            "k_dot": float(k_dot_actual),
            "d_z": float(d_z_new),
            "m_z": m_z,
            "V_alpha": float(V_alpha),
            "H_mech": float(H_mech),
            "e_tank": float(self.e_tank),
        }
        return tau, info


class NullSpaceOSCController:
    """3D Operational-Space Position Controller with Secondary Null-Space Posture Task.

    Because the primary task controls only 3D position (x, y, z), the 6-DoF UR5e has
    3 redundant degrees of freedom available for a secondary joint-space posture task tau_0:

        tau = J_p^T Lambda_p (a_des + Kp*e_p + Kd*e_v) + N^T * tau_0 + h(q, dq)

    Compares three null-space modes (Khatib, 1987):
      - 'none':      N^T = 0 (no posture control)
      - 'kinematic': N^T = I - J_p^T (J_p^+)^T   (leaks dynamic acceleration into primary task!)
      - 'dynamic':   N^T = I - J_p^T J_bar_p^T   (Khatib's dynamically consistent projector: J_p M^{-1} N^T = 0)
    """

    def __init__(
        self,
        null_mode: str = "dynamic",
        kp_pos: float = 400.0,
        kd_pos: float = 40.0,
        kp_null: float = 35.0,
        kd_null: float = 6.0,
        reg: float = 1e-5,
    ):
        assert null_mode in ("none", "kinematic", "dynamic")
        self.null_mode = null_mode
        self.kp_pos = kp_pos
        self.kd_pos = kd_pos
        self.kp_null = kp_null
        self.kd_null = kd_null
        self.reg = reg

    def compute_torque(
        self,
        state: dict,
        p_des: np.ndarray,
        v_des: np.ndarray,
        a_des: np.ndarray,
        q_null_des: np.ndarray,
        tau_null_extra: np.ndarray | None = None,
    ) -> tuple[np.ndarray, dict]:
        J_p = state["J"][:3, :]
        M_inv = np.linalg.inv(state["M"])
        Lambda_p = operational_space_inertia(J_p, M_inv, reg=self.reg)

        e_p = p_des - state["p"]
        e_v = v_des - state["xdot"][:3]
        F_task = Lambda_p @ (a_des + self.kp_pos * e_p + self.kd_pos * e_v)
        tau_task = J_p.T @ F_task

        tau_0 = self.kp_null * (q_null_des - state["q"]) - self.kd_null * state["dq"]
        if tau_null_extra is not None:
            tau_0 = tau_0 + tau_null_extra

        if self.null_mode == "none":
            N_T = np.zeros((6, 6))
        elif self.null_mode == "kinematic":
            _, N_T = kinematic_nullspace(J_p, reg=self.reg)
        else:
            _, N_T = dynamically_consistent_nullspace(J_p, M_inv, Lambda_p, reg=self.reg)

        tau_null = N_T @ tau_0
        tau = tau_task + tau_null + state["h"]

        # Exact dynamic-consistency check: || J_p M^{-1} N^T tau_0 || (acceleration leak into EE!)
        accel_leak = float(np.linalg.norm(J_p @ M_inv @ tau_null))
        consistency_err = float(np.linalg.norm(J_p @ M_inv @ N_T)) if self.null_mode != "none" else 0.0

        info = {
            "e_pos": e_p,
            "accel_leak": accel_leak,
            "consistency_err": consistency_err,
            "q_null_err": float(np.linalg.norm(q_null_des - state["q"])),
        }
        return tau, info
