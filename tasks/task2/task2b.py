#!/usr/bin/env python3
"""
TASK 2b - X, Y AND Z PID                   Aeromodelling Club IIT BHU

Now tune all three axes with the provided controller.  Each axis needs its OWN gains
(x and y do NOT behave like altitude).

STAGES
    stage 1:  tune X only         (Y and Z are held by the helper)
    stage 2:  tune X, Y and Z together (tilting costs lift and the sensor is noisy)
    stage 3:  two wind gusts while holding the point

PASS LEVELS (stage 3)
    BRONZE  hold all axes for 10 s within  X 0.25, Y 0.30, Z 0.15 m   
    SILVER  6 s after the first gust, back within  X 0.30, Y 0.35, Z 0.20 m
    GOLD    gusts never push more than  X 0.90, Y 0.80, Z 0.40 m, and 5 s after the second
            one it stays within  X 0.22, Y 0.27, Z 0.12 m

    python3 task2b.py --stage 1       # edit gains_2b.json between runs

A stage 3 run writes your RESULT FILE (with your name) in results/.  Record your screen
while you run it, and send both to the mentors.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))

from rescue_core.feedback import feedback_2b, run_summary_task2
from rescue_core.results import write_result
from rescue_core.runner import run_scenario
from rescue_core.scenarios import Task2bFull
from rescue_core.scoring import metrics_task2b
from rescue_core.taskrun import load_class, make_controller, save_plot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=int, default=1, choices=(1, 2, 3))
    ap.add_argument("--gains", default=os.path.join(HERE, "gains_2b.json"))
    ap.add_argument("--controller", default=os.path.join(HERE, "pid_controller.py"))
    args = ap.parse_args()

    g = json.load(open(args.gains))
    cls = load_class(args.controller)
    controllers = {}
    sc = Task2bFull(stage=args.stage)
    for ax in sc.student_axes:
        controllers[ax] = make_controller(cls, g[ax], 3)       # I and D are open in 2b
        c = controllers[ax]
        print(f"{ax}:  Kp={c.kp}  Ki={c.ki}  Kd={c.kd}")
    log = run_scenario(sc, controllers)
    m = metrics_task2b(log, sc)
    save_plot(log, os.path.join(HERE, "task2b_plot.png"), f"Task 2b - stage {args.stage}", ("x", "y", "z"))
    print()
    for line in feedback_2b(m):
        print("  ->", line)
    if args.stage == 3:                       # the graded run: two gusts
        path = write_result("2b", {"stage": 3, "gains": g, "metrics": m},
                            files={"pid_controller.py": args.controller},
                            history_entry=run_summary_task2("2b", m, g, feedback_2b(m)))
        print(f"  RESULT FILE written: {path}\n  Send it to the mentors together with your screen recording.")
    if args.stage == 3 and m.get("took_off") and not m.get("crashed"):
        json.dump(g, open(os.path.join(HERE, "..", "task3", "saved_gains.json"), "w"), indent=2)
        print("\n  Your gains were saved: Task 3 will use them automatically.")
    print("\n  plot saved: task2b_plot.png")


if __name__ == "__main__":
    main()
