"""Provided (reference) controllers.

`Assist` holds the axes a student is NOT tuning in a given task, so the drone
always has a competent controller on the other axes (like a flight computer).
"""
from __future__ import annotations

HOVER = 1500.0

# Sliders and gains files use "tuning units".  I and D are deliberately made gentler than the raw numbers,
# so that a small move of a slider has a small effect:   controller.ki = KI_SCALE * slider, etc.
GAIN_SCALE = {"kp": 1.0, "ki": 0.4, "kd": 0.25}


class PID:
    """Plain PID with anti-windup, derivative on measurement (no 'kick')."""

    def __init__(self, kp, ki, kd, limit=350.0, i_limit=150.0):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.limit, self.i_limit = limit, i_limit
        self.reset()

    def reset(self):
        self.integral = 0.0
        self.prev_meas = None
        self.d_filt = 0.0

    def update(self, target, measured, dt):
        err = target - measured
        self.integral += err * dt
        if self.ki > 0:
            lim = self.i_limit / self.ki
            self.integral = max(-lim, min(lim, self.integral))
        if self.prev_meas is None:
            self.prev_meas = measured
        raw_d = -(measured - self.prev_meas) / dt
        self.d_filt += 0.35 * (raw_d - self.d_filt)         # light low-pass on D
        self.prev_meas = measured
        out = self.kp * err + self.ki * self.integral + self.kd * self.d_filt
        return max(-self.limit, min(self.limit, out))


class Assist:
    """Good-enough PID on x, y, z.  Returns rc offsets (+- from 1500)."""

    def __init__(self):
        self.x = PID(300.0, 10.0, 250.0)
        self.y = PID(300.0, 10.0, 250.0)
        self.z = PID(200.0, 30.0, 150.0)

    def reset(self, axis=None):
        for a in ("x", "y", "z"):
            if axis in (None, a):
                getattr(self, a).reset()
