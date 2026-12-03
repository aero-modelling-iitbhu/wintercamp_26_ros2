#!/usr/bin/env python3
"""tuner - live PID sliders + plots for Task 2a / 2b.

Sliders publish /pid/gains.  Stage selector: 1 = P only, 2 = P + D, 3 = P + I + D
(locked sliders are greyed out).  Buttons: practice (fixed target), restart, test run, drop the package (2a).
2a plots height against the target; 2b plots the error (target - position) of x, y and z, with separate
sliders for each axis and every gain unlocked.  Closing this window ends the whole session.
"""
import os
import signal
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from rescue_core.scoring import BRONZE_BAND
from rescue_msgs.msg import DroneState, PIDDebug, PIDGains

RANGES = {"kp": (0, 600), "ki": (0, 150), "kd": (0, 1600)}
WINDOW_S = {"2a": 60.0, "2b": 90.0}      # starting width of the graph; it widens when the line reaches the right edge
MAX_POINTS = 4000                        # per line when drawing (long flights are thinned out)
CLUB = "Aeromodelling Club IIT BHU"


class TunerNode(Node):
    def __init__(self):
        super().__init__("tuner")
        self.declare_parameter("task", "2a")
        self.task = self.get_parameter("task").value
        self.axes = ["z"] if self.task == "2a" else ["x", "y", "z"]
        self.pub_g = self.create_publisher(PIDGains, "/pid/gains", 10)
        self.pub_e = self.create_publisher(String, "/sim/event", 10)
        self.create_subscription(DroneState, "/drone/state", self.on_state, 10)
        self.create_subscription(PIDDebug, "/pid/debug", self.on_dbg, 10)
        self.window = WINDOW_S.get(self.task, 90.0)
        self.t = []                                          # the whole flight is kept until a new run starts
        self.pos = {ax: [] for ax in "xyz"}
        self.tgt = {ax: [] for ax in "xyz"}
        self.status = ""
        self.helped = []                                     # axes the helper is holding right now (2b)
        self.battery = 100.0
        self.last_state = 0.0                                # wall time of the last message from sim_node
        self.last_debug = 0.0                                # ... and from controller_node
        self.zero_ticks = 0                                  # controller silent although Kp is set
        self.kp = {}
        self.shutdown_requested = False                      # another window of the session was closed
        self.create_subscription(String, "/sim/event", self.on_event, 10)
        self.message = ""                                    # last note from sim_node
        self.create_subscription(String, "/sim/info", lambda m: setattr(self, "message", m.data), 10)

    def problem(self):
        """A plain-language reason why nothing is happening, or ''."""
        now = time.time()
        if now - self.last_state > 6.0:                   # a restart pauses data for a moment
            return "NO DATA from the simulator.\nIs sim_node (terminal 1) running?\nIf it is: Ctrl+C there, start it again."
        if self.status == "flying" and now - self.last_debug > 3.0:
            return "No controller is answering.\nStart controller_node (terminal 2)."
        if self.zero_ticks > 50:
            return "The controller outputs 0.\npid_controller.py seems to be changed:\nrun  git checkout tasks/task2/pid_controller.py"
        return ""

    def on_state(self, s):
        self.last_state = time.time()
        if s.status != "flying":
            self.helped = []
            self.zero_ticks = 0
            self.status = {"waiting": "waiting: press Practice or TEST run",
                           "finished": "run finished: press Practice or Restart",
                           "crashed": "crashed: press Practice or Restart"}.get(s.status, s.status)
            return
        if self.t and s.time < self.t[-1]:                   # new run
            for d in (self.t, *self.pos.values(), *self.tgt.values()):
                d.clear()
        self.t.append(s.time)
        for ax, v, tg in (("x", s.x, s.target_x), ("y", s.y, s.target_y), ("z", s.z, s.target_z)):
            self.pos[ax].append(v)
            self.tgt[ax].append(tg)
        self.battery = s.battery
        self.helped = [ax.upper() for ax, on in zip("xyz", (s.active_x, s.active_y, s.active_z))
                       if ax in self.axes and not on]
        self.status = "CRASHED" if s.crashed else "flying"

    def on_dbg(self, d):
        self.last_debug = time.time()
        silent = d.output == 0.0 and self.kp.get(d.axis, 0.0) > 0 and abs(d.error) > 0.2
        self.zero_ticks = self.zero_ticks + 1 if silent else 0

    def send_gains(self, axis, kp, ki, kd, stage):
        self.kp[axis] = float(kp)
        self.pub_g.publish(PIDGains(axis=axis, kp=float(kp), ki=float(ki), kd=float(kd), stage=int(stage)))

    def on_event(self, msg):
        if msg.data == "shutdown":
            self.shutdown_requested = True

    def event(self, name):
        if name in ("practice", "test", "reset"):
            self.message = ""
        self.pub_e.publish(String(data=name))


