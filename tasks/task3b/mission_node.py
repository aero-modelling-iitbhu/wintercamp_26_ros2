#!/usr/bin/env python3
"""
TASK 3b (BONUS) - YOUR MISSION NODE.                         Aeromodelling Club IIT BHU

WHAT IS THIS FILE?
    A ROS 2 node: a small program that talks to other programs by sending and receiving MESSAGES on named
    TOPICS.  It is the "pilot" of the drone.  You run three programs at the same time, in three terminals:

        terminal 1   sim_node          the world: the drone, the arena, the judge       (given)
        terminal 2   controller_node   keeps the drone on its target, with YOUR 2b gains (given)
        terminal 3   mission_node      THIS FILE: decides where the drone flies          (you write it)

    Terminal 1 tells you where the drone is.  You decide the next place to fly to and tell terminal 1.
    The controller (terminal 2) does the actual flying towards that place.

    The messages used:
        /drone/state        sim_node  --->  you      the drone's position, 50 times a second   (you SUBSCRIBE)
        /mission/waypoint   you       --->  sim_node "fly to this point"                       (you PUBLISH)
        /mission/info       sim_node  --->  you      the home cell, no-fly cells, photo        (done for you)
        /mission/rescued    sim_node  --->  you      one message per rescued survivor          (optional)

WHAT IS ALREADY DONE FOR YOU (read it, but you do not have to change it)
    * build_plan(): uses YOUR Task 1 code (find_survivors), and YOUR Task 3 code (plan_order, plan_route)
      to turn the photo into a list of STOPS: the cells to visit, in order.
    * on_info(): receives the arena information and calls build_plan().
    * the IDLE and TAKEOFF states.

WHAT YOU WRITE: THREE TODO BLOCKS (search for "TODO")
    TODO 1   in __init__       create the publisher and the subscriber
    TODO 2   send_waypoint()   build a Waypoint message and publish it
    TODO 3   on_state()        the state machine: GO -> HOVER -> ... -> HOME -> LAND

RUN (see TASK_3B.md for all the steps):
    ros2 run rescue_sim sim_node --ros-args -p task:=3b -p viewer:=true     # terminal 1
    ros2 run rescue_sim controller_node --ros-args -p task:=3b              # terminal 2
    python3 tasks/task3b/mission_node.py                                    # terminal 3
Useful when you are stuck:
    ros2 topic list                       what topics exist
    ros2 topic echo /drone/state          what the drone is telling you, live
    ros2 topic echo /mission/waypoint     what YOU are telling the drone
    ros2 interface show rescue_msgs/msg/Waypoint     the fields of a message

USING AI?  Ask it to EXPLAIN one TODO at a time.  Your mission is judged on a different arena for each student,
and on a hazy photo for the final marking, so code you do not understand will not survive.
"""
import importlib.util
import json
import math
import os
import sys

import cv2
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from rescue_msgs.msg import DroneState, Waypoint
from rescue_core.grid import cell_to_xy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

# ----------------------------------------------------------------------------------------------------------
# SETTINGS: numbers you may change.
# ----------------------------------------------------------------------------------------------------------
CRUISE_Z = 1.5       # flying height, metres
SPEED = 0.5          # metres per second.  Faster = less battery per metre, but a soft controller overshoots.
MAX_HOVER_S = 12.0   # the longest we wait over a survivor.  A rescue needs 2 s of CALM hovering; a drone with
                     # wobbly gains may need a while to settle.  (We leave earlier if the rescue is announced.)
TOL_STOP = 0.40      # an ordinary stop counts as "reached" when the drone is this close (metres) ...
TOL_RESCUE = 0.30    # ... and a stop where we hover over a survivor, this close.


