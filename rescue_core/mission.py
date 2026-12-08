"""Task 3 engine: the mission API students program against, plus the measurements.

Students write `mission(api)` using plain, blocking calls:

    api.takeoff()
    api.fly_to_cell("E4", speed=1.0, hold=2.0)     # returns when the drone has arrived
    api.land()

The drone is flown by THEIR Task 2b controllers + gains (x, y and, if given, z; otherwise the helper holds height).
If anything ends the flight (crash, empty battery, time limit) the API raises `MissionOver` and the
run stops - students do not need to check for it.  No points are computed; see `mission_metrics`.
"""
from __future__ import annotations

import math
import time as _time

import numpy as np

from .arena import CAMP_SEED, generate_layout, obstacles
from .control import HOVER, Assist
from .drone import DroneSim, SimConfig
from .grid import MARGIN_PX, CELL_PX, N, cell_to_xy, xy_to_cell

DT = 0.02
CRUISE_Z = 1.5
ACTIVE_Z = 1.0                 # the student's x/y controllers take over above this height
RESCUE_RADIUS = 0.45           # m (horizontal) ...
RESCUE_HOLD_S = 2.0            # ... held this long, hovering slower than ...
RESCUE_MAX_SPEED = 0.35        # m/s
TIME_LIMIT_S = 300.0
OUT_LIMIT = 400.0
CAPACITY_PRACTICE = 400.0      # battery units for levels 1-4 (generous)
CAPACITY_LIMIT = 75.0          # battery units for level 5 (the limit)


class MissionOver(Exception):
    """Raised inside an API call when the flight ends (crash / battery / time)."""


