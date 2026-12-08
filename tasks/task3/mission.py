"""
TASK 3 (BONUS) - RESCUE RUN                  Aeromodelling Club IIT BHU

THE PROBLEM IN ONE LINE
    Tell the drone WHERE to fly and in WHAT ORDER, so that it rescues all survivors and comes home.
    The flying itself is done for you, using the controller and your own Task 2b gains
    (they are picked up automatically).  You never write a controller here.

THE RULES
    * Rescue = hover within 0.45 m of a survivor for 2 seconds, moving slowly (under 0.35 m/s).
    * ALL critical (red) survivors BEFORE any stable (yellow) one.
    * Never enter a building or ruin cell.
    * Finish by flying home and landing.
    * Level 5 only: limited battery.

WHAT YOU WRITE (in this order; see TASK_3.md)
    stage 1   mission()      fly to one survivor
    stage 2   plan_route()   find a way around buildings
    stage 3   mission()      rescue everyone and come home
    stage 4   plan_order()   critical survivors first
    stage 5   anything       fit within the battery

RUN
    source ~/wintercamp_26_ros2/env.sh ; cd tasks/task3
    python3 task3.py --level 1            (add --viewer to watch; open task3_path.png afterwards)

USING AI?  You may ask it to explain things.  Ask about ONE stage at a time, try the idea on paper first, and
make sure you understand every line before you move on.
"""
from rescue_core.grid import cell_to_xy, make_cell, neighbours, parse_cell, xy_to_cell

# ===========================================================================
# BACKGROUND: the things you work with
# ===========================================================================
# A CELL is text such as "E4": column letter (A..L, left to right) + row number (1..12, top to bottom).
#
#     cell_to_xy("E4")    -> (x, y): the centre of the cell in metres.  The drone flies in metres.
#     neighbours("E4")    -> ['E3', 'E5', 'D4', 'F4']: the cells that share a side with E4
#
# A SURVIVOR is a dictionary:        s = {"cell": "E4", "kind": "critical"}
#     s["cell"] gives "E4"           s["kind"] gives "critical" or "stable"
#
# The object `api` is your remote control:
#     api.takeoff()                                    leave the ground
#     api.fly_to(x, y, speed=1.0, hold=0.0)            fly to a point (metres); hold = seconds to hover there
#     api.fly_to_cell("E4", speed=1.0, hold=0.0)       the same, but you give a cell
#     api.land()                                       come down and switch off
#     api.home          the home cell                  api.survivors   list of survivor dictionaries
#     api.obstacles     list of no-fly cells           api.log("text") print a message with the time
#     api.battery_percent()    api.time()    api.cell()    api.position()
# Each fly command finishes ONLY WHEN THE DRONE HAS ARRIVED, so your lines run one after another.

# ---------------------------------------------------------------------------
# THE PRACTICE ARENA (the one in arena.png), written out so you can TEST plan_order and plan_route on your
# own, without flying.  Example:
#       python3 -c "from mission import *; print(plan_order(PRACTICE_SURVIVORS))"
#       python3 -c "from mission import *; print(plan_route(PRACTICE_HOME, 'B4', PRACTICE_OBSTACLES))"
#
# DO NOT use these three names inside mission(api)!  The mission must read api.survivors, api.home and
# api.obstacles: mentors will run your mission on a different arena, and hard-coded cells would fail there.
# ---------------------------------------------------------------------------
PRACTICE_HOME = "F7"
PRACTICE_SURVIVORS = [
    {"cell": "C9", "kind": "stable"},
    {"cell": "B4", "kind": "critical"},
    {"cell": "J11", "kind": "stable"},
    {"cell": "G1", "kind": "critical"},
    {"cell": "I6", "kind": "stable"},
    {"cell": "F4", "kind": "critical"},
    {"cell": "E12", "kind": "stable"},
]
PRACTICE_OBSTACLES = ["B1", "C4", "C5", "D8", "E4", "E6", "G2", "I12", "L8"]


