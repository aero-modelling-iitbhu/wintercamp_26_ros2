#!/usr/bin/env python3
"""
TASK 2a - ALTITUDE PID                  Aeromodelling Club IIT BHU

Tune the throttle (height) controller.  The drone must take off to a fixed 1.5 m, hold it,
and then cope with a package being dropped on it - while its
battery slowly weakens, its motors respond with a small delay and its height sensor
is a little noisy.

STAGES  (unlock one gain at a time - see what each term does!)
    stage 1:  P only            python3 task2a.py --stage 1
    stage 2:  P + D             python3 task2a.py --stage 2
    stage 3:  P + I + D         python3 task2a.py --stage 3

Edit the numbers in gains_2a.json, run, read the feedback, look at task2a_plot.png.
The plot (task2a_plot.png) shows the height against the target.

Before each run, say out loud what you EXPECT to happen, then compare.
A stage 3 run that finishes writes your RESULT FILE (with your name) in results/.
Record your screen while you run it, and send both to the mentors.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))

from rescue_core.feedback import feedback_2a, run_summary_task2
from rescue_core.scenarios import Task2aAltitude
from rescue_core.scoring import metrics_task2a
from rescue_core.results import student_name, write_result, file_sha256
from rescue_core.runner import run_scenario
from rescue_core.taskrun import load_class, make_controller, save_plot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=int, default=1, choices=(1, 2, 3))
    ap.add_argument("--gains", default=os.path.join(HERE, "gains_2a.json"))
    ap.add_argument("--controller", default=os.path.join(HERE, "pid_controller.py"))
    args = ap.parse_args()

    gains = json.load(open(args.gains))["z"]
    ctrl = make_controller(load_class(args.controller), gains, args.stage)
    print(f"stage {args.stage}:  Kp={ctrl.kp}  Ki={ctrl.ki}  Kd={ctrl.kd}")
    sc = Task2aAltitude()
    log = run_scenario(sc, {"z": ctrl})
    m = metrics_task2a(log, sc)
    save_plot(log, os.path.join(HERE, "task2a_plot.png"), f"Task 2a - stage {args.stage}", ("z",))
    print(f"\n  overshoot {m['overshoot_pct']:.0f}%   settle {m['settle_time_step']:.1f}s   "
          f"steady error {m['steady_error']*100:.1f} cm   payload recovery {m['payload_recovery']:.1f}s")
    print()
    for line in feedback_2a(m, args.stage):
        print("  ->", line)
    print("\n  plot saved: task2a_plot.png")
    if args.stage == 3:                       # the graded run: all three terms open
        hints = feedback_2a(m, args.stage)
        path = write_result("2a", {"stage": args.stage, "gains": {"z": gains}, "metrics": m},
                            files={"pid_controller.py": args.controller},
                            history_entry=run_summary_task2("2a", m, {"z": gains}, hints))
        print(f"  RESULT FILE written: {path}\n  Send it to the mentors together with your screen recording.")
    else:
        print("  (Only a stage 3 run writes a result file.)")


if __name__ == "__main__":
    main()