class MissionAPI:
    def __init__(self, layout: dict, controllers: dict, capacity: float = CAPACITY_PRACTICE,
                 viewer: bool = False, seed: int | None = None):
        self.layout = layout
        self.controllers = controllers
        self.capacity = capacity
        self.sim = DroneSim(layout, SimConfig(battery_capacity=capacity, seed=0 if seed is None else seed))
        self.assist = Assist()
        self.home = layout["home"]
        rng = np.random.default_rng(layout["seed"] + 5)
        order = rng.permutation(len(layout["survivors"]))
        self.survivors = [dict(layout["survivors"][i]) for i in order]        # shuffled: order carries no hint
        self.obstacles = sorted(obstacles(layout))
        self._obst = set(self.obstacles)
        hx, hy = cell_to_xy(self.home)
        self.carrot = [hx, hy, 0.0]
        self.k = 0
        self.path: list[tuple] = []
        self.rescued: list[str] = []
        self.rescue_log: list[dict] = []
        self.nofly: list[tuple[str, float]] = []
        self.events: list[tuple[float, str]] = []
        self.landed = False
        self.over: str | None = None
        self._hold = {s["cell"]: 0.0 for s in self.survivors}
        self._student_active = False
        self._seen_high = False
        self.cell_log: list[str] = []
        self._viewer = None
        if viewer:
            try:
                import mujoco.viewer
                self._viewer = mujoco.viewer.launch_passive(self.sim.model, self.sim.data)
                self._viewer.cam.azimuth, self._viewer.cam.elevation, self._viewer.cam.distance = 60, -38, 10
                from .visuals import DroneVisuals
                self._visuals = DroneVisuals(self.sim.model)
            except Exception as e:
                print(f"(could not open the 3-D viewer: {e})")

    # ----------------------------------------------------------------- readings
    def time(self) -> float:
        return self.k * DT

    def position(self) -> tuple[float, float, float]:
        """Measured (noisy) position in metres."""
        m = self.sim.measure()
        return m.x, m.y, m.z

    def cell(self) -> str | None:
        p = self.sim.true_state()[0]
        return xy_to_cell(p[0], p[1])

    def battery_percent(self) -> float:
        return max(0.0, 100.0 * self.sim.battery / self.capacity)

    def at_target(self, x: float, y: float, tol: float = 0.3) -> bool:
        px, py, _ = self.position()
        return math.hypot(px - x, py - y) <= tol

    def log(self, msg: str):
        self.events.append((self.time(), msg))
        print(f"  [{self.time():6.1f}s] {msg}")

    # --------------------------------------------------------------------- tick
    def _tick(self):
        sim = self.sim
        m = sim.measure()
        meas = (m.x, m.y, m.z)
        sim.set_command(armed=not self.landed)
        tx, ty, tz = self.carrot
        if "z" in self.controllers and not self.landed:      # the student's own height gains
            if self.k == 0:
                self.controllers["z"].reset()
            oz = max(-OUT_LIMIT, min(OUT_LIMIT, float(self.controllers["z"].update(tz, meas[2], DT))))
        else:
            oz = self.assist.z.update(tz, meas[2], DT)
        if m.z >= ACTIVE_Z and not self.landed:
            if not self._student_active:
                for ax, c in self.controllers.items():
                    if ax != "z" and hasattr(c, "reset"):
                        c.reset()
                self._student_active = True
            ox = float(self.controllers["x"].update(tx, meas[0], DT))
            oy = float(self.controllers["y"].update(ty, meas[1], DT))
            ox, oy = (max(-OUT_LIMIT, min(OUT_LIMIT, v)) for v in (ox, oy))
        else:
            ox = self.assist.x.update(tx, meas[0], DT)
            oy = self.assist.y.update(ty, meas[1], DT)
        sim.set_command(pitch=1500 + ox, roll=1500 + oy, throttle=HOVER + oz)
        sim.step(DT)
        p, v = sim.true_state()
        self.k += 1
        t = self.time()
        self.path.append((t, float(p[0]), float(p[1]), float(p[2]), float(self.battery_percent())))
        if p[2] > 0.5:
            self._seen_high = True
        if self._seen_high and not sim.crashed and not self.landed and p[2] < 0.06 and v[2] < -1.0:
            sim.crashed, sim.crash_reason = True, "hit the ground"
        # no-fly cells (by rule, at any height) and cell trail
        c = xy_to_cell(p[0], p[1])
        if c and (not self.cell_log or self.cell_log[-1] != c):
            self.cell_log.append(c)
        if c in self._obst and not any(c == n for n, _ in self.nofly):
            self.nofly.append((c, t))
            self.log(f"WARNING: you flew into the no-fly cell {c} (a building or ruin)")
        # rescues: hover close to a survivor for RESCUE_HOLD_S
        speed = float(np.linalg.norm(v))
        for s in self.survivors:
            cell = s["cell"]
            if cell in self.rescued:
                continue
            sx, sy = cell_to_xy(cell)
            if math.hypot(p[0] - sx, p[1] - sy) <= RESCUE_RADIUS and speed <= RESCUE_MAX_SPEED and p[2] > 0.5:
                self._hold[cell] += DT
                if self._hold[cell] >= RESCUE_HOLD_S:
                    self.rescued.append(cell)
                    self.rescue_log.append({"cell": cell, "kind": s["kind"], "t": round(t, 1),
                                            "battery_left_pct": round(self.battery_percent(), 1)})
                    self.log(f"RESCUED the {s['kind']} survivor in {cell}  (battery {self.battery_percent():.0f}%)")
            else:
                self._hold[cell] = 0.0
        if self._viewer is not None:
            if self._viewer.is_running():
                self._visuals.update(self.sim.model, self.sim, DT)
                self._viewer.sync()
                _time.sleep(DT)
            else:
                self._viewer = None
        # end conditions
        if sim.crashed:
            self.over = f"crashed ({sim.crash_reason})"
        elif sim.battery <= 0 and not self.landed:
            self.over = f"battery ran out over cell {c}"
        elif t > TIME_LIMIT_S:
            self.over = "time limit reached"
        if self.over:
            self.log(f"MISSION OVER: {self.over}")
            raise MissionOver(self.over)

    # ------------------------------------------------------------------ commands
    def takeoff(self, z: float = CRUISE_Z):
        """Climb straight up from the pad to height z (m)."""
        self.log(f"takeoff to {z} m")
        self.carrot[2] = 0.0
        while self.sim.true_state()[0][2] < z - 0.1:
            self.carrot[2] = min(z, self.carrot[2] + 1.0 * DT)
            self._tick()
        self.carrot[2] = z

    def fly_to(self, x: float, y: float, z: float | None = None, speed: float = 1.0,
               hold: float = 0.0, tol: float = 0.3) -> bool:
        """Fly to (x, y) metres.  `speed` m/s (0.2-2.0; faster costs more battery per second but
        less per metre), `hold` seconds to hover there (only calm hovering counts).  Returns True when arrived."""
        speed = max(0.2, min(2.0, float(speed)))
        z = CRUISE_Z if z is None else z
        held = 0.0
        t_start = self.time()
        while True:
            dx, dy = x - self.carrot[0], y - self.carrot[1]
            d = math.hypot(dx, dy)
            step = speed * DT
            if d > step:
                self.carrot[0] += dx / d * step
                self.carrot[1] += dy / d * step
            else:
                self.carrot[0], self.carrot[1] = x, y
            dz = z - self.carrot[2]
            self.carrot[2] += max(-1.0 * DT, min(1.0 * DT, dz))
            self._tick()
            (px, py, _), vel = self.sim.true_state()
            settled = float(np.linalg.norm(vel)) <= 0.8 * RESCUE_MAX_SPEED        # hold counts only calm hovering
            if math.hypot(px - x, py - y) <= tol and d <= step and (settled or hold == 0.0):
                held += DT
                if held >= hold:
                    return True
            else:
                held = 0.0
            if self.time() - t_start > 120:
                self.log("fly_to gave up after 120 s")
                return False

    def fly_to_cell(self, cell: str, **kw) -> bool:
        x, y = cell_to_xy(cell)
        return self.fly_to(x, y, **kw)

    def hover(self, seconds: float):
        for _ in range(int(seconds / DT)):
            self._tick()

    def land(self):
        """Descend where you are and switch off.  (Fly back to the home pad first!)"""
        self.log("landing")
        while self.sim.true_state()[0][2] > 0.12:
            self.carrot[2] = max(0.0, self.carrot[2] - 0.5 * DT)
            self._tick()
        self.landed = True
        self.sim.set_command(armed=False)
        for _ in range(25):
            self.sim.step(DT)
            self.k += 1
        p = self.sim.true_state()[0]
        self.path.append((self.time(), float(p[0]), float(p[1]), float(p[2]), float(self.battery_percent())))
        self.log("landed")


