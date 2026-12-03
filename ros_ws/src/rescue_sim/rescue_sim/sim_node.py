#!/usr/bin/env python3
"""sim_node - runs the MuJoCo drone scenario in real time and publishes its state.

Topics:  publishes  /drone/state (rescue_msgs/DroneState)   50 Hz
         subscribes /drone/rc_command (rescue_msgs/RCCommand)  <- the student controller
                    /sim/event (std_msgs/String): "reset" | "payload"
                    /sim/event (std_msgs/String): "practice" | "test" | "start" | "reset" | "payload"
Modes:  "practice" (default): fixed target, no surprises, no result file.   "test": the scripted run.
Parameters: task  ("2a" | "2b"),  viewer (bool),  results_dir (str),
            autostart (bool, default false: the run waits for the tuner's Start button)
"""
import json
import os
import sys
import threading
import time

import mujoco
import numpy as np
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from rescue_msgs.msg import DroneState, PIDGains, RCCommand
from rescue_core.feedback import feedback_2a, feedback_2b, practice_hint
from rescue_core.runner import DT, Session
from rescue_core.scenarios import Practice, Task2aAltitude, Task2bFull
from rescue_core.results import ROOT, write_result
from rescue_core.scoring import metrics_task2a, metrics_task2b
from rescue_core.tuning_clock import TuningClock
from rescue_core.visuals import DroneVisuals


def make_scenario(task):
    if task == "2a":
        return Task2aAltitude()
    if task == "2b":
        return Task2bFull(stage=3)
    raise ValueError(f"unknown task {task!r}")


