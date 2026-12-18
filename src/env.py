"""MuJoCo environment wrapper for UR5e surface wiping and interaction experiments."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import numpy as np
import mujoco

from .kinematics import get_ee_pose, get_ee_jacobian, get_mass_matrix, solve_ik_6d


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_XML_PATH = PROJECT_ROOT / "models" / "ur5e_wiping_scene.xml"

# Clean elbow-up posture at ee_tip = [0.48, 0.0, 0.28], tool +z pointing vertically down [0, 0, -1]
Q_HOME = np.array([2.85867, -1.61789, 1.85618, -1.80909, -1.5708, -1.85372], dtype=float)
R_VERTICAL_DOWN = np.array([
    [1.0, 0.0, 0.0],
    [0.0, -1.0, 0.0],
    [0.0, 0.0, -1.0],
], dtype=float)

# Nominal top surface height of the table in XML (table body z=0.18 + half-height 0.02)
Z_TABLE_NOMINAL = 0.20
TABLE_HALF_HEIGHT = 0.02
TABLE_CENTER_XY = np.array([0.48, 0.0], dtype=float)


@dataclass
class TableConfig:
    """Physical table configuration for controlled uncertainty experiments."""
    height_offset: float = 0.0          # [m] shift from nominal z=0.20 (e.g. +0.015 for +1.5 cm error)
    tilt_y_deg: float = 0.0             # [deg] pitch around world Y (raises/lowers height along X)
    tilt_x_deg: float = 0.0             # [deg] roll around world X (raises/lowers height along Y)
    friction: float = 0.12              # sliding friction coefficient
    solref_timeconst: float = 0.025     # contact compliance time constant (25 ms soft wiping pad)
    present: bool = True                # set False to move table away for pure free-space experiments


class UR5eInteractionEnv:
    """Clean CPU MuJoCo environment for torque-controlled UR5e contact experiments."""

    def __init__(self, xml_path: str | Path = DEFAULT_XML_PATH, table_cfg: TableConfig | None = None):
        self.xml_path = Path(xml_path)
        self.model = mujoco.MjModel.from_xml_path(str(self.xml_path))
        self.data = mujoco.MjData(self.model)

        self.ee_site_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, "ee_tip")
        self.ft_site_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, "ft_sensor_site")
        self.tip_geom_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_GEOM, "ee_tip_geom")
        self.table_geom_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_GEOM, "table_top")
        self.table_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "wiping_table")
        self.workbench_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "workbench_base")
        self.target_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "target_marker")
        self.target_mocap_id = int(self.model.body_mocapid[self.target_body_id])

        self.torque_limits = self.model.actuator_ctrlrange[:, 1].copy()
        self.dt = float(self.model.opt.timestep)

        # Save nominal table & workbench poses from XML
        self._nom_table_pos = self.model.body_pos[self.table_body_id].copy()
        self._nom_table_quat = self.model.body_quat[self.table_body_id].copy()
        self._nom_workbench_pos = self.model.body_pos[self.workbench_body_id].copy()

        # Sensor indices
        f_sid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SENSOR, "wrist_force")
        self._f_adr = int(self.model.sensor_adr[f_sid])
        self._tool_mass = float(self.model.body_mass[
            mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "wiping_tool")
        ])

        self.table_cfg = table_cfg or TableConfig()
        self.configure_table(self.table_cfg)
        self.reset()

    def configure_table(self, cfg: TableConfig) -> None:
        """Apply table height shift, tilt, friction, and contact stiffness."""
        self.table_cfg = cfg
        if not cfg.present:
            self.model.body_pos[self.table_body_id] = np.array([6.0, 0.0, -2.0])
            self.model.body_quat[self.table_body_id] = np.array([1.0, 0.0, 0.0, 0.0])
            self.model.body_pos[self.workbench_body_id] = np.array([6.0, 0.0, -2.0])
        else:
            self.model.body_pos[self.workbench_body_id] = self._nom_workbench_pos.copy()
            pos = self._nom_table_pos.copy()
            pos[2] = Z_TABLE_NOMINAL - TABLE_HALF_HEIGHT + cfg.height_offset
            # Compose roll (X) and pitch (Y) quaternion
            rx = np.deg2rad(cfg.tilt_x_deg)
            ry = np.deg2rad(cfg.tilt_y_deg)
            qx = np.array([np.cos(rx / 2), np.sin(rx / 2), 0.0, 0.0])
            qy = np.array([np.cos(ry / 2), 0.0, np.sin(ry / 2), 0.0])
            quat = np.zeros(4)
            mujoco.mju_mulQuat(quat, qy, qx)

            # Keep center of top surface at exact target height Z_TABLE_NOMINAL + height_offset
            R_t = np.zeros(9)
            mujoco.mju_quat2Mat(R_t, quat)
            R_t = R_t.reshape(3, 3)
            # Top center in world frame = body_pos + R_t @ [0, 0, TABLE_HALF_HEIGHT]
            top_center_des = np.array([TABLE_CENTER_XY[0], TABLE_CENTER_XY[1], Z_TABLE_NOMINAL + cfg.height_offset])
            self.model.body_pos[self.table_body_id] = top_center_des - R_t @ np.array([0.0, 0.0, TABLE_HALF_HEIGHT])
            self.model.body_quat[self.table_body_id] = quat

            self.model.geom_friction[self.table_geom_id, 0] = cfg.friction
            self.model.geom_friction[self.tip_geom_id, 0] = cfg.friction
            self.model.geom_solref[self.table_geom_id, 0] = cfg.solref_timeconst
            self.model.geom_solref[self.tip_geom_id, 0] = cfg.solref_timeconst

        mujoco.mj_forward(self.model, self.data)

    def true_table_height_at(self, x: float, y: float) -> float:
        """Return exact physical z-height of the table surface at world (x, y)."""
        if not self.table_cfg.present:
            return -np.inf
        pos = self.model.body_pos[self.table_body_id]
        quat = self.model.body_quat[self.table_body_id]
        R_t = np.zeros(9)
        mujoco.mju_quat2Mat(R_t, quat)
        R_t = R_t.reshape(3, 3)
        n = R_t[:, 2]
        p0 = pos + TABLE_HALF_HEIGHT * n
        # Plane equation: n . (p - p0) = 0 -> z = p0_z - (n_x*(x-p0_x) + n_y*(y-p0_y)) / n_z
        return float(p0[2] - (n[0] * (x - p0[0]) + n[1] * (y - p0[1])) / n[2])

    def reset(
        self,
        qpos: np.ndarray | None = None,
        ee_start_pos: np.ndarray | None = None,
        ee_start_rot: np.ndarray | None = None,
    ) -> None:
        """Reset simulation state either to explicit qpos or via exact IK to ee_start_pos."""
        mujoco.mj_resetData(self.model, self.data)
        if qpos is not None:
            self.data.qpos[:] = qpos
        elif ee_start_pos is not None:
            R_des = R_VERTICAL_DOWN if ee_start_rot is None else ee_start_rot
            q_sol = solve_ik_6d(self.model, self.data, self.ee_site_id, ee_start_pos, R_des, Q_HOME)
            self.data.qpos[:] = q_sol
        else:
            self.data.qpos[:] = Q_HOME
        self.data.qvel[:] = 0.0
        self.data.ctrl[:] = 0.0
        mujoco.mj_forward(self.model, self.data)

    def set_target_marker(self, pos: np.ndarray) -> None:
        """Move visual target sphere (no physics effect)."""
        self.data.mocap_pos[self.target_mocap_id] = pos

    def get_state(self) -> dict[str, np.ndarray | float]:
        """Collect all robot kinematic, dynamic, and contact measurements at current step."""
        q = self.data.qpos.copy()
        dq = self.data.qvel.copy()
        p, R = get_ee_pose(self.model, self.data, self.ee_site_id)
        J = get_ee_jacobian(self.model, self.data, self.ee_site_id)
        xdot = J @ dq
        M = get_mass_matrix(self.model, self.data)
        h = self.data.qfrc_bias.copy()
        f_contact = self.get_table_contact_force_world()
        f_wrist = self.get_wrist_sensor_force_world()
        return {
            "t": float(self.data.time),
            "q": q,
            "dq": dq,
            "p": p,
            "R": R,
            "J": J,
            "xdot": xdot,
            "M": M,
            "h": h,
            "f_contact": f_contact,
            "f_wrist": f_wrist,
        }

    def get_table_contact_force_world(self) -> np.ndarray:
        """Return exact world-frame 3D force exerted BY the table ON the wiping tip.

        When the robot pushes downward onto a horizontal table, f_contact[2] > 0.
        """
        f_total = np.zeros(3)
        c_wrench = np.zeros(6)
        for i in range(self.data.ncon):
            c = self.data.contact[i]
            g1, g2 = int(c.geom1), int(c.geom2)
            if {g1, g2} == {self.tip_geom_id, self.table_geom_id}:
                mujoco.mj_contactForce(self.model, self.data, i, c_wrench)
                # c.frame rows are [normal, tangent1, tangent2]; c_wrench[:3] acts FROM geom1 ON geom2
                R_c = c.frame.reshape(3, 3)
                f_world_on_g2 = R_c.T @ c_wrench[:3]
                if g2 == self.tip_geom_id:
                    f_total += f_world_on_g2
                else:
                    f_total -= f_world_on_g2
        return f_total

    def get_wrist_sensor_force_world(self) -> np.ndarray:
        """Read 3D external contact force from wrist F/T sensor, gravity-compensated in world frame.

        MuJoCo's <force> sensor measures force exerted by parent body on child body in site frame;
        thus F_sensor_world = m_tool * g_up - F_ext_on_tool => F_ext_on_tool = -F_sensor_world + [0,0,m_tool*g].
        Wait: empirically verified at static equilibrium so f_wrist[2] == f_contact[2].
        """
        f_local = self.data.sensordata[self._f_adr:self._f_adr + 3].copy()
        R_ft = self.data.site_xmat[self.ft_site_id].reshape(3, 3)
        f_world = R_ft @ f_local
        # Gravity compensation for the 0.25 kg wiping tool below the F/T sensor
        g_mag = abs(float(self.model.opt.gravity[2]))
        # At rest in free space (no contact), child hangs down so parent pulls UP (+z): f_world = [0, 0, +m*g]
        # During table push UP on tip (+F_c), parent pushes DOWN (-F_c): f_world = [0, 0, m*g - F_c]
        # Therefore external force ON tip = [0, 0, m*g] - f_world
        return np.array([0.0, 0.0, self._tool_mass * g_mag]) - f_world

    def step(self, tau: np.ndarray) -> np.ndarray:
        """Apply joint torques (clipped to UR5e actuator limits) and advance 1 step."""
        tau_clipped = np.clip(tau, -self.torque_limits, self.torque_limits)
        self.data.ctrl[:] = tau_clipped
        mujoco.mj_step(self.model, self.data)
        return tau_clipped