# ---------------------------------------------------------------- measurements
def mission_metrics(api: MissionAPI) -> dict:
    p = np.array([[x, y] for _, x, y, _, _ in api.path]) if api.path else np.zeros((0, 2))
    length = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()) if len(p) > 1 else 0.0
    hx, hy = cell_to_xy(api.home)
    landed_home = bool(api.landed and api.path and math.hypot(api.path[-1][1] - hx, api.path[-1][2] - hy) < 0.7)
    crit_cells = {s["cell"] for s in api.survivors if s["kind"] == "critical"}
    order_violations = []
    done_crit: set[str] = set()
    for r in api.rescue_log:
        if r["kind"] == "critical":
            done_crit.add(r["cell"])
        elif done_crit != crit_cells:
            order_violations.append(f"rescued the stable survivor in {r['cell']} before every critical one")
    crit_times = [r["t"] for r in api.rescue_log if r["kind"] == "critical"]
    return {
        "survivors_total": len(api.survivors),
        "rescued_count": len(api.rescued),
        "critical_rescued": len(crit_times),
        "rescue_log": api.rescue_log,
        "critical_first": not order_violations and len(api.rescued) > 0,
        "order_violations": order_violations,
        "critical_rescue_times_s": crit_times,
        "last_critical_rescued_at_s": max(crit_times) if len(crit_times) == 3 else None,
        "nofly_cells_entered": [c for c, _ in api.nofly],
        "ended_early": api.over,
        "crashed": bool(api.sim.crashed),
        "landed_home": landed_home,
        "all_rescued": len(api.rescued) == len(api.survivors),
        "flight_time_s": round(api.time(), 1),
        "route_length_m": round(length, 1),
        "battery_capacity_units": api.capacity,
        "battery_left_pct": round(api.battery_percent(), 1),
    }


