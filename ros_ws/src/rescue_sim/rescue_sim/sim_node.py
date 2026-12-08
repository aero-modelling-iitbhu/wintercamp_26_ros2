#!/usr/bin/env python3
"""sim_node - runs the MuJoCo drone scenario in real time and publishes its state.

Topics:  publishes  /drone/state (rescue_msgs/DroneState)   50 Hz
         subscribes /drone/rc_command (rescue_msgs/RCCommand)  <- the student controller
                    /sim/event (std_msgs/String): "reset" | "payload"
                    /sim/event (std_msgs/String): "practice" | "test" | "start" | "reset" | "payload"
Modes:  "practice" (default): fixed target, no surprises, no result file.   "test": the scripted run.
Task 3b ("mission" mode): the simulator also judges the rescue mission.  Extra topics:
         subscribes /mission/waypoint (rescue_msgs/Waypoint)  <- the student's mission_node
         publishes  /mission/info (String, JSON, 1 Hz): home cell, no-fly cells, overhead photo file, battery
                    /mission/rescued (String, JSON): one message per rescued survivor
         Parameters for 3b: level (1-5, 5 = battery limit), seed (0 = the camp's Task 3b arena),
                            hazy (bool, mentors: the hazy photo)
Parameters: task  ("2a" | "2b" | "3b"),  viewer (bool),  results_dir (str),
            autostart (bool, default false: the run waits for the tuner's Start button)
"""
import json
import math
import os
import sys
import tempfile
import threading
import time

