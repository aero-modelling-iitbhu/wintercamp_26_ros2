"""Headless runner: flies a scenario with student controllers + the Assist.

    log = run_scenario(Task2aAltitude(), {"z": my_controller})

`my_controller.update(target, measured, dt)` must return an rc OFFSET (the
sim adds it to 1500).  Mentors use this same function to score submissions.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .control import HOVER, Assist
from .drone import DroneSim, SimConfig
from .grid import cell_to_xy

DT = 0.02
OUT_LIMIT = 400.0
TAKEOFF_DONE_Z = 1.8


@dataclass
class RunLog:
    scenario: str
    t: list = field(default_factory=list)
    true: list = field(default_factory=list)       # (x, y, z) truth
    meas: list = field(default_factory=list)       # (x, y, z) what the controller saw
    target: list = field(default_factory=list)
    rc: list = field(default_factory=list)         # (roll, pitch, throttle) sent to the drone
    terms: list = field(default_factory=list)      # (p, i, d) of the student's z (or x) loop, if exposed
    events: list = field(default_factory=list)
    battery: list = field(default_factory=list)
    t_takeoff: float | None = None
    crashed: bool = False
    crash_reason: str = ""

    def arrays(self):
        return {k: np.array(getattr(self, k)) for k in ("t", "true", "meas", "target", "rc", "battery")}


def _clip(v):
    return float(max(-OUT_LIMIT, min(OUT_LIMIT, v)))


class Session:
    """One scenario, advanced one 50 Hz tick at a time.

    Per tick:  obs = session.observe()  ->  student computes offsets  ->
               session.step(offsets)    (offsets: {"x":..,"y":..,"z":..}, rc units)
    The live ROS 2 `sim_node` and the headless `run_scenario` both use this.
    """

    def __init__(self, scenario, layout=None, config: SimConfig | None = None):
        self.scenario = scenario
        self.layout = layout or scenario.layout_fn()
        self.sim = DroneSim(self.layout, config or SimConfig(**scenario.config_overrides()))
        self.assist = Assist()
        self.state = {"home_xy": cell_to_xy(self.layout["home"]), "t_takeoff": None,
                      "event_log": [], "dropped": False}
        self.log = RunLog(scenario.name)
        self.k = 0
        self.seen_high = False
        self.sim.set_command(armed=False)
        self.airborne = hasattr(scenario, "start_position")
        if self.airborne:                                     # practice: already flying
            self.sim.start_flying(*scenario.start_position(self.state["home_xy"]))
            self.state["t_takeoff"] = self.log.t_takeoff = 0.0

    @property
    def t(self):
        return self.k * DT

    @property
    def finished(self):
        return self.k >= int(self.scenario.duration / DT) or self.sim.crashed

    def student_axes_active(self):
        active = set(self.scenario.student_axes)
        if "x" in active and self.state["t_takeoff"] is None:
            active -= {"x", "y"}                      # climb with the helper first
        return active

    def observe(self):
        """Returns (measurement, target, student_axes_active)."""
        t, st = self.t, self.state
        self._m = self.sim.measure()
        if st["t_takeoff"] is None and self._m.z >= TAKEOFF_DONE_Z:
            st["t_takeoff"] = t
            self.log.t_takeoff = t
        self._tgt = self.scenario.target(t, st)
        return self._m, self._tgt, self.student_axes_active()

    def step(self, student_out: dict | None = None, terms=(0.0, 0.0, 0.0)):
        student_out = student_out or {}
        t, sim, st = self.t, self.sim, self.state
        m, tgt = self._m, self._tgt
        meas = (m.x, m.y, m.z)
        sim.set_command(armed=self.airborne or t >= 0.5)
        self.scenario.events(t, DT, sim, st)
        active = self.student_axes_active()
        out = {}
        for ax, i in (("x", 0), ("y", 1), ("z", 2)):
            if ax in active:
                out[ax] = _clip(student_out.get(ax, 0.0))
            else:
                out[ax] = getattr(self.assist, ax).update(tgt[i], meas[i], DT)
        sim.set_command(pitch=1500 + out["x"], roll=1500 + out["y"], throttle=HOVER + out["z"])
        sim.step(DT)
        p, v = sim.true_state()
        if p[2] > 0.5:
            self.seen_high = True
        if self.seen_high and not sim.crashed and p[2] < 0.06 and v[2] < -1.0:
            sim.crashed, sim.crash_reason = True, "hit the ground"
        lg = self.log
        lg.t.append(t); lg.true.append(tuple(p)); lg.meas.append(meas); lg.target.append(tgt)
        lg.rc.append((sim.cmd["roll"], sim.cmd["pitch"], sim.cmd["throttle"]))
        lg.battery.append(m.battery); lg.terms.append(tuple(terms))
        lg.events = st["event_log"]
        lg.crashed, lg.crash_reason = sim.crashed, sim.crash_reason
        self.k += 1
        return out


def run_scenario(scenario, controllers: dict, layout=None, config: SimConfig | None = None,
                 on_tick=None) -> RunLog:
    """Fly a whole scenario headless.  controllers: {"z": ctrl} or {"x": cx, "y": cy}."""
    ses = Session(scenario, layout, config)
    for c in controllers.values():
        if hasattr(c, "reset"):
            c.reset()
    while not ses.finished:
        m, tgt, active = ses.observe()
        meas = (m.x, m.y, m.z)
        outs, terms = {}, (0.0, 0.0, 0.0)
        for ax, i in (("x", 0), ("y", 1), ("z", 2)):
            if ax in active:
                outs[ax] = controllers[ax].update(tgt[i], meas[i], DT)
                if ax == scenario.student_axes[0]:
                    terms = tuple(getattr(controllers[ax], "last_terms", (0.0, 0.0, 0.0)))
            elif ax in scenario.student_axes and hasattr(controllers.get(ax), "reset"):
                controllers[ax].reset()                  # keep integrators fresh during takeoff
        ses.step(outs, terms)
        if on_tick:
            on_tick(ses.sim, ses.log, ses.t)
    return ses.log