# ===========================================================================
# STAGE 4 (levels 3 and 4) - in which order?
# ===========================================================================
def plan_order(survivors):
    """Put the survivors in the order you want to visit them.

    Receives : survivors, a list such as
                   [{"cell": "C9", "kind": "stable"}, {"cell": "F4", "kind": "critical"}, ...]
    Returns  : a list with the same dictionaries, all "critical" ones first

    FIRST VERSION (enough for level 3):
        make two empty lists, look at every survivor, put it into the right list by its "kind",
        and return the two lists joined together.

    BETTER VERSION (helps with level 5):
        the order INSIDE each group changes how far you fly.
          - How would you measure the distance between two cells?  (cell_to_xy and Pythagoras)
          - Idea A, "nearest first": from where you are, always go to the closest one left.
          - Idea B, "try them all": itertools.permutations lists every possible order.
            How many orders are there for 3 survivors?  For 4?
        You may give this function more inputs (for example the home cell) if you need them.

    TEST IT without flying:
        python3 -c "from mission import plan_order; print(plan_order([{'cell':'C9','kind':'stable'},{'cell':'F4','kind':'critical'}]))"
    """
    # TODO: write your code here, then delete the "raise" line
    raise NotImplementedError("TODO: plan_order")


# ===========================================================================
# STAGE 2 - how to get there without hitting anything
# ===========================================================================
def plan_route(start, goal, obstacles):
    """Find a way from one cell to another that avoids all obstacle cells.

    Receives : start      a cell, e.g. "F7"
               goal       a cell, e.g. "F4"
               obstacles  a list of cells you must not use
    Returns  : a list of cells, from start to goal (BOTH included), each one a neighbour of the one before
               e.g. ["F7", "E7", "E6", "E5", "E4", "F4"]

    THE IDEA: breadth-first search (BFS)
        Imagine water spreading from the start, one cell at a time, flowing around the buildings.
        When it reaches the goal, you follow it backwards to see which way it came.

    WHAT YOU NEED TO REMEMBER WHILE SEARCHING
        a QUEUE       cells reached but not yet explored (first in, first out: a list or collections.deque)
        CAME_FROM     a dictionary: came_from[cell] = the cell you were in when you first reached it
                      (it also tells you which cells you have already seen)

    THE STEPS
        1. the queue holds only the start; came_from says the start came from nowhere (None)
        2. while the queue is not empty:
              take the OLDEST cell out of the queue
              for each of its neighbours:
                  if it is not an obstacle AND not yet in came_from:
                      remember where it came from, and add it to the queue
        3. build the route backwards: begin at goal, keep asking came_from, until you reach start
        4. that list is back to front: reverse it and return it

    THINK: why does this give a SHORTEST route?  What should happen if the goal cannot be reached?
    DRAW IT: try a 3 x 3 grid on paper with one blocked cell before you write any code.

    TEST IT without flying:
        python3 -c "from mission import plan_route; print(plan_route('F7', 'F4', ['F6', 'F5']))"
    """
    # TODO: write your code here, then delete the "raise" line
    raise NotImplementedError("TODO: plan_route")


# ===========================================================================
# STAGES 1, 3, 4, 5 - the mission itself
# ===========================================================================
def mission(api):
    """The whole flight, written as a list of instructions to the drone."""
    api.takeoff()

    # ----- STAGE 1 (level 1): visit ONE survivor -------------------------------
    #   a) pick the first survivor from api.survivors      (lists start at index 0)
    #   b) turn its cell into metres with cell_to_xy
    #   c) fly there and hover a few seconds   (which argument of fly_to does the hovering?)
    #   WHY must it hover?  Read the rescue rule at the top.

    # ----- STAGE 3 (levels 2 and 4): everyone, safely, and home ----------------
    #   replace your stage 1 code with:
    #       here = the home cell
    #       for each survivor:
    #           route = plan_route(here, <their cell>, <the obstacles>)
    #           fly through the cells of the route one after another
    #           hover at the last one long enough to rescue them
    #           update "here"        (what happens if you forget this?)
    #       plan a route back home, fly it, and land

    # ----- STAGE 4 (levels 3 and 4): critical first ----------------------------
    #   change ONE thing: which list does your "for each survivor" loop go through?

    # ----- STAGE 5 (level 5): the battery ---------------------------------------
    #   battery is used every second, and more when flying fast.  Experiment:
    #       - speed=...  : print api.battery_percent() and compare a few values
    #       - must you stop at every cell of a route, or can you safely skip some?
    #       - how long do you really need to hover?
    #   Change one thing at a time and write down what happened.

    # Delete this line as soon as you have written stage 1:
    raise NotImplementedError("TODO: mission")