import mujoco
import numpy as np
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from rescue_msgs.msg import DroneState, PIDGains, RCCommand, Waypoint
from rescue_core.feedback import feedback_2a, feedback_2b, feedback_mission, practice_hint, run_summary_task2
from rescue_core.runner import DT, Session
from rescue_core.scenarios import Practice, Task2aAltitude, Task2bFull
from rescue_core.live_mission import ARENA_3B_SEED, MissionScenario
from rescue_core.mission import level_report, mission_metrics, run_summary
from rescue_core.results import ROOT, student_name, write_result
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
        self.declare_parameter("level", 1)                    # 3b only: 5 = limited battery
        self.declare_parameter("seed", 0)                     # 3b only: 0 = the camp's Task 3b arena
        self.declare_parameter("hazy", False)                 # 3b only: mentors, the hazy photo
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
        self.mission = self.task == "3b"
        if self.mission:
            self.mode = "mission"
            self.started = False                              # the run begins with the first waypoint
            self.create_subscription(Waypoint, "/mission/waypoint", self.on_waypoint, 10)
            self.pub_rescued = self.create_publisher(String, "/mission/rescued", 10)
            self.pub_mission = self.create_publisher(String, "/mission/info", 10)
            self.create_timer(1.0, self.publish_info)
            self.create_timer(1.0, self.mission_watch)
            self._hinted, self._idle_s, self._watch_bucket = set(), 0, -1
        self._new_session()
        if self.started:
            self._count_run()
        if self.get_parameter("viewer").value:
            self._open_viewer()
        self.timer = self.create_timer(DT, self.tick)
        self.get_logger().info(f"sim_node ready: task {self.task}, run lasts {self.ses.scenario.duration:.0f} s")

    # ------------------------------------------------------------------ setup
    def _new_session(self):
        if self.mission:
            self._new_mission()
        else:
            self.ses = Session(Practice(self.task) if self.mode == "practice" else make_scenario(self.task))
        self.done = False
        self.package = False
        self.hint_from = 0.0                                  # practice hints: time of the last gain change
        self.hint_given = False
        self.end_state = None
        self.latest = {"x": 0.0, "y": 0.0, "z": 0.0}
        if not self.mission:
            self.get_logger().info(f"{self.mode} run started" if self.started else
                                   "waiting: press 'Practice' or 'Test run' in the tuner")

    def _new_mission(self):
        name = self.get_parameter("student_name").value or student_name(ask=False)
        seed = int(self.get_parameter("seed").value) or ARENA_3B_SEED
        self.mission_name = name
        sc = MissionScenario(seed, level=int(self.get_parameter("level").value))
        self.ses = Session(sc, sc.layout)
        sc.bind(self.ses)
        self.judge = sc
        from rescue_core.render import render_arena
        self.photo = os.path.join(tempfile.gettempdir(), f"rescue_3b_photo_{seed}.png")
        render_arena(sc.layout, hidden=bool(self.get_parameter("hazy").value)).save(self.photo)
        self.get_logger().info(f"Task 3b: arena {seed}, level {sc.level}, battery {sc.capacity:.0f} units. "
                               f"Waiting for your mission_node's first waypoint.")

    def publish_info(self):
        if not self.mission or not hasattr(self, "judge"):
            return
        j = self.judge
        info = {"home": j.home, "obstacles": j.obstacles, "photo": self.photo,
                "capacity": j.capacity, "level": j.level}
        if j.truth_used:
            info["survivors_truth"] = j.survivors
        self.pub_mission.publish(String(data=json.dumps(info)))

    def on_waypoint(self, w):
        if self.done:
            return
        if not self.started:
            self.started = True
            self.get_logger().info("first waypoint received: the mission clock is running")
        j = self.judge
        j.set_waypoint(w.x, w.y, w.z, w.speed)
        j.last_wp_t = self.ses.t
        self._watch_bucket = -1
        self._check_waypoint(w)

    def _check_waypoint(self, w):
        """Live hints about the waypoint itself (each is said once)."""
        from rescue_core.grid import xy_to_cell
        j = self.judge
        cell = xy_to_cell(w.x, w.y)
        if cell is None:
            self._hint_once("outside", f"HINT: waypoint ({w.x:.1f}, {w.y:.1f}) is outside the arena. "
                            "Cells are converted with cell_to_xy: did you mix up x and y?")
        elif cell in j.obstacles:
            self._hint_once("obst" + cell, f"HINT: you sent a waypoint INSIDE the no-fly cell {cell} (a building or ruin). "
                            "Your route must go around it: check plan_route and the list of stops.")
        if not 0.2 <= w.speed <= 2.0:
            self._hint_once("speed", f"HINT: speed {w.speed:.2f} m/s is outside 0.2 to 2.0, so it was clamped to that range.")
        if w.z > 3.0:
            self._hint_once("zhigh", f"HINT: height {w.z:.1f} m is above the 3 m limit and was clamped.")
        if w.z < 0.3 and j.survivors and len(j.rescued) < len(j.survivors):
            self._hint_once("earlyland", "HINT: you asked the drone to land (z = 0) before every survivor was rescued. "
                            "Land only after the last one, at the home pad.")

    def _hint_once(self, key, text):
        if key not in self._hinted:
            self._hinted.add(key)
            self.say(text)

    def mission_watch(self):
        """Live hints (terminal 1) when the mission seems stuck.  Called once per second."""
        j = self.judge
        if self.done:
            return
        if not self.started:
            self._idle_s += 1
            if self._idle_s in (15, 45) or (self._idle_s > 45 and self._idle_s % 60 == 0):
                self.say("HINT: no waypoint has arrived yet. Is mission_node running in terminal 3? In another terminal "
                         "try:  ros2 topic list   and   ros2 topic echo /mission/waypoint")
            return
        if j.landed:
            return
        quiet = self.ses.t - j.last_wp_t
        px, py, _ = j.sim.true_state()[0]
        near = math.hypot(px - j.wp[0], py - j.wp[1]) < 0.5
        bucket = int((quiet - 25.0) // 30) if quiet >= 25.0 else -1       # one hint per 30 s of silence
        if bucket < 0 or bucket == self._watch_bucket:
            return
        self._watch_bucket = bucket
        if near:
            self.say(f"HINT: the drone has been waiting for {quiet:.0f} s with no new waypoint. Is your state machine "
                     "stuck (a condition that is never true, in GO or HOVER)? Compare with: "
                     "ros2 topic echo /drone/state")
        else:
            self.say("HINT: the drone has not reached your last waypoint after 25 s. Is it too far for the speed, or "
                     "is the drone swinging? Lower the speed or improve your 2b gains.")

    def _open_viewer(self):
        """Open the 3-D window in the background.  Opening it can hang on some machines, and that must
        never stop the simulator.  The window has its own copy of the scene, so Restart does not reopen it."""
        self._vmodel = self.ses.sim.model
        self._vdata = mujoco.MjData(self._vmodel)
        self._visuals = DroneVisuals(self._vmodel)                  # spinning rotors, the package
        hx, hy = self.ses.state["home_xy"]
        # a fixed camera close enough to see the drone; 2b needs a wider view for the sideways flight
        look, dist = ((hx, hy, 1.15), 3.2) if self.task == "2a" else ((hx - 0.5, hy - 0.5, 1.3), 5.2)
        if self.mission:
            look, dist = (0.0, 0.0, 0.3), 13.0               # the whole arena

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
        elif msg.data == "truth" and self.mission:
            self.judge.truth_used = True
            self.say("truth mode: the survivors' cells are now in /mission/info (this is written in your result file)")
        elif msg.data in ("practice", "test", "reset") and self.mission:
            return                                            # tuner buttons do not apply to the mission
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
        if self.mission and hasattr(self, "judge") and self.started:
            j = self.judge
            t = j.t_end if j.t_end is not None else self.ses.t              # the clock is jumped to the end when done
            j.event_log.append((round(t, 1), text))                         # goes into the result file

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
        if self.mission and self.started and self.judge.done and not ses.finished:
            ses.k = int(ses.scenario.duration / DT)              # the mission is over: stop the clock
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
        if self.mission:
            s.battery = float(max(0.0, 100.0 * m.battery / self.judge.capacity))
        s.active_x, s.active_y, s.active_z = "x" in active, "y" in active, "z" in active
        s.status = "flying"
        self.pub.publish(s)
        ses.step(self.latest)
        if self.mission:
            self._report_events()
        if self.mode == "practice":
            self.practice_hints()
        self._show()

    def _report_events(self):
        j = self.judge
        for text in j.new_events:
            if text.startswith("RESCUED"):
                r = j.rescue_log[-1]
                self.say(f"{text}   ({len(j.rescued)}/{len(j.survivors)}, battery {j.battery_percent():.0f}%)")
                self.pub_rescued.publish(String(data=json.dumps(r)))
            elif text not in ("landed", "touchdown"):
                self.say(text)
        j.new_events.clear()

    def _finish_mission(self):
        j, ses = self.judge, self.ses
        if ses.sim.crashed and not j.over:
            j.over = f"crashed ({ses.sim.crash_reason})"
            self.say(f"MISSION OVER: {j.over}")
        self._report_events()
        m = mission_metrics(j)
        limit = j.level == 5
        levels = level_report(m, limit)
        self.say(f"rescued {m['rescued_count']}/{m['survivors_total']} (critical {m['critical_rescued']}/3)  "
                 f"landed home: {'yes' if m['landed_home'] else 'no'}  battery left {m['battery_left_pct']}%")
        for v in m["order_violations"]:
            self.say("- ORDER: " + v)
        if m["nofly_cells_entered"]:
            self.say("- NO-FLY cells entered: " + ", ".join(m["nofly_cells_entered"]))
        for lvl, text, ok in levels:
            self.say(f"{'[x]' if ok else '[ ]'} level {lvl}: {text}")
        for line in feedback_mission(m, j.level, j.survivors, j.path, "task3b_path.png"):
            self.say("HINT: " + line)
        from rescue_core.gains import find_gains
        gains, src = find_gains()
        res = {"level": j.level, "arena_seed": j.seed, "gains": gains, "metrics": m, "truth_used": j.truth_used,
               "levels_met": {str(l): ok for l, _, ok in levels},
               "events": [list(e) for e in j.event_log],           # everything terminal 1 said, with the time
               "nofly_entries": [[c, round(t, 1)] for c, t in j.nofly],
               "hints": feedback_mission(m, j.level, j.survivors, j.path, "task3b_path.png"),
               "path": [[round(v, 2) for v in row] for row in j.path[::25]]}
        files = {}
        node_file = os.path.join(ROOT, "tasks", "task3b", "mission_node.py")
        if os.path.exists(node_file):
            files["mission_node.py"] = node_file
        hints = res["hints"]
        path = write_result("3b", res, name=self.mission_name or None, files=files,
                            out_dir=self.results_dir or None,
                            history_entry=run_summary(m, j.level, levels, hints, j.event_log))
        self.get_logger().info(f"RESULT FILE written: {path}  (it keeps the history of all your runs; send it with "
                               "mission_node.py and your screen recording)")
        try:
            from rescue_core.mission import save_path_png
            save_path_png(_PathView(j), os.path.join(self.results_dir or os.getcwd(), "task3b_path.png"), "Task 3b")
            self.get_logger().info("picture of your flight: task3b_path.png")
        except Exception as e:
            self.get_logger().warn(f"could not draw task3b_path.png ({e})")
        self._set_end_state("crashed" if ses.sim.crashed else "finished")

    def _finish(self):
        self.done = True
        if self.mission:
            self._finish_mission()
            return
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
                            files=files, out_dir=self.results_dir or None,
                            history_entry=run_summary_task2(name_task, m, res["gains"], msgs, res["tuning"]))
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


class _PathView:
    """What `save_path_png` needs from a mission (it was written for the headless MissionAPI)."""
    def __init__(self, j):
        self.layout, self.path, self.rescue_log, self.nofly = j.layout, j.path, j.rescue_log, j.nofly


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