class SimNode(Node):
    def __init__(self):
        super().__init__("sim_node")
        self.declare_parameter("task", "2a")
        self.declare_parameter("viewer", False)
        self.declare_parameter("results_dir", os.getcwd())
        self.declare_parameter("mode", "practice")
        self.declare_parameter("autostart", False)
        self.declare_parameter("student_name", "")
        self.declare_parameter("controller_file", os.path.join(ROOT, "tasks", "task2", "pid_controller.py"))
        self.task = self.get_parameter("task").value
        self.results_dir = self.get_parameter("results_dir").value
        self.pub = self.create_publisher(DroneState, "/drone/state", 10)
        self.create_subscription(RCCommand, "/drone/rc_command", self.on_cmd, 10)
        self.create_subscription(String, "/sim/event", self.on_event, 10)
        self.pub_event = self.create_publisher(String, "/sim/event", 10)
        self.pub_info = self.create_publisher(String, "/sim/info", 10)   # short messages shown in the tuner
        self.create_subscription(PIDGains, "/pid/gains", self.on_gains, 10)
        self.gains = {}                                       # latest effective gains per axis (what the controller used)
        self.latest = {"x": 0.0, "y": 0.0, "z": 0.0}
        self.kp = {}                                          # latest Kp slider per axis
        self.viewer = None
        self.clock = TuningClock(self.task)                  # time spent tuning, for the result file
        self.tuning_at_test = None
        self.mode = self.get_parameter("mode").value
        self.started = bool(self.get_parameter("autostart").value)
        self._new_session()
        if self.started:
            self._count_run()
        if self.get_parameter("viewer").value:
            self._open_viewer()
        self.timer = self.create_timer(DT, self.tick)
        self.get_logger().info(f"sim_node ready: task {self.task}, run lasts {self.ses.scenario.duration:.0f} s")

    # ------------------------------------------------------------------ setup
    def _new_session(self):
        self.ses = Session(Practice(self.task) if self.mode == "practice" else make_scenario(self.task))
        self.done = False
        self.package = False
        self.hint_from = 0.0                                  # practice hints: time of the last gain change
        self.hint_given = False
        self.end_state = None
        self.latest = {"x": 0.0, "y": 0.0, "z": 0.0}
        self.get_logger().info(f"{self.mode} run started" if self.started else
                               "waiting: press 'Practice' or 'Test run' in the tuner")

    def _open_viewer(self):
        """Open the 3-D window in the background.  Opening it can hang on some machines, and that must
        never stop the simulator.  The window has its own copy of the scene, so Restart does not reopen it."""
        self._vmodel = self.ses.sim.model
        self._vdata = mujoco.MjData(self._vmodel)
        self._visuals = DroneVisuals(self._vmodel)                  # spinning rotors, the package
        hx, hy = self.ses.state["home_xy"]
        # a fixed camera close enough to see the drone; 2b needs a wider view for the sideways flight
        look, dist = ((hx, hy, 1.15), 3.2) if self.task == "2a" else ((hx - 0.5, hy - 0.5, 1.3), 5.2)

        def opener():
            try:
                import mujoco.viewer as mjviewer
                v = mjviewer.launch_passive(self._vmodel, self._vdata)
                v.cam.azimuth, v.cam.elevation, v.cam.distance = 60, -18, dist
                v.cam.lookat[:] = look
                self.viewer = v
                self.get_logger().info("3-D window is open")
            except Exception as e:                               # no display / no GL
                self.get_logger().warn(f"could not open the 3-D window ({e}); running without it")

        self._opener = threading.Thread(target=opener, daemon=True)
        self._opener.start()
        self._viewer_check = self.create_timer(10.0, self._check_viewer)

    def _check_viewer(self):
        self._viewer_check.cancel()
        if self.viewer is None and self._opener.is_alive():
            self.get_logger().warn("the 3-D window did not open. The simulator is running without it - "
                                   "to try again, press Ctrl+C here and start sim_node once more.")

    def _show(self):
        v = self.viewer
        if v is None or not v.is_running():
            return
        with v.lock():
            self._vdata.qpos[:] = self.ses.sim.data.qpos
            self._visuals.update(self._vmodel, self.ses.sim, DT)
            mujoco.mj_forward(self._vmodel, self._vdata)
        v.sync()

    # --------------------------------------------------------------- callbacks
    def on_cmd(self, msg):
        self.latest = {"x": msg.pitch - 1500.0, "y": msg.roll - 1500.0, "z": msg.throttle - 1500.0}

    def on_gains(self, g):
        self.kp[g.axis] = float(g.kp)
        new = {"kp": float(g.kp),
               "ki": float(g.ki) if g.stage >= 3 else 0.0,
               "kd": float(g.kd) if g.stage >= 2 else 0.0}
        if new != self.gains.get(g.axis):                     # wait for the new gains to show before hinting
            self.hint_from, self.hint_given = self.ses.t, False
        self.gains[g.axis] = new

    def _count_run(self):
        self.clock.run_started(self.mode)
        if self.mode == "test":
            self.tuning_at_test = self.clock.snapshot()       # time spent BEFORE this test run

    def practice_hints(self):
        """Terminal 1: about 10 s after the sliders stop moving, say what the drone is doing."""
        ses = self.ses
        if self.hint_given or ses.t - self.hint_from < 10.0 or len(ses.log.t) < 300:
            return
        self.hint_given = True
        n = 300                                               # the last 6 s
        err = np.array(ses.log.target[-n:]) - np.array(ses.log.true[-n:])
        tuned = [ax for ax in ses.scenario.student_axes if self.kp.get(ax, 0.0) > 0]
        if not tuned:
            self.get_logger().info("hint: nothing is being tuned yet. Raise a Kp slider.")
        for ax in tuned:
            self.get_logger().info("hint  " + practice_hint(ax, err[:, "xyz".index(ax)]))

    def end_session(self, reason, tell_others):
        """A window was closed: stop this program (and, if it was our window, the others too)."""
        self.clock.tick()
        if self.clock.data["first_started"]:
            self.clock.save()
        self.get_logger().info(f"{reason} - ending the session")
        if tell_others:
            self.pub_event.publish(String(data="shutdown"))
            time.sleep(0.5)
        if self.viewer is not None and self.viewer.is_running():
            self.viewer.close()
            time.sleep(0.5)
        sys.stdout.flush()
        os._exit(0)

    def on_event(self, msg):
        if msg.data == "shutdown":
            self.end_session("a window of the session was closed", tell_others=False)
        elif msg.data == "start":
            if not self.started:
                self.started = True
                self._count_run()
                self.get_logger().info("run started")
        elif msg.data in ("practice", "test", "reset"):
            if msg.data != "reset":
                self.mode = msg.data
            self.started = True
            self._new_session()
            self._count_run()
        elif msg.data == "payload":
            self.toggle_package()

    def say(self, text):
        self.get_logger().info(text)
        self.pub_info.publish(String(data=text))

    def toggle_package(self):
        """Practice only: the button puts a 100 g package on the drone, and takes it off again."""
        if not self.started or self.ses.finished:
            self.say("The drone is not flying. Press Practice first, then add the package.")
        elif self.mode != "practice":
            self.say("The test run drops its own package at 35 s. The button works in Practice.")
        else:
            self.package = not self.package
            self.ses.sim.drop_payload(0.10 if self.package else -0.10)
            self.say("Package ON the drone (+100 g). Press again to remove it." if self.package
                     else "Package removed.")

    # ------------------------------------------------------------------- tick
    def tick(self):
        if self.viewer is not None and not self.viewer.is_running():
            self.end_session("the 3-D window was closed", tell_others=True)
        self.clock.tick()
        ses = self.ses
        if ses.finished:
            if not self.done:
                self._finish()
            self.pub.publish(self.end_state)                 # keep talking, or the tuner thinks we vanished
            self._show()
            return
        if self.mode == "practice" and self.task == "2b":     # the helper holds every axis whose Kp is still 0
            ses.scenario.student_axes = tuple(ax for ax in "xyz" if self.kp.get(ax, 0.0) > 0)
        m, tgt, active = ses.observe()
        if not self.started:
            w = DroneState()
            w.status, w.x, w.y, w.z = "waiting", float(m.x), float(m.y), float(m.z)
            self.pub.publish(w)
            self._show()
            return
        s = DroneState()
        s.time = float(ses.t)
        s.x, s.y, s.z = float(m.x), float(m.y), float(m.z)
        s.target_x, s.target_y, s.target_z = (float(v) for v in tgt)
        s.battery, s.armed, s.crashed = float(m.battery), bool(m.armed), bool(m.crashed)
        s.active_x, s.active_y, s.active_z = "x" in active, "y" in active, "z" in active
        s.status = "flying"
        self.pub.publish(s)
        ses.step(self.latest)
        if self.mode == "practice":
            self.practice_hints()
        self._show()

    def _finish(self):
        self.done = True
        ses = self.ses
        sc = ses.scenario
        if self.mode == "practice":
            why = f" ({ses.sim.crash_reason})" if ses.sim.crashed else ""
            self.get_logger().info(f"practice flight ended{why}. Press Restart to fly again.")
            self._set_end_state("crashed" if ses.sim.crashed else "finished")
            return
        if self.task == "2a":
            m = metrics_task2a(ses.log, sc)
            res = {"metrics": m}
            msgs = feedback_2a(m, 3)
            name_task = "2a"
        else:
            m = metrics_task2b(ses.log, sc)
            res = {"metrics": m}
            msgs = feedback_2b(m)
            name_task = "2b"
        for line in msgs:
            self.get_logger().info("-> " + line)
        files = {}
        cf = self.get_parameter("controller_file").value
        if cf:
            files["pid_controller.py"] = cf
        res["live_run"] = True                                # gains came from the live tuner sliders
        axes = ("z",) if self.task == "2a" else ("x", "y", "z")
        res["gains"] = {ax: self.gains[ax] for ax in axes if ax in self.gains}
        res["tuning"] = self.tuning_at_test
        path = write_result(name_task, res, name=self.get_parameter("student_name").value or None,
                            files=files, out_dir=self.results_dir or None)
        self.get_logger().info(f"RESULT FILE written: {path}  (send it with your screen recording)")
        if self.task == "2b" and not m.get("crashed") and m.get("took_off") and {"x", "y"} <= set(self.gains):
            gp = os.path.join(ROOT, "tasks", "task3", "saved_gains.json")
            with open(gp, "w") as f:
                json.dump({ax: self.gains[ax] for ax in axes if ax in self.gains}, f, indent=2)
            self.get_logger().info("Your gains are saved: Task 3 will use them automatically.")
        self.say("Run finished" + (" (crashed)" if ses.sim.crashed else "") + ". Press Practice or Restart.")
        self._set_end_state("crashed" if ses.sim.crashed else "finished")

    def _set_end_state(self, status):
        p, _ = self.ses.sim.true_state()
        s = DroneState()
        s.status, s.x, s.y, s.z = status, float(p[0]), float(p[1]), float(p[2])
        self.end_state = s


def main():
    rclpy.init()
    node = SimNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node.clock.data["first_started"]:
            node.clock.tick()
            node.clock.save()
        if getattr(node, "_opener", None) is not None:       # the 3-D window's threads block a normal exit
            if node.viewer is not None:
                node.viewer.close()
                time.sleep(0.5)
            os._exit(0)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
