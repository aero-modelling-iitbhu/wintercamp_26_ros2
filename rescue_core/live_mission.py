"""Task 3b: the live rescue mission, judged inside the simulator node.

`MissionScenario` is a normal scenario for `Session`.  Its "target" is the CARROT: an invisible point that
moves towards the last waypoint the student's node published, at most `speed` metres per second.  The PID
controller (with the student's own Task 2b gains) chases the carrot.

It also does the judging (rescues, no-fly cells, landing, battery) and offers the same attributes as
`MissionAPI`, so `mission_metrics` and `level_report` from `mission.py` work on it unchanged.
"""
from __future__ import annotations

import math

import numpy as np

from .arena import generate_layout, obstacles
from .grid import cell_to_xy, xy_to_cell
from .mission import (ACTIVE_Z, CAPACITY_PRACTICE, RESCUE_HOLD_S, RESCUE_MAX_SPEED,
                      RESCUE_RADIUS, TIME_LIMIT_S)
from .scenarios import Scenario

DT = 0.02
LAND_Z = 0.12
ARENA_3B_SEED = 3131           # the Task 3b arena: the same for everyone (different from the Task 3 arena)
CAPACITY_LIMIT_3B = 120.0      # level 5 battery (3a uses 75: here the flight is stop to stop, so a little more)


class MissionScenario(Scenario):
    name = "task3b"
    student_axes = ("x", "y", "z")
    takeoff_done_z = ACTIVE_Z
    duration = TIME_LIMIT_S

    def __init__(self, seed: int, level: int = 1):
        self.layout = generate_layout(seed)
        self.level = level
        self.capacity = CAPACITY_LIMIT_3B if level == 5 else CAPACITY_PRACTICE
        self.seed = seed
        # --- the MissionAPI-like attributes used by mission_metrics
        self.home = self.layout["home"]
        self.survivors = [dict(s) for s in self.layout["survivors"]]
        self.obstacles = sorted(obstacles(self.layout))
        self._obst = set(self.obstacles)
        hx, hy = cell_to_xy(self.home)
        self.carrot = [hx, hy, 0.0]
        self.wp = (hx, hy, 0.0, 1.0)                  # x, y, z, speed: where the carrot is heading
        self.path: list[tuple] = []
        self.rescued: list[str] = []
        self.rescue_log: list[dict] = []
        self.nofly: list[tuple[str, float]] = []
        self.landed = False
        self.over: str | None = None
        self.done = False
        self.event_log: list[tuple[float, str]] = []   # (time, message): what terminal 1 said
        self.last_wp_t = 0.0                           # sim time of the last waypoint from the student
        self.t_end = None                              # the time the mission ended
        self.truth_used = False
        self.new_events: list[str] = []                # messages for the terminal / the /mission/rescued topic
        self.ses = None
        self._hold = {s["cell"]: 0.0 for s in self.survivors}
        self._seen_high = False
        self._land_ticks = 0

    # ------------------------------------------------------------ plumbing
    def bind(self, session):
        self.ses = session

    @property
    def sim(self):
        return self.ses.sim

    def time(self) -> float:
        return self.t_end if self.t_end is not None else self.ses.t

    def battery_percent(self) -> float:
        return max(0.0, 100.0 * self.sim.battery / self.capacity)

    def config_overrides(self) -> dict:
        return dict(battery_capacity=self.capacity, seed=0)

    def set_waypoint(self, x, y, z, speed):
        speed = max(0.2, min(2.0, float(speed)))
        z = max(0.0, min(3.0, float(z)))
        self.wp = (float(x), float(y), z, speed)

    # ------------------------------------------------------------ Scenario API
    def target(self, t, state):
        return tuple(self.carrot)

    def events(self, t, dt, sim, state):
        """Called every tick: move the carrot, then judge the drone's position."""
        if self.done:
            return
        c = self.carrot
        wx, wy, wz, speed = self.wp
        dx, dy = wx - c[0], wy - c[1]
        d = math.hypot(dx, dy)
        step = speed * DT
        if d > step:
            c[0] += dx / d * step
            c[1] += dy / d * step
        else:
            c[0], c[1] = wx, wy
        down = 0.5 if wz < 0.3 else 1.0                       # landing is gentle
        c[2] += max(-down * DT, min(1.0 * DT, wz - c[2]))
        p, v = sim.true_state()
        if self.landed:
            sim.set_command(armed=False)
            self._land_ticks += 1
            if self._land_ticks >= 25:
                self.path.append((t, float(p[0]), float(p[1]), float(p[2]), self.battery_percent()))
                self.done, self.t_end = True, t
                self.new_events.append("landed")
            return
        self.path.append((t, float(p[0]), float(p[1]), float(p[2]), self.battery_percent()))
        if p[2] > 0.5:
            self._seen_high = True
        if self._seen_high and wz < 0.3 and c[2] <= 0.02 and p[2] < LAND_Z and not sim.crashed:
            self.landed = True
            self.new_events.append("touchdown")
            return
        cell = xy_to_cell(p[0], p[1])
        if cell in self._obst and not any(cell == n for n, _ in self.nofly):
            self.nofly.append((cell, t))
            self.new_events.append(f"WARNING: you flew into the no-fly cell {cell} (a building or ruin)")
        speed_now = float(np.linalg.norm(v))
        for s in self.survivors:
            sc = s["cell"]
            if sc in self.rescued:
                continue
            sx, sy = cell_to_xy(sc)
            if math.hypot(p[0] - sx, p[1] - sy) <= RESCUE_RADIUS and speed_now <= RESCUE_MAX_SPEED and p[2] > 0.5:
                self._hold[sc] += DT
                if self._hold[sc] >= RESCUE_HOLD_S:
                    self.rescued.append(sc)
                    self.rescue_log.append({"cell": sc, "kind": s["kind"], "t": round(t, 1),
                                            "battery_left_pct": round(self.battery_percent(), 1)})
                    self.new_events.append(f"RESCUED the {s['kind']} survivor in {sc}")
            else:
                self._hold[sc] = 0.0
        if sim.crashed:
            self.over = f"crashed ({sim.crash_reason})"
        elif sim.battery <= 0:
            self.over = f"battery ran out over cell {cell}"
        elif t > TIME_LIMIT_S - DT:
            self.over = "time limit reached"
        if self.over:
            self.done, self.t_end = True, t
            self.new_events.append(f"MISSION OVER: {self.over}")
