#!/usr/bin/env python3
"""
TASK 3 (BONUS) - run your mission.            Aeromodelling Club IIT BHU

    python3 task3.py --level 1          # work up through the levels
    python3 task3.py --level 5          # battery limit
    python3 task3.py --level 2 --viewer # watch it live in the 3-D window

Your Task 2b gains are used AUTOMATICALLY: every TEST run in the tuner (task:=2b) that does not crash saves them
here as saved_gains.json.  (If that file is missing, the newest result_2b file is used.)

After each run: a checklist of what your mission achieved, task3_path.png (your flight drawn on
the arena) and - if the mission ran to its end - a RESULT FILE with your name in results/.
Send the result file, your mission.py and a screen recording to the mentors.
"""
import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))

from rescue_core.arena import CAMP_SEED, generate_layout
from rescue_core.feedback import feedback_mission
from rescue_core.gains import find_gains
from rescue_core.mission import (CAPACITY_LIMIT, CAPACITY_PRACTICE, level_report, run_mission,
                                 run_summary, save_path_png)
from rescue_core.results import ROOT, write_result
from rescue_core.taskrun import load_class, make_controller


def load_mission(path):
    spec = importlib.util.spec_from_file_location("student_mission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.mission


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=1, choices=(1, 2, 3, 4, 5))
    ap.add_argument("--gains", default=None, help="normally not needed: your Task 2b gains are found for you")
    ap.add_argument("--controller", default=os.path.join(HERE, "..", "task2", "pid_controller.py"))
    ap.add_argument("--mission", default=os.path.join(HERE, "mission.py"))
    ap.add_argument("--viewer", action="store_true")
    ap.add_argument("--seed", type=int, default=CAMP_SEED, help="mentors only: a different arena")
    args = ap.parse_args()

    gains, source = find_gains(args.gains)
    if gains is None:
        sys.exit("\n  No Task 2b gains found yet.\n"
                 "  Do a TEST run in the Task 2b tuner first - your gains are then picked up automatically.\n")
    cls = load_class(args.controller)
    controllers = {ax: make_controller(cls, gains[ax], 3) for ax in ("x", "y", "z") if ax in gains}
    layout = generate_layout(args.seed)
    limit = args.level == 5
    cap = CAPACITY_LIMIT if limit else CAPACITY_PRACTICE
    print(f"\nUsing your Task 2b gains from {os.path.relpath(source, ROOT)}:")
    for ax in controllers:
        print(f"  {ax}:  Kp {gains[ax]['kp']:.0f}   Ki {gains[ax]['ki']:.0f}   Kd {gains[ax]['kd']:.0f}")
    print(f"\nTask 3, level {args.level}   battery: {cap:.0f} units{' (LIMIT)' if limit else ' (practice)'}\n")
    try:
        mission_fn = load_mission(args.mission)
        api, m = run_mission(layout, mission_fn, controllers, capacity=cap, viewer=args.viewer)
    except NotImplementedError as e:
        sys.exit(f"\n  Not finished yet -> {e}\n")

    save_path_png(api, os.path.join(HERE, "task3_path.png"), f"Task 3 level {args.level}")
    print("\n  ---- what happened ----")
    print(f"  rescued {m['rescued_count']}/{m['survivors_total']}  (critical {m['critical_rescued']}/3)"
          f"   landed home: {'yes' if m['landed_home'] else 'no'}")
    print(f"  flight time {m['flight_time_s']} s   route {m['route_length_m']} m   battery left {m['battery_left_pct']}%")
    for v in m["order_violations"]:
        print("  - ORDER:", v)
    if m["nofly_cells_entered"]:
        print("  - NO-FLY cells entered:", ", ".join(m["nofly_cells_entered"]))
    if m["ended_early"]:
        print("  - the flight ended early:", m["ended_early"])
    print("\n  ---- levels ----")
    for lvl, text, ok in level_report(m, limit):
        print(f"  {'[x]' if ok else '[ ]'} level {lvl}: {text}")
    print("\n  ---- hints ----")
    for line in feedback_mission(m, args.level, api.survivors, api.path):
        print("  * " + line)
    print("\n  picture of your flight: task3_path.png")
    hints = feedback_mission(m, args.level, api.survivors, api.path)
    levels = level_report(m, limit)
    path = write_result("3", {"level": args.level, "arena_seed": args.seed, "gains": gains, "metrics": m,
                              "levels_met": {str(l): ok for l, _, ok in levels},
                              # the LAST run in detail (the history below has every run):
                              "events": [[round(t, 1), text] for t, text in api.events],
                              "nofly_entries": [[c, round(t, 1)] for c, t in api.nofly],
                              "hints": hints,
                              "path": [[round(v, 2) for v in row] for row in api.path[::25]]},
                        files={"mission.py": args.mission, "pid_controller.py": args.controller},
                        history_entry=run_summary(m, args.level, levels, hints, api.events))
    print(f"  RESULT FILE written: {path}  (it keeps the history of all your runs)")
    print("  Send it to the mentors with mission.py and a screen recording.")


if __name__ == "__main__":
    main()
