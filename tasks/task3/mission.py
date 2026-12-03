"""
TASK 3 (BONUS) - RESCUE RUN                  Aeromodelling Club IIT BHU

You write the MISSION: make the drone find its way to every survivor and come home.
The drone flies with the PID controller and YOUR Task 2b x/y gains (saved when you reached bronze).
You never touch the controller here - you only decide WHERE to go and in WHAT ORDER.

The rules
  * Rescue a survivor by hovering within 0.45 m of them for 2 seconds (slower than 0.35 m/s).
  * Rescue ALL 3 CRITICAL (red) survivors BEFORE any STABLE (yellow) one.
  * Buildings and ruins are NO-FLY cells: never enter one.  (Hitting one crashes the drone.)
  * After the last survivor, fly back to the home pad and land on it.
  * Level 5 only: the battery is limited.  Flying costs battery - every second, and a bit more
    the faster you go.  Wasteful routes run out and the drone drops where it is.

What you can use  (api = the object passed to mission)
  api.home                    the home cell, e.g. "F7"
  api.survivors               list of {"cell": "E4", "kind": "critical" | "stable"}  (shuffled!)
  api.obstacles               list of no-fly cells
  api.takeoff()               climb from the pad to cruise height (1.5 m)
  api.fly_to_cell("E4", speed=1.0, hold=0.0)    fly to a cell centre; returns when arrived
  api.fly_to(x, y, speed=1.0, hold=0.0)         the same, in metres
  api.land()                  descend where you are and switch off
  api.position(), api.cell(), api.at_target(x, y), api.battery_percent(), api.time(), api.log("text")
  from rescue_core.grid import cell_to_xy, xy_to_cell, neighbours, parse_cell, make_cell

Grid: columns A..L (left to right), rows 1..12 (top to bottom).  Cells are 1 m wide.

LEVELS  (run:  python3 task3.py --level N)
  1  fly to ONE survivor and hover there
  2  rescue all 7 (any order), come home, land
  3  critical first, then stable
  4  never enter a building or ruin cell   (hint: you need a path that goes AROUND them)
  5  do it all within the battery limit    (hint: a shorter route and a good speed)

If something ends the flight (crash, empty battery) the run stops and tells you why.
After every run you get task3_path.png: your flight drawn on the arena.
"""
from rescue_core.grid import cell_to_xy, make_cell, neighbours, parse_cell, xy_to_cell


# ---------------------------------------------------------------------------
# LEVEL 3 - which survivor first?
# ---------------------------------------------------------------------------
def plan_order(survivors):
    """Return the survivors (list of dicts) in the order you want to visit them.

    TODO (level 3): all critical ones must come first.  Easiest: split the list into critical
    and stable.  Better: also order each group so the trip is short (nearest first?  or try
    every order - there are only 3! x 4! = 144 of them!).
    """
    raise NotImplementedError("TODO: plan_order")


# ---------------------------------------------------------------------------
# LEVEL 4 - going AROUND buildings
# ---------------------------------------------------------------------------
def plan_route(start, goal, obstacles):
    """Return a list of cells from `start` to `goal` (both included) that never uses an obstacle.

    TODO (level 4): breadth-first search (BFS).  Idea:
      * keep a queue of cells to explore and remember, for each cell, which cell you came from;
      * start with `start`; take a cell out; for each neighbour (use neighbours(cell)) that is
        not an obstacle and not seen yet, remember where it came from and put it in the queue;
      * stop when you reach `goal`, then walk back through "came from" to build the route.
    """
    raise NotImplementedError("TODO: plan_route")


# ---------------------------------------------------------------------------
# THE MISSION
# ---------------------------------------------------------------------------
def mission(api):
    api.takeoff()

    # TODO (level 1): fly to the first survivor and hover there for a few seconds.
    #   x, y = cell_to_xy(api.survivors[0]["cell"])
    #   api.fly_to(x, y, hold=3.0)
    #
    # TODO (level 2): visit every survivor in api.survivors, then fly back to api.home and land.
    #   for s in api.survivors: ...
    #
    # TODO (level 3): use plan_order(api.survivors) instead.
    #
    # TODO (level 4): between survivors, use plan_route(current_cell, next_cell, api.obstacles)
    #   and fly through its cells one by one (api.fly_to_cell).
    #
    # TODO (level 5): try a different speed=...  Which costs less battery in total?
    raise NotImplementedError("TODO: mission")