def main():
    rclpy.init()
    node = TunerNode()
    threading.Thread(target=rclpy.spin, args=(node,), daemon=True).start()

    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    root = tk.Tk()
    root.title(f"PID tuner - {CLUB}")
    top = ttk.Frame(root, padding=8)
    top.pack(side="left", fill="y")
    ttk.Label(top, text=CLUB, font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
    ttk.Label(top, text=f"Task {node.task}", font=("TkDefaultFont", 10)).pack(anchor="w", pady=(0, 8))

    stage = tk.IntVar(value=1 if node.task == "2a" else 3)     # 2b: every gain is unlocked
    sliders = {}                                            # (axis, gain) -> Scale

    def push(*_):
        if len(sliders) < 3 * len(node.axes):                # window still being built
            return
        for ax in node.axes:
            node.send_gains(ax, *(sliders[(ax, g)].get() for g in ("kp", "ki", "kd")), stage.get())

    def refresh_locks(*_):
        for (ax, g), sc in sliders.items():
            locked = (g == "kd" and stage.get() < 2) or (g == "ki" and stage.get() < 3)
            sc.state(["disabled"] if locked else ["!disabled"])
        push()

    if node.task == "2a":
        sf = ttk.LabelFrame(top, text="Stage (unlocks gains)")
        sf.pack(fill="x", pady=4)
        for v, txt in ((1, "1  P only"), (2, "2  P + D"), (3, "3  P + I + D")):
            ttk.Radiobutton(sf, text=txt, variable=stage, value=v, command=refresh_locks).pack(anchor="w")
    for ax in node.axes:
        f = ttk.LabelFrame(top, text=f"{ax.upper()} axis" + (" (height)" if ax == "z" else ""))
        f.pack(fill="x", pady=4)
        for g, (lo, hi) in RANGES.items():
            row = ttk.Frame(f)
            row.pack(fill="x")
            ttk.Label(row, text=g.upper(), width=3).pack(side="left")
            sc = ttk.Scale(row, from_=lo, to=hi, orient="horizontal", length=220, command=lambda v: push())
            sc.set(0)
            sc.pack(side="left")
            val = ttk.Label(row, width=5)
            val.pack(side="left")
            sc.configure(command=lambda v, val=val: (val.configure(text=f"{float(v):.0f}"), push()))
            sliders[(ax, g)] = sc
    ttk.Button(top, text="Practice (fixed target)", command=lambda: node.event("practice")).pack(fill="x", pady=(10, 2))
    ttk.Button(top, text="Restart", command=lambda: node.event("reset")).pack(fill="x", pady=2)
    ttk.Button(top, text="TEST run (writes result file)",
               command=lambda: node.event("test")).pack(fill="x", pady=(10, 2))
    if node.task == "2a":
        ttk.Button(top, text="Add / remove 100 g package (practice)", command=lambda: node.event("payload")).pack(fill="x", pady=2)
    info = ttk.Label(top, text="", wraplength=290, justify="left")
    info.pack(anchor="w", pady=8)

    fig = Figure(figsize=(7.5, 5), dpi=100)
    ax1 = fig.add_subplot(111)
    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.get_tk_widget().pack(side="right", fill="both", expand=True)

    def close_window():                                      # the window's X button: end the whole session
        node.event("shutdown")
        time.sleep(0.4)
        root.quit()

    root.protocol("WM_DELETE_WINDOW", close_window)

    colours = {"x": "#d62728", "y": "#1f77b4", "z": "#9467bd"}
    lines = {}                                               # made once, then only their data changes
    if node.task == "2a":
        lines["z"], = ax1.plot([], [], label="z actual")
        lines["target"], = ax1.plot([], [], "--", label="z target")
        ax1.set_ylabel("position (m)")
    else:                                                    # one graph for all axes: zero stays in the middle
        ax1.axhline(0.0, color="black", linewidth=1, linestyle="--")
        for a, colour in colours.items():
            lines[a], = ax1.plot([], [], color=colour, label=f"{a} error (bronze: \u00b1{BRONZE_BAND[a]} m)")
            for edge in (-BRONZE_BAND[a], BRONZE_BAND[a]):   # each axis has its own limit, dotted in its colour
                ax1.axhline(edge, color=colour, linewidth=.8, linestyle=":")
        ax1.set_ylabel("error = target - position (m)")
    ax1.set_xlabel("time (s)"); ax1.grid(alpha=.3)
    ax1.legend(loc="upper right", fontsize=9)
    ax1.set_xlim(0, node.window)
    ax1.set_ylim(*((-0.2, 2.7) if node.task == "2a" else (-0.8, 0.8)))
    fig.tight_layout()

    def draw_graph():
        t = list(node.t)                                     # snapshots: the ROS thread keeps appending
        data = {}
        for a in node.axes:
            pos, tgt = list(node.pos[a]), list(node.tgt[a])
            m = min(len(t), len(pos), len(tgt))
            data[a] = (t[-m:] if m else [], pos[-m:] if m else [], tgt[-m:] if m else [])
        width = node.window
        while t and t[-1] > width:                           # never cut off the start: widen instead
            width *= 1.5
        ax1.set_xlim(0, width)
        step = max(1, len(t) // MAX_POINTS)
        if node.task == "2a":
            ts, pos, tgt = data["z"]
            lines["z"].set_data(ts[::step], pos[::step])
            lines["target"].set_data(ts[::step], tgt[::step])
            if ts:                                           # steady scale: the target line must not seem to move
                ax1.set_ylim(min(min(tgt) - 1.7, min(pos) - 0.1), max(max(tgt) + 1.2, max(pos) + 0.1))
        else:
            largest = 0.0
            for a, (ts, pos, tgt) in data.items():
                err = [g - v for g, v in zip(tgt, pos)]
                lines[a].set_data(ts[::step], err[::step])
                largest = max([largest] + [abs(e) for e in err])
            limit = max(0.8, largest * 1.1)
            ax1.set_ylim(-limit, limit)
        canvas.draw_idle()

    def redraw():
        if node.shutdown_requested:
            root.quit()
            return
        draw_graph()
        problem = node.problem()
        helper = f"\nhelper is holding: {', '.join(node.helped)}" if node.task != "2a" and node.helped else ""
        info.configure(text=problem or f"status: {node.status}\nbattery: {node.battery:.0f}%{helper}\n\n{node.message}",
                       foreground="#c0392b" if problem else "")
        root.after(200, redraw)

    def keep_sending():
        push()
        root.after(1000, keep_sending)

    refresh_locks()
    keep_sending()
    redraw()
    def quit_on_signal(*_):                                  # Ctrl+C in the terminal closes the window
        root.quit()

    signal.signal(signal.SIGINT, quit_on_signal)             # after rclpy.init, which sets its own handler
    signal.signal(signal.SIGTERM, quit_on_signal)
    try:
        root.mainloop()                                      # redraw() wakes Python often enough to see signals
    finally:
        if rclpy.ok():
            rclpy.shutdown()
        sys.stdout.flush()
        os._exit(0)                                          # the ROS spin thread would otherwise abort on exit


if __name__ == "__main__":
    main()
