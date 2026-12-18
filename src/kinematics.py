"""Kinematics, Operational-Space Dynamics, and Null-Space Projections (Khatib 1987)."""

from __future__ import annotations

import numpy as np
import mujoco


def rotation_error_world(R_des: np.ndarray, R_cur: np.ndarray) -> np.ndarray:
    """Compute 3D world-frame orientation error vector e_r moving R_cur -> R_des.

    Uses the exact SO(3) matrix logarithm of R_err = R_des @ R_cur.T so that
    R_des = exp([e_r]_x) @ R_cur.
    """
    R_err = R_des @ R_cur.T
    cos_theta = np.clip(0.5 * (np.trace(R_err) - 1.0), -1.0, 1.0)
    theta = float(np.arccos(cos_theta))
    skew_vec = np.array([
        R_err[2, 1] - R_err[1, 2],
        R_err[0, 2] - R_err[2, 0],
        R_err[1, 0] - R_err[0, 1],
    ])
    if theta < 1e-5:
        return 0.5 * skew_vec
    if abs(np.pi - theta) < 1e-4:
        # Fallback near 180 deg
        axis = np.sqrt(np.maximum(0.0, 0.5 * (np.diag(R_err) + 1.0)))
        return theta * axis
    return (0.5 * theta / np.sin(theta)) * skew_vec


def get_ee_pose(model: mujoco.MjModel, data: mujoco.MjData, site_id: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (position [3], rotation_matrix [3x3]) of the end-effector site in world frame."""
    pos = data.site_xpos[site_id].copy()
    rot = data.site_xmat[site_id].reshape(3, 3).copy()
    return pos, rot


def get_ee_jacobian(model: mujoco.MjModel, data: mujoco.MjData, site_id: int) -> np.ndarray:
    """Compute full 6x6 geometric Jacobian J = [J_pos; J_rot] at the end-effector site."""
    nv = model.nv
    jacp = np.zeros((3, nv))
    jacr = np.zeros((3, nv))
    mujoco.mj_jacSite(model, data, jacp, jacr, site_id)
    return np.vstack([jacp, jacr])


def get_mass_matrix(model: mujoco.MjModel, data: mujoco.MjData) -> np.ndarray:
    """Return dense nv x nv joint-space inertia matrix M(q) including armature.

    Compatible with both MuJoCo 3.x (mj_fullM(m, dst, d.qM)) and MuJoCo 4.x (mj_fullM(m, d, dst)).
    """
    M = np.zeros((model.nv, model.nv))
    if hasattr(data, "qM"):
        mujoco.mj_fullM(model, M, data.qM)
    else:
        mujoco.mj_fullM(model, data, M)
    return M


def operational_space_inertia(
    J: np.ndarray,
    M_inv: np.ndarray,
    reg: float = 1e-5,
) -> np.ndarray:
    """Compute Operational-Space Inertia Matrix Lambda(q) = (J M^{-1} J^T + reg*I)^{-1}.

    Reference: Khatib (1987), Eq. (7)-(10).
    """
    A = J @ M_inv @ J.T
    A_reg = A + reg * np.eye(A.shape[0])
    return np.linalg.inv(A_reg)


def dynamically_consistent_nullspace(
    J: np.ndarray,
    M_inv: np.ndarray,
    Lambda: np.ndarray | None = None,
    reg: float = 1e-5,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute Khatib's dynamically consistent generalized inverse J_bar and null-space projector N^T.

    J_bar = M^{-1} J^T Lambda
    N^T   = I - J^T J_bar^T

    Guarantees dynamic consistency: J M^{-1} N^T == 0 (no acceleration leak into primary task).
    Reference: Khatib (1987), Section 4.
    """
    if Lambda is None:
        Lambda = operational_space_inertia(J, M_inv, reg=reg)
    J_bar = M_inv @ J.T @ Lambda
    N_T = np.eye(J.shape[1]) - J.T @ J_bar.T
    return J_bar, N_T


def kinematic_nullspace(J: np.ndarray, reg: float = 1e-5) -> tuple[np.ndarray, np.ndarray]:
    """Compute standard Moore-Penrose kinematic pseudoinverse J^+ and naive projector N_kin^T.

    J^+     = J^T (J J^T + reg*I)^{-1}
    N_kin^T = I - J^T (J^+)^T

    Note: In general J M^{-1} N_kin^T != 0, causing dynamic coupling disturbances on the task.
    """
    J_pinv = J.T @ np.linalg.inv(J @ J.T + reg * np.eye(J.shape[0]))
    N_kin_T = np.eye(J.shape[1]) - J.T @ J_pinv.T
    return J_pinv, N_kin_T


def solve_ik_6d(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    site_id: int,
    p_des: np.ndarray,
    R_des: np.ndarray,
    q_init: np.ndarray,
    max_iter: int = 300,
    tol: float = 1e-8,
    damping: float = 1e-4,
) -> np.ndarray:
    """Damped least-squares 6D inverse kinematics solver for clean episode initialization."""
    q = q_init.copy()
    q_backup = data.qpos.copy()
    dq_backup = data.qvel.copy()
    data.qvel[:] = 0.0

    for _ in range(max_iter):
        data.qpos[:] = q
        mujoco.mj_forward(model, data)
        p, R = get_ee_pose(model, data, site_id)
        err = np.concatenate([p_des - p, rotation_error_world(R_des, R)])
        if np.linalg.norm(err) < tol:
            break
        J = get_ee_jacobian(model, data, site_id)
        step = J.T @ np.linalg.solve(J @ J.T + damping * np.eye(6), err)
        q = q + 0.5 * step

    data.qpos[:] = q_backup
    data.qvel[:] = dq_backup
    mujoco.mj_forward(model, data)
    return q
