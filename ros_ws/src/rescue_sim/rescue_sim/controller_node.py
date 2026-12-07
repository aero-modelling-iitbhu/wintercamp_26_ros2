#!/usr/bin/env python3
"""controller_node - runs the STUDENT's PIDController on the drone's axes.

It loads the PIDController class from the student's file (parameter
`controller_file`) and applies the gains it hears on /pid/gains.
Stage rules (set by the tuner):  1 = P only,  2 = P + D,  3 = P + I + D.
"""
import os

import rclpy
from rclpy.node import Node

from std_msgs.msg import String

from rescue_msgs.msg import DroneState, PIDDebug, PIDGains, RCCommand
from rescue_core.control import GAIN_SCALE
from rescue_core.gains import find_gains
from rescue_core.results import ROOT
from rescue_core.taskrun import load_class

DEFAULT_CONTROLLER = os.path.join(ROOT, "tasks", "task2", "pid_controller.py")


class ControllerNode(Node):
    def __init__(self):
        super().__init__("controller_node")
        self.declare_parameter("controller_file", DEFAULT_CONTROLLER)
        self.declare_parameter("task", "2a")
        self.declare_parameter("axes", "")                  # normally left empty: "z" for 2a, "xyz" for 2b
        path = self.get_parameter("controller_file").value or DEFAULT_CONTROLLER
        if not os.path.exists(path):
            raise RuntimeError(f"controller_file not found: {path!r} - pass controller_file:=/path/to/pid_controller.py")
        cls = load_class(path)
        axes = self.get_parameter("axes").value
        if not axes:
            task = self.get_parameter("task").value
            axes = "z" if task == "2a" else "xyz"
        self.axes = list(axes)
        self.ctrl = {ax: cls() for ax in self.axes}
        self.stage = {ax: 1 for ax in self.axes}
        self.gains = {ax: (0.0, 0.0, 0.0) for ax in self.axes}
        self.prev_t = None
        self.pub = self.create_publisher(RCCommand, "/drone/rc_command", 10)
        self.dbg = self.create_publisher(PIDDebug, "/pid/debug", 10)
        self.create_subscription(DroneState, "/drone/state", self.on_state, 10)
        self.create_subscription(PIDGains, "/pid/gains", self.on_gains, 10)
        self.create_subscription(String, "/sim/event", self.on_event, 10)
        self._warned = False
        self._silent = 0                                    # ticks with gains set but zero output
        self.create_timer(3.0, self.check_alone)
        if self.get_parameter("task").value == "3b":        # Task 3b: no tuner - use the gains from Task 2b
            self.load_2b_gains()
        self.get_logger().info(f"controller_node ready: {self.axes} from {path}")

    def load_2b_gains(self):
        gains, source = find_gains()
        if gains is None:
            raise RuntimeError("No Task 2b gains found yet. Do a TEST run in Task 2b first "
                               "(its gains are picked up automatically).")
        self.get_logger().info(f"Using your Task 2b gains from {os.path.relpath(source, ROOT)}:")
        for ax in self.axes:
            g = gains.get(ax)
            if g is None:
                raise RuntimeError(f"your Task 2b gains have no '{ax}' entry")
            c = self.ctrl[ax]
            c.kp = float(g["kp"]) * GAIN_SCALE["kp"]
            c.ki = float(g["ki"]) * GAIN_SCALE["ki"]
            c.kd = float(g["kd"]) * GAIN_SCALE["kd"]
            self.get_logger().info(f"  {ax}:  Kp {g['kp']:.0f}   Ki {g['ki']:.0f}   Kd {g['kd']:.0f}")

    def on_event(self, msg):
        if msg.data == "shutdown":
            self.get_logger().info("a window of the session was closed - ending")
            raise SystemExit

    def check_alone(self):
        n = self.count_publishers("/drone/rc_command")
        if n > 1:
            self.get_logger().warn(f"{n} controllers are commanding the drone at once! Close the old "
                                   "controller_node terminals (or run: pkill -f controller_node) and start one.")

    def on_gains(self, g):
        if g.axis in self.ctrl:
            self.gains[g.axis] = (g.kp, g.ki, g.kd)
            self.stage[g.axis] = g.stage
            c = self.ctrl[g.axis]
            c.kp = float(g.kp) * GAIN_SCALE["kp"]
            c.ki = float(g.ki) * GAIN_SCALE["ki"] if g.stage >= 3 else 0.0
            c.kd = float(g.kd) * GAIN_SCALE["kd"] if g.stage >= 2 else 0.0

    def on_state(self, s):
        if s.status != "flying":
            return
        dt = 0.02 if self.prev_t is None or s.time <= self.prev_t else s.time - self.prev_t
        if s.time < (self.prev_t or 0.0):                  # run was reset
            for c in self.ctrl.values():
                c.reset()
        self.prev_t = s.time
        cmd = RCCommand()
        cmd.roll = cmd.pitch = cmd.yaw = cmd.throttle = 1500.0
        meas = {"x": s.x, "y": s.y, "z": s.z}
        tgt = {"x": s.target_x, "y": s.target_y, "z": s.target_z}
        act = {"x": s.active_x, "y": s.active_y, "z": s.active_z}
        for ax, c in self.ctrl.items():
            if not act[ax]:
                c.reset()
                continue
            try:
                out = float(c.update(tgt[ax], meas[ax], dt))
            except NotImplementedError:
                out = 0.0
            except Exception as e:                           # student bug: say so, keep flying
                if not self._warned:
                    self.get_logger().error(f"your controller raised an error: {e!r}")
                    self._warned = True
                out = 0.0
            if out == 0.0 and c.kp > 0 and abs(tgt[ax] - meas[ax]) > 0.2:
                self._silent += 1
                if self._silent == 100:                      # 2 s of nothing
                    self.get_logger().warn("Kp is set but the controller outputs 0. Has pid_controller.py been changed? "
                                           "Restore it with: git checkout tasks/task2/pid_controller.py")
            p, i, d = getattr(c, "last_terms", (0.0, 0.0, 0.0))
            dbg = PIDDebug(axis=ax, error=float(tgt[ax] - meas[ax]), p=float(p), i=float(i), d=float(d), output=out)
            self.dbg.publish(dbg)
            if ax == "x":
                cmd.pitch = 1500.0 + out
            elif ax == "y":
                cmd.roll = 1500.0 + out
            else:
                cmd.throttle = 1500.0 + out
        self.pub.publish(cmd)


def main():
    rclpy.init()
    node = ControllerNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
