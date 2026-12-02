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


class Scenario:
    name = "base"
    student_axes: tuple = ()
    duration = 60.0
    layout_fn = staticmethod(training_layout)

    def target(self, t, state) -> tuple[float, float, float]:
        """Target (x, y, z) in metres.  `state` holds 'home_xy' and 't_takeoff'."""
        raise NotImplementedError

    def events(self, t, dt, sim, state) -> None:
        """Called every tick; apply disturbances to `sim`."""

    def config_overrides(self) -> dict:
        return {}


class Task2aAltitude(Scenario):
    """Tune throttle (z) only.  Targets step 1.5 -> 2.5 -> 1.5 m, payload drop, battery sag."""
    name = "task2a"
    student_axes = ("z",)
    duration = 75.0
    # (time, z target)
    STEPS = ((0.0, 1.5), (22.0, 2.5), (44.0, 1.5))
    PAYLOAD_T = 52.0
    PAYLOAD_KG = 0.10

    def target(self, t, state):
        z = self.STEPS[0][1]
        for ts, zt in self.STEPS:
            if t >= ts:
                z = zt
        x, y = state["home_xy"]
        return x, y, z

    def events(self, t, dt, sim, state):
        if t >= self.PAYLOAD_T and not state.get("dropped"):
            state["dropped"] = True
            sim.drop_payload(self.PAYLOAD_KG)
            state["event_log"].append((t, f"payload +{self.PAYLOAD_KG} kg"))


class Task2bFull(Scenario):
    """Tune x and y (z uses the provided assist).  Hold a point, survive a gust, fly a square."""
    name = "task2b"
    student_axes = ("x", "y")
    duration = 150.0
    stage = 3
    TAKEOFF_Z = 2.0
    P1 = (-1.5, -1.5)             # hold point, a short hop from the central home pad
    HOLD_END = 40.0               # seconds after takeoff (hold window)
    GUST_T = 40.0                 # seconds after takeoff
    GUST_LEN = 4.0
    GUST_N = (1.4, -1.0)          # newtons (x, y)
    SQUARE = ((-1.5, -1.5), (0.5, -1.5), (0.5, 0.5), (-1.5, 0.5), (-1.5, -1.5))   # centred on home
    LEG_S = 14.0
    SQUARE_T0 = 50.0              # seconds after takeoff

    def __init__(self, stage: int = 3):
        """stage 1: tune X only (Y helped).  stage 2: tune X and Y.  stage 3: + gust + square path."""
        self.stage = stage
        self.student_axes = ("x",) if stage == 1 else ("x", "y")
        if stage < 3:
            self.duration = 60.0
            self.GUST_T = self.SQUARE_T0 = 1e6          # no disturbances yet

    def target(self, t, state):
        z = self.TAKEOFF_Z
        if state.get("t_takeoff") is None:          # still climbing: hold the start point
            return state["home_xy"][0], state["home_xy"][1], z
        tt = t - state["t_takeoff"]
        if tt < self.SQUARE_T0:
            return self.P1[0], self.P1[1], z
        k = tt - self.SQUARE_T0
        leg = int(k // self.LEG_S)
        if leg >= len(self.SQUARE) - 1:
            return self.SQUARE[-1][0], self.SQUARE[-1][1], z
        (x0, y0), (x1, y1) = self.SQUARE[leg], self.SQUARE[leg + 1]
        f = (k - leg * self.LEG_S) / self.LEG_S
        return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, z

    def events(self, t, dt, sim, state):
        if state.get("t_takeoff") is None:
            return
        tt = t - state["t_takeoff"]
        if self.GUST_T <= tt < self.GUST_T + self.GUST_LEN:
            if not state.get("gust_on"):
                state["gust_on"] = True
                state["event_log"].append((t, "gust"))
            sim.set_wind(self.GUST_N[0], self.GUST_N[1], 0.0)
        elif state.get("gust_on"):
            state["gust_on"] = False
            sim.set_wind(0.0, 0.0, 0.0)



class Practice(Scenario):
    """Free tuning (live tuner).  The target never moves and nothing happens unless you ask for it.

    The drone starts already flying, and the "textbook" effects are made visible: motor lag, sensor delay,
    air drag and battery drain are (almost) removed, so with P only it keeps swinging, and every bit of D
    damps the swing a little more.  The scripted TEST runs keep all the imperfections.
    """
    name = "practice"
    duration = 3600.0

    def __init__(self, task: str = "2a"):
        self.task = task
        self.student_axes = ("z",) if task == "2a" else (("x",) if task == "2b1" else ("x", "y"))
        # where the drone starts, and the fixed target, relative to the home pad (x, y) and in metres (z)
        if task == "2a":
            self.start, self.goal = (0.0, 0.0, 1.0), (0.0, 0.0, 1.5)
        else:
            dy = 0.0 if task == "2b1" else -0.8
            self.start, self.goal = (0.0, 0.0, 2.0), (-0.8, dy, 2.0)

    def start_position(self, home_xy):
        return home_xy[0] + self.start[0], home_xy[1] + self.start[1], self.start[2]

    def target(self, t, state):
        hx, hy = state["home_xy"]
        return hx + self.goal[0], hy + self.goal[1], self.goal[2]

    def config_overrides(self) -> dict:
        # drag cancels the small destabilising effect of the 50 Hz loop and the attitude response
        return dict(motor_lag_s=0.0, latency_s=0.0, noise_xy_m=0.001, noise_z_m=0.001, sag_total=0.0,
                    drag=PRACTICE_DRAG, ideal_attitude=True,
                    battery_hover_rate=0.0, battery_speed_rate=0.0)


PRACTICE_DRAG = 0.018
