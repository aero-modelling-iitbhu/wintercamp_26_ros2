"""Task scenarios: targets over time + disturbances.

A scenario tells the runner (a) which axes belong to the student, (b) what the
targets are at time t, and (c) when disturbances happen.
"""
from __future__ import annotations

import numpy as np

from .arena import generate_layout

def training_layout() -> dict:
    """Empty training field: no buildings, no survivors (same style as the camp arena)."""
    lay = generate_layout(1)
    lay["standing"], lay["collapsed"], lay["survivors"] = [], [], []
    return lay


# Constant disturbances.  P and D alone settle OFF target because of these; only I can remove the offset.
WEAK_MOTORS = 0.90               # 2a: the motors give 10 % less than "neutral throttle = hover" assumes
BREEZE = (0.40, -0.35)           # 2b: steady side wind, newtons (x, y)
# Task 2a TEST runs only: the motors and the sensor answer later than the practice drone, so gains that are
# too aggressive start to wobble.
TEST_DELAY = dict(motor_lag_s=0.14, latency_s=0.12)


class Scenario:
    name = "base"
    student_axes: tuple = ()
    duration = 60.0
    ground_crash = True           # a fast touchdown after flying counts as a crash
    takeoff_done_z = 1.8          # x/y are handed to the student once the drone has climbed this high
    layout_fn = staticmethod(training_layout)

    def target(self, t, state) -> tuple[float, float, float]:
        """Target (x, y, z) in metres.  `state` holds 'home_xy' and 't_takeoff'."""
        raise NotImplementedError

    def events(self, t, dt, sim, state) -> None:
        """Called every tick; apply disturbances to `sim`."""

    def config_overrides(self) -> dict:
        return {}


class Task2aAltitude(Scenario):
    """Tune throttle (z) only.  Take off to a fixed 1.5 m; payload drop, battery sag, lag and noise."""
    name = "task2a"
    student_axes = ("z",)
    duration = 60.0
    TARGET_Z = 1.5
    PAYLOAD_T = 35.0
    PAYLOAD_KG = 0.10

    def config_overrides(self) -> dict:
        return dict(thrust_scale=WEAK_MOTORS, **TEST_DELAY)

    def target(self, t, state):
        x, y = state["home_xy"]
        return x, y, self.TARGET_Z

    def events(self, t, dt, sim, state):
        if t >= self.PAYLOAD_T and not state.get("dropped"):
            state["dropped"] = True
            sim.drop_payload(self.PAYLOAD_KG)
            state["event_log"].append((t, f"payload +{self.PAYLOAD_KG} kg"))


class Task2bFull(Scenario):
    """Tune x, y and z.  Fly to a fixed point and hold it through two gusts."""
    name = "task2b"
    student_axes = ("x", "y", "z")
    duration = 90.0
    stage = 3
    TAKEOFF_Z = 2.0
    P1 = (-1.5, -1.5)             # the fixed hold point, a short hop from the central home pad
    HOLD_END = 35.0               # seconds after takeoff (hold window)
    GUST_T = 40.0                 # seconds after takeoff
    GUST2_T = 62.0
    GUST_LEN = 4.0
    GUST_N = (1.0, -0.7)          # newtons (x, y)
    GUST2_N = (-1.0, 0.9)

    def config_overrides(self) -> dict:
        return dict(thrust_scale=WEAK_MOTORS, breeze_x_n=BREEZE[0], breeze_y_n=BREEZE[1])      # no extra delay: kept easy

    def __init__(self, stage: int = 3):
        """stage 1: tune X only (Y and Z helped).  stage 2: tune X, Y and Z.  stage 3: + two wind gusts."""
        self.stage = stage
        self.student_axes = ("x",) if stage == 1 else ("x", "y", "z")
        if stage < 3:
            self.duration = 60.0
            self.GUST_T = self.GUST2_T = 1e6            # no disturbances yet

    def target(self, t, state):
        if state.get("t_takeoff") is None:          # still climbing: hold the start point
            return state["home_xy"][0], state["home_xy"][1], self.TAKEOFF_Z
        return self.P1[0], self.P1[1], self.TAKEOFF_Z

    def events(self, t, dt, sim, state):
        if state.get("t_takeoff") is None:
            return
        tt = t - state["t_takeoff"]
        wind = None
        for start, newtons in ((self.GUST_T, self.GUST_N), (self.GUST2_T, self.GUST2_N)):
            if start <= tt < start + self.GUST_LEN:
                wind = newtons
        if wind:
            if not state.get("gust_on"):
                state["gust_on"] = True
                state["event_log"].append((t, "gust"))
            sim.set_wind(wind[0], wind[1], 0.0)
        elif state.get("gust_on"):
            state["gust_on"] = False
            sim.set_wind(0.0, 0.0, 0.0)


class Practice(Scenario):
    """Free tuning (live tuner).  The target never moves and nothing happens unless you ask for it.

    The drone starts on the ground.  The "textbook" effects are made visible: motor lag, sensor delay,
    air drag and battery drain are (almost) removed, so with P only it keeps swinging, and every bit of D
    damps the swing a little more.  The TEST runs keep all the imperfections.
    """
    name = "practice"
    duration = 3600.0
    ground_crash = False          # in practice a hard touchdown just bounces
    TAKEOFF_Z = 2.0

    def __init__(self, task: str = "2a"):
        self.task = task
        self.student_axes = ("z",) if task == "2a" else ("x", "y", "z")
        if task != "2a":
            self.takeoff_done_z = 0.5               # do not block x/y while z is still badly tuned
        # the fixed target: x, y relative to the home pad, z in metres
        if task == "2a":
            self.goal = (0.0, 0.0, 1.5)
        else:
            self.goal = (-0.8, -0.8, self.TAKEOFF_Z)

    def target(self, t, state):
        hx, hy = state["home_xy"]
        if self.task != "2a" and state.get("t_takeoff") is None:     # the helper climbs straight up first
            return hx, hy, self.goal[2]
        return hx + self.goal[0], hy + self.goal[1], self.goal[2]

    def config_overrides(self) -> dict:
        # drag cancels the small destabilising effect of the 50 Hz control loop
        extra = dict(thrust_scale=WEAK_MOTORS)
        if self.task != "2a":
            extra.update(breeze_x_n=BREEZE[0], breeze_y_n=BREEZE[1])
        return dict(**extra, motor_lag_s=0.0, latency_s=0.0, noise_xy_m=0.001, noise_z_m=0.001, sag_total=0.0,
                    drag=PRACTICE_DRAG, ideal_attitude=True, battery_hover_rate=0.0, battery_speed_rate=0.0)


PRACTICE_DRAG = 0.018
