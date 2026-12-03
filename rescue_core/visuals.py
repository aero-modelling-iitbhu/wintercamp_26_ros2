"""Animation for the 3-D window: spinning rotors and the package.  Looks only - physics is untouched."""
from __future__ import annotations

import math

import mujoco

from .drone import G
from .model import DRONE_MASS, HIDDEN_Z, PACKAGE_POS

DROP_FROM = 0.7                   # m above its seat: the package visibly falls onto the drone
DROP_ACCEL = 6.0                  # m/s^2


class DroneVisuals:
    def __init__(self, model):
        def gid(name):
            return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, name)
        self.blades = [gid(f"d_blade{i}") for i in range(1, 5)]
        self.package = [gid(n) for n in ("pkg_box", "pkg_tape1", "pkg_tape2")]
        self.reset()

    def reset(self):
        self.angle = 0.0
        self.height = None            # package height above its seat; None = no package
        self.fall_speed = 0.0

    def update(self, model, sim, dt):
        """Change `model`'s rotor and package geoms to match the state of `sim` (a DroneSim)."""
        spinning = sim.cmd["armed"] and sim.battery > 0 and not sim.crashed
        if spinning:
            ratio = min(max(sim.thrust / (DRONE_MASS * G), 0.0), 2.0)
            # degrees per frame, kept below 90 so a two-blade propeller does not seem to run backwards
            self.angle += math.radians(24.0 + 28.0 * ratio) * (dt / 0.02)
        for i, geom in enumerate(self.blades):
            a = (self.angle if i % 2 == 0 else -self.angle) + i * math.pi / 4     # neighbours counter-rotate
            model.geom_quat[geom] = (math.cos(a / 2), 0.0, 0.0, math.sin(a / 2))
        if sim.payload > 0:
            if self.height is None:
                self.height, self.fall_speed = DROP_FROM, 0.0
            elif self.height > 0:
                self.fall_speed += DROP_ACCEL * dt
                self.height = max(0.0, self.height - self.fall_speed * dt)
        else:
            self.height = None
        z = HIDDEN_Z if self.height is None else PACKAGE_POS[2] + self.height
        for geom in self.package:
            model.geom_pos[geom] = (PACKAGE_POS[0], PACKAGE_POS[1], z)