def load_function(path, name):
    """Load one function from a Python file by its path (used for YOUR Task 1 and Task 3 files)."""
    spec = importlib.util.spec_from_file_location("student_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name)


def dist_xy(ax, ay, bx, by):
    """Straight-line distance between two points on the ground (metres)."""
    return math.hypot(ax - bx, ay - by)


class MissionNode(Node):
    def __init__(self):
        super().__init__("mission_node")
        # Parameters let you change a setting from the command line:  --ros-args -p truth:=true
        self.declare_parameter("task1_file", os.path.join(ROOT, "tasks", "task1", "task1.py"))
        self.declare_parameter("mission_file", os.path.join(ROOT, "tasks", "task3", "mission.py"))
        self.declare_parameter("truth", False)     # stuck on Task 1?  truth:=true gives you the survivors' cells
                                                   # (it is written in your result file)

        # ---- the state of the mission ----
        self.state = "IDLE"      # IDLE -> TAKEOFF -> GO -> HOVER -> GO -> ... -> LAND -> DONE
        self.plan = []           # the list of stops, made by build_plan(): {"cell", "x", "y", "hold"}
        self.i = 0               # which stop we are flying to now (an index into self.plan)
        self.t_hover = None      # the simulator time at which the current hover began
        self.rescued_before = 0  # how many were rescued when the current hover began
        self.home = None         # (x, y) of the home pad
        self.rescued = 0

        # ---- messages ----
        # This line is a finished EXAMPLE of a subscription.  Read it word by word:
        #     create_subscription( message type , topic name , function to call when one arrives , queue size )
        self.create_subscription(String, "/mission/info", self.on_info, 10)
        self.create_subscription(String, "/mission/rescued", self.on_rescued, 10)
        self.pub_event = self.create_publisher(String, "/sim/event", 10)   # also an example of a publisher

        # TODO 1: the two lines this node still needs.
        #   (a) a PUBLISHER for waypoints, saved as self.wp_pub:
        #           self.wp_pub = self.create_publisher( message type , topic name , queue size )
        #       message type: Waypoint (already imported)      topic name: "/mission/waypoint"      queue size: 10
        #   (b) a SUBSCRIPTION to the drone's state that calls self.on_state:
        #           message type: DroneState (already imported)  topic name: "/drone/state"          queue size: 10
        #   Hint: copy the example above and change the three things that differ.
        raise NotImplementedError("TODO 1: create self.wp_pub and subscribe to /drone/state")

        if self.get_parameter("truth").value:
            self.pub_event.publish(String(data="truth"))
        self.get_logger().info("mission_node ready: waiting for the arena information from sim_node...")

    # ------------------------------------------------------------------------------------------------------
    # TODO 2: sending a waypoint.
    # ------------------------------------------------------------------------------------------------------
    def send_waypoint(self, x, y, z, speed):
        """Tell the drone: fly to (x, y) at height z, at most `speed` metres per second.   z = 0 means land."""
        # A message is an object with fields.  Make one, fill the four fields, publish it:
        #       msg = Waypoint()
        #       msg.x = float(x)        <- fields are numbers; float(...) avoids type errors
        #       ... y, z and speed in the same way ...
        #       self.wp_pub.publish(msg)
        raise NotImplementedError("TODO 2: build a Waypoint message and publish it")

    # ------------------------------------------------------------------------------------------------------
    # TODO 3: the state machine.  Called for EVERY /drone/state message (50 times a second).
    # ------------------------------------------------------------------------------------------------------
    def on_state(self, s):
        """s is a DroneState message:  s.x  s.y  s.z (metres)   s.time (seconds)   s.battery (percent)
        s.status ("waiting", "flying", "finished" or "crashed")."""

        if s.status in ("finished", "crashed"):          # the simulator says the run is over
            if self.state != "DONE":
                self.state = "DONE"
                self.get_logger().info(f"the run is over ({s.status}). The result is shown in terminal 1.")
            return
        if self.state == "DONE" or not self.plan:         # nothing to do (or no plan yet)
            return

        # ---- IDLE (done for you): the first message has arrived.  Climb straight up from the home pad. ----
        if self.state == "IDLE":
            self.home = (s.x, s.y)
            self.send_waypoint(self.home[0], self.home[1], CRUISE_Z, 0.8)
            self.state = "TAKEOFF"
            self.get_logger().info("state: TAKEOFF")
            return

        # ---- TAKEOFF (done for you): wait until we are high enough, then start the first leg. ----
        if self.state == "TAKEOFF":
            if s.z >= CRUISE_Z - 0.15:
                self.i = 0
                self.fly_to_stop()
                self.state = "GO"
                self.get_logger().info("state: GO")
            return

        stop = self.plan[self.i] if self.i < len(self.plan) else None

        # ---- GO: flying to self.plan[self.i] ----
        if self.state == "GO":
            # TODO 3a: has the drone ARRIVED?
            #   * distance = dist_xy(s.x, s.y, stop["x"], stop["y"])
            #   * the limit is TOL_RESCUE if stop["hold"] > 0 else TOL_STOP
            #   * if it is close enough:  remember the time (self.t_hover = s.time), remember how many survivors are
            #     rescued now (self.rescued_before = self.rescued) and set self.state = "HOVER"
            #   Nothing needs to be published here: the drone is already flying to the stop.
            raise NotImplementedError("TODO 3a: GO state")

        # ---- HOVER: wait over the stop until the survivor is rescued (stop["hold"] == 0: do not wait) ----
        elif self.state == "HOVER":
            # TODO 3b: are we finished with this stop?  It is finished when
            #     - stop["hold"] == 0  (an ordinary stop on the way: nothing to wait for), or
            #     - self.rescued > self.rescued_before   (on_rescued counted a new rescue), or
            #     - s.time - self.t_hover > MAX_HOVER_S  (give up waiting).
            #   (use s.time, NOT the computer's clock: the simulator's time can run slower than real time)
            #   * if finished:  self.i += 1
            #               if there are stops left (self.i < len(self.plan)):  self.fly_to_stop() and self.state = "GO"
            #               else: every stop is done -> send_waypoint to the home pad at CRUISE_Z (home is
            #                     self.home), and set self.state = "HOME"
            raise NotImplementedError("TODO 3b: HOVER state")

        # ---- HOME: flying back to the pad ----
        elif self.state == "HOME":
            # TODO 3c: when the drone is within TOL_STOP of self.home, LAND:
            #   send_waypoint(home x, home y, 0.0, 0.4)      <- z = 0 is "come down"
            #   self.state = "LAND"
            # (in the LAND state nothing more is needed: the simulator switches off and reports the result.)
            raise NotImplementedError("TODO 3c: HOME state")

    def fly_to_stop(self):
        """(done for you) Publish the waypoint of the current stop."""
        stop = self.plan[self.i]
        self.send_waypoint(stop["x"], stop["y"], CRUISE_Z, SPEED)
        self.get_logger().info(f"flying to stop {self.i + 1}/{len(self.plan)}: {stop['cell']}"
                               + (f"   (hover {stop['hold']:.0f} s)" if stop["hold"] > 0 else ""))

    # ------------------------------------------------------------------------------------------------------
    # DONE FOR YOU: arena information -> plan
    # ------------------------------------------------------------------------------------------------------
    def on_info(self, msg):
        """/mission/info arrives once a second.  The first one (with a photo) is used to make the plan."""
        if self.plan:
            return
        info = json.loads(msg.data)               # a JSON text -> a Python dictionary
        if self.get_parameter("truth").value and "survivors_truth" not in info:
            return                                 # wait for the truth to arrive
        try:
            self.plan = self.build_plan(info)
        except Exception as e:                    # your own code from Task 1 / 3 has a bug: say where
            self.get_logger().error(f"could not make the plan: {e!r}")
            self.plan = []
            return
        self.get_logger().info(f"plan ready: {len(self.plan)} stops")

    def on_rescued(self, msg):
        r = json.loads(msg.data)
        self.rescued += 1
        self.get_logger().info(f"rescued {r['kind']} survivor in {r['cell']}  ({self.rescued} so far)")

    def build_plan(self, info):
        """Photo -> survivors (YOUR Task 1) -> order (YOUR Task 3 plan_order) -> routes (YOUR plan_route)."""
        home, obstacles = info["home"], info["obstacles"]

        # 1. Where are the survivors?  Your Task 1 code, on the overhead photo.
        if "survivors_truth" in info:
            survivors = info["survivors_truth"]
            self.get_logger().warn("truth mode: using the survivors given by the simulator")
        else:
            find_survivors = load_function(self.get_parameter("task1_file").value, "find_survivors")
            image = cv2.imread(info["photo"])
            survivors = find_survivors(image)
            self.get_logger().info("find_survivors found: " + ", ".join(f"{s['cell']}({s['kind'][0]})" for s in survivors))

        # 2. In which order?  Your Task 3 code.  (Until you write it, the order is as found.)
        mission_file = self.get_parameter("mission_file").value
        try:
            order = load_function(mission_file, "plan_order")(survivors)
        except NotImplementedError:
            order = survivors
            self.get_logger().warn("plan_order (Task 3a) is not written yet: visiting in the order found")

        # 3. Which cells to fly through?  Your Task 3 code.  (Until you write it: a straight line.)
        try:
            plan_route = load_function(mission_file, "plan_route")
            plan_route("A1", "A2", [])                    # is it written?
        except NotImplementedError:
            plan_route = lambda a, b, obs: [a, b]
            self.get_logger().warn("plan_route (Task 3a) is not written yet: flying straight lines, "
                                   "which will hit buildings")

        stops, here = [], home
        for s in list(order) + [{"cell": home, "kind": "home"}]:
            route = plan_route(here, s["cell"], obstacles)
            for c in route[1:]:
                x, y = cell_to_xy(c)
                stops.append({"cell": c, "x": x, "y": y, "hold": 0.0})
            if s["kind"] != "home" and stops:
                stops[-1]["hold"] = 1.0                   # "hold" > 0 marks a survivor stop: wait for the rescue
            here = s["cell"]
        stops.pop()                                       # the last stop is the home pad: HOME state handles it
        return stops


def main():
    rclpy.init()
    node = None
    try:
        node = MissionNode()
        rclpy.spin(node)
    except NotImplementedError as e:
        print(f"\n  Not finished yet -> {e}\n")
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