def level_report(m: dict, capacity_limit: bool) -> list[tuple[int, str, bool]]:
    """What each level asks for, and whether this run met it.  Informational - no points."""
    l1 = m["rescued_count"] >= 1
    l2 = m["all_rescued"] and m["landed_home"]
    l3 = l2 and m["critical_first"]
    l4 = l3 and not m["nofly_cells_entered"] and not m["crashed"]
    l5 = l4 and capacity_limit and m["battery_left_pct"] > 0
    return [(1, "reached at least one survivor", l1),
            (2, "reached all 7 survivors and landed on the home pad", l2),
            (3, "...and every critical survivor before any stable one", l3),
            (4, "...and never entered a building or ruin cell", l4),
            (5, "...and finished within the battery limit (run with --level 5)", l5)]


def run_summary(m: dict, level: int, levels: list, hints: list, events: list) -> dict:
    """One line of the run history: what this attempt achieved, what went wrong, what was said."""
    met = [lvl for lvl, _, ok in levels if ok]
    return {
        "level_run": level,
        "levels_met": met,
        "levels_met_count": len(met),
        "rank": [len(met), m["rescued_count"], m["battery_left_pct"]],      # decides which run is the "best"
        "rescued_count": m["rescued_count"],
        "critical_rescued": m["critical_rescued"],
        "landed_home": m["landed_home"],
        "ended_early": m["ended_early"],
        "flight_time_s": m["flight_time_s"],
        "route_length_m": m["route_length_m"],
        "battery_left_pct": m["battery_left_pct"],
        "nofly_cells_entered": m["nofly_cells_entered"],
        "order_violations": m["order_violations"],
        "hints": hints,
        "events": [[round(t, 1), text] for t, text in events],
    }


def run_mission(layout, mission_fn, controllers, capacity=CAPACITY_PRACTICE, viewer=False):
    api = MissionAPI(layout, controllers, capacity=capacity, viewer=viewer)
    try:
        mission_fn(api)
    except MissionOver:
        pass
    return api, mission_metrics(api)


def save_path_png(api: MissionAPI, path: str, title: str = "Your flight"):
    """Draw the flown path on the arena picture (for debugging and for the video)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from .render import render_arena

    img = render_arena(api.layout)
    fig, ax = plt.subplots(figsize=(8.5, 8.5))
    ax.imshow(img)

    def px(x, y):
        return MARGIN_PX + (x + N / 2) / N * (N * CELL_PX), MARGIN_PX + (N / 2 - y) / N * (N * CELL_PX)

    if api.path:
        xs, ys = zip(*[px(x, y) for _, x, y, _, _ in api.path])
        sc = ax.scatter(xs, ys, c=[b for *_, b in api.path], cmap="viridis", s=4, vmin=0, vmax=100)
        fig.colorbar(sc, ax=ax, fraction=0.035, pad=0.01, label="battery %")
    for i, r in enumerate(api.rescue_log):
        sx, sy = px(*cell_to_xy(r["cell"]))
        ax.text(sx + 18, sy - 18, str(i + 1), color="white", fontsize=11, weight="bold",
                bbox=dict(boxstyle="circle", fc="black", ec="none", alpha=0.75))
    for c, _ in api.nofly:
        ex, ey = px(*cell_to_xy(c))
        ax.plot(ex, ey, "rx", ms=22, mew=4)
    ax.set_title(f"{title}   (numbers = order rescued, red X = no-fly cell entered)")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)
