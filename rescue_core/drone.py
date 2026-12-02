"""Simplified quadcopter on MuJoCo with a built-in attitude stabiliser.

Commands are what a flight controller in 'angle mode' accepts:
    roll, pitch, yaw, throttle   in 1000..2000 (1500 = neutral), plus `armed`.
  * pitch  > 1500  ->  drone tilts and accelerates toward +x
  * roll   > 1500  ->  drone tilts and accelerates toward +y
  * throttle: total thrust.  1000 = none, 2000 = twice the drone's weight.
    (1500 hovers an unloaded, full-battery drone.)  Yaw is held at 0.
Students tune only the POSITION loops (x, y, z); the drone balances itself.

Imperfections that make tuning interesting (all configurable in `SimConfig`):
motor lag, measurement noise + delay, battery sag, payload drop, wind.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import mujoco
import numpy as np

from .grid import cell_to_xy
from .model import DRONE_MASS, HOME_Z, build_xml

G = 9.81
TILT_MAX = np.deg2rad(28.0)          # angle at full stick (1000 / 2000)


@dataclass
class SimConfig:
    motor_lag_s: float = 0.10          # thrust follows the command with this time constant
    noise_xy_m: float = 0.004          # std-dev of position measurement noise
    noise_z_m: float = 0.004
    latency_s: float = 0.06            # measurement delay
    sag_total: float = 0.08            # thrust lost over `sag_time_s` (battery sag)
    sag_time_s: float = 150.0
    drag: float = 0.25                 # linear drag (N per m/s)
    battery_capacity: float = 100.0    # arbitrary units (Task 3 budget)
    battery_hover_rate: float = 0.35   # units / s while flying
    battery_speed_rate: float = 0.9    # extra units per (m/s)
    seed: int = 0
    # attitude stabiliser (not for students to touch)
    att_wn: float = 14.0
    att_zeta: float = 0.9
    ideal_attitude: bool = False       # practice mode: the drone tilts instantly to the commanded angle


@dataclass
class Measurement:
    t: float
    x: float
    y: float
    z: float
    battery: float
    armed: bool
    crashed: bool


class DroneSim:
    def __init__(self, layout: dict, config: SimConfig | None = None):
        self.layout = layout
        self.cfg = config or SimConfig()
        xml, assets = build_xml(layout)
        self.model = mujoco.MjModel.from_xml_string(xml, assets)
        self.data = mujoco.MjData(self.model)
        self.bid = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "drone")
        self._drone_geoms = {i for i in range(self.model.ngeom) if self.model.geom_bodyid[i] == self.bid}
        self._bld_geoms = {i for i in range(self.model.ngeom)
                           if (mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, i) or "").startswith("bld")}
        self.dt = float(self.model.opt.timestep)
        self.rng = np.random.default_rng(self.cfg.seed)
        self.reset()

    # ------------------------------------------------------------------ setup
    def reset(self):
        mujoco.mj_resetData(self.model, self.data)
        hx, hy = cell_to_xy(self.layout["home"])
        self.data.qpos[:3] = (hx, hy, HOME_Z)
        self.data.qpos[3:7] = (1, 0, 0, 0)
        mujoco.mj_forward(self.model, self.data)
        self.model.body_mass[self.bid] = DRONE_MASS
        self.cmd = dict(roll=1500.0, pitch=1500.0, yaw=1500.0, throttle=1000.0, armed=False)
        self.thrust = 0.0
        self.t = 0.0
        self.flight_t = 0.0
        self.battery = self.cfg.battery_capacity
        self.crashed = False
        self.crash_reason = ""
        self.wind = np.zeros(3)         # N, world frame
        self.payload = 0.0
        self._buf = deque(maxlen=max(2, int(round(self.cfg.latency_s / self.dt)) + 1))
        self._buf.extend([self._true_pos()] * self._buf.maxlen)
        self.trail: list[tuple[float, float, float]] = []

    def set_command(self, roll=None, pitch=None, yaw=None, throttle=None, armed=None):
        for k, v in (("roll", roll), ("pitch", pitch), ("yaw", yaw), ("throttle", throttle)):
            if v is not None:
                self.cmd[k] = float(np.clip(v, 1000, 2000))
        if armed is not None:
            self.cmd["armed"] = bool(armed)

    def start_flying(self, x, y, z):
        """Put the drone in the air, level, at rest, with the motors already at hover (practice mode)."""
        self.data.qpos[:3] = (x, y, z)
        self.data.qvel[:] = 0.0
        mujoco.mj_forward(self.model, self.data)
        self.thrust = DRONE_MASS * G
        self.cmd.update(throttle=1500.0, armed=True)
        self._buf.extend([self._true_pos()] * self._buf.maxlen)

    # -------------------------------------------------------- disturbances
    def set_wind(self, wx=0.0, wy=0.0, wz=0.0):
        self.wind = np.array([wx, wy, wz], dtype=float)

    def drop_payload(self, kg: float):
        """Add (or remove, negative) mass: the drone now needs more thrust to hover."""
        self.payload = max(0.0, self.payload + kg)
        self.model.body_mass[self.bid] = DRONE_MASS + self.payload

    # ------------------------------------------------------------- readings
    def _true_pos(self):
        return self.data.qpos[:3].copy()

    def true_state(self):
        return self._true_pos(), self.data.qvel[:3].copy()

    def measure(self) -> Measurement:
        x, y, z = self._buf[0]       # oldest sample = delayed by latency
        n = self.rng.normal
        return Measurement(self.t, x + n(0, self.cfg.noise_xy_m), y + n(0, self.cfg.noise_xy_m),
                           z + n(0, self.cfg.noise_z_m), max(self.battery, 0.0),
                           self.cmd["armed"], self.crashed)

    # ----------------------------------------------------------- dynamics
    def _euler(self, R):
        pitch = -np.arcsin(np.clip(R[2, 0], -1, 1))
        roll = np.arctan2(R[2, 1], R[2, 2])
        yaw = np.arctan2(R[1, 0], R[0, 0])
        return roll, pitch, yaw

    def _physics_step(self):
        cfg, d, m = self.cfg, self.data, self.model
        if cfg.ideal_attitude and self.cmd["armed"] and not self.crashed:
            hp = (self.cmd["pitch"] - 1500.0) / 500.0 * TILT_MAX / 2.0
            hr = -(self.cmd["roll"] - 1500.0) / 500.0 * TILT_MAX / 2.0
            d.qpos[3:7] = (np.cos(hp) * np.cos(hr), np.cos(hp) * np.sin(hr),
                           np.sin(hp) * np.cos(hr), -np.sin(hp) * np.sin(hr))
            d.qvel[3:6] = 0.0
            mujoco.mj_forward(m, d)
        R = d.xmat[self.bid].reshape(3, 3)
        roll, pitch, yaw = self._euler(R)

        armed = self.cmd["armed"] and self.battery > 0 and not self.crashed
        # --- thrust: command -> weight units, battery sag, motor lag
        total_mass = DRONE_MASS + self.payload
        sag = 1.0 - cfg.sag_total * min(self.flight_t / cfg.sag_time_s, 1.0)
        thr = np.clip((self.cmd["throttle"] - 1000.0) / 500.0, 0.0, 2.0)
        thrust_cmd = DRONE_MASS * G * thr * sag if armed else 0.0
        a = self.dt / (cfg.motor_lag_s + self.dt)
        self.thrust += a * (thrust_cmd - self.thrust)

        # --- attitude stabiliser (angle mode): PD on roll/pitch/yaw
        # +pitch tilts toward +x ; +roll command means toward +y, which is a
        # NEGATIVE rotation about body x, hence the sign flip on roll.
        pitch_des = (self.cmd["pitch"] - 1500.0) / 500.0 * TILT_MAX
        roll_des = -(self.cmd["roll"] - 1500.0) / 500.0 * TILT_MAX
        w_body = d.qvel[3:6]
        kp, kd = cfg.att_wn ** 2, 2 * cfg.att_zeta * cfg.att_wn
        I = m.body_inertia[self.bid]
        tau_body = np.array([
            I[0] * (kp * (roll_des - roll) - kd * w_body[0]),
            I[1] * (kp * (pitch_des - pitch) - kd * w_body[1]),
            I[2] * (kp * (-yaw) - kd * w_body[2]),
        ]) if armed else -0.05 * w_body

        if cfg.ideal_attitude and armed:
            tau_body = np.zeros(3)
        force = R[:, 2] * self.thrust + self.wind - cfg.drag * d.qvel[:3]
        d.xfrc_applied[self.bid, :3] = force
        d.xfrc_applied[self.bid, 3:] = R @ tau_body
        mujoco.mj_step(m, d)
        self.t += self.dt

        # --- bookkeeping: battery, crash detection, delayed measurement
        if armed:
            self.flight_t += self.dt
            speed = float(np.linalg.norm(d.qvel[:3]))
            self.battery -= self.dt * (cfg.battery_hover_rate + cfg.battery_speed_rate * speed)
        self._buf.append(self._true_pos())
        if not self.crashed:
            if abs(roll) > np.deg2rad(75) or abs(pitch) > np.deg2rad(75):
                self.crashed, self.crash_reason = True, "flipped over"
            else:
                for i in range(d.ncon):
                    c = d.contact[i]
                    pair = {c.geom1, c.geom2}
                    if pair & self._drone_geoms and pair & self._bld_geoms:
                        self.crashed, self.crash_reason = True, "hit a building"
                        break

    def step(self, seconds: float = 0.02):
        """Advance physics by `seconds` (default: one 50 Hz control tick)."""
        n = max(1, int(round(seconds / self.dt)))
        for _ in range(n):
            self._physics_step()
        p = self._true_pos()
        self.trail.append((float(p[0]), float(p[1]), float(p[2])))
