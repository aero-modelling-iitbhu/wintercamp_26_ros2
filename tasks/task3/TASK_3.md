# Task 3 (Bonus): The Rescue Run

**Aeromodelling Club, IIT BHU: Week 2: ROS 2**

> 🔴 **RECORD YOUR SCREEN: it is part of your submission.** Record your final run with **`--viewer`**, in one take.
> Start recording **before** you start the run. A submission without the recording is incomplete.

## The story
You found the survivors (Task 1) and your drone can hold its position (Task 2). Now fly the rescue: take off from the
home pad, reach **all 7 survivors**, the badly hurt ones first, without hitting a building, and come home before the
battery runs out.

![The rescue arena](arena.png)

| | Cells in this arena |
|---|---|
| Home pad | F7 |
| **Critical** survivors (red) | B4, F4, G1 |
| **Stable** survivors (yellow) | C9, E12, I6, J11 |
| **No-fly** cells (buildings and ruins) | B1, C4, C5, D8, E4, E6, G2, I12, L8 |

Columns are **A to L** from left to right, rows **1 to 12** from top to bottom. One cell is 1 m wide.
Do not type these cells into your code: your mission gets them from `api`, and mentors may try it on another arena.

## The rules
- A survivor is **rescued** when the drone hovers within **0.45 m** of them for **2 seconds**, moving slowly.
- Rescue **all critical** survivors **before any stable** one.
- **Never enter** a building or ruin cell. Hitting a building ends the flight.
- After the last survivor, fly back to the **home pad** and **land**.
- On level 5 the **battery is limited**.

## Where you write code
**Only one file: `tasks/task3/mission.py`.** It has three functions for you to complete:

| Function | What it must do | Needed from |
|---|---|---|
| `mission(api)` | the flight itself: take off, where to fly, land | stage 1 |
| `plan_route(start, goal, obstacles)` | a list of cells from `start` to `goal` that avoids buildings | stage 2 |
| `plan_order(survivors)` | the order in which to visit the survivors | stage 4 |

Do not change any other file. You do **not** write a controller and you do not type any PID gains.

## Your Task 2b gains are used automatically
First do at least one **TEST run in Task 2b** that takes off and does not crash. Its X, Y and Z gains are saved for you,
and `task3.py` prints which gains it is using. Better gains make this task much easier: if you tune 2b again, the new
gains are picked up the next time you run Task 3.

## Setup
If you did Task 2, get the latest version (if `git pull` complains about local changes, ask a mentor):

    cd ~/wintercamp_26_ros2
    git pull

If not, first follow the setup steps in the Task 2a sheet.

## How to run
In a new terminal:

    source ~/wintercamp_26_ros2/env.sh
    cd tasks/task3
    python3 task3.py --level 1              # check your mission
    python3 task3.py --level 1 --viewer     # the same, with the 3-D window

After each run, read the **checklist and the hints in the terminal** and open **`task3_path.png`**: your flight drawn on the arena,
with numbers for the order of rescue and a red X where you entered a no-fly cell.

Before you start, running it says `Not finished yet -> TODO: mission`.

## What `api` can do
| Command | What it does |
|---|---|
| `api.takeoff()` | climb from the pad to cruise height |
| `api.fly_to_cell("E4", speed=1.0, hold=0.0)` | fly to the centre of a cell; `hold` = seconds to hover there |
| `api.fly_to(x, y, speed=1.0, hold=0.0)` | the same, with a position in metres |
| `api.land()` | descend where you are and switch off |
| `api.home` | the home cell |
| `api.survivors` | a list like `[{"cell": "E4", "kind": "critical"}, ...]`, in mixed order |
| `api.obstacles` | the list of no-fly cells |
| `api.position()`, `api.cell()`, `api.battery_percent()`, `api.time()`, `api.log("text")` | information while flying |

`fly_to` and `fly_to_cell` return only when the drone has arrived. `speed` can be 0.2 to 2.0 m/s.

Helpers already imported in `mission.py`:

| Helper | Example |
|---|---|
| `cell_to_xy("E4")` | the centre of E4 in metres |
| `neighbours("E4")` | the cells above, below, left and right of E4 |
| `parse_cell`, `make_cell` | convert between `"E4"` and column and row numbers |

## The stages
Do them **in this order**. Run after every stage.

**Confident?** The levels are checked from the same flight, so you can write the whole mission first and test levels 1
to 4 at once. In a terminal:

    source ~/wintercamp_26_ros2/env.sh
    cd tasks/task3
    python3 task3.py --level 4

(Add `--viewer` to watch it in the 3-D window.) Levels 1 to 4 use a roomy battery. If a level is not ticked, fix the
first unticked one and run again. The stages below are for taking it one step at a time.

### Stage 1: fly to one survivor (level 1)
**Where:** inside `mission(api)`.

1. Keep `api.takeoff()`.
2. Take the first survivor from `api.survivors`.
3. Turn its cell into metres with `cell_to_xy`.
4. Fly there with `api.fly_to(x, y, hold=3.0)`.
5. **Delete the line `raise NotImplementedError("TODO: mission")`** at the end of the function.

**Done when:** the checklist shows `[x] level 1`.

### Stage 2: find a way around the buildings
**Where:** `plan_route(start, goal, obstacles)`.

If you fly in straight lines from one survivor to the next, you **will hit a building**. So build the route finder now.

It returns a list of neighbouring cells, **including `start` and `goal`**, with no obstacle in it. Use
**breadth-first search (BFS)**:

1. Keep a queue of cells still to explore, and a dictionary saying which cell you reached each cell from.
2. Begin with `start`.
3. Take the next cell from the queue. For each of its `neighbours`, if it is not an obstacle and you have not seen it,
   record where you came from and add it to the queue.
4. When you reach `goal`, follow the "came from" records back to `start`, and reverse the list.

**Test it by itself** before flying:

    python3 -c "from mission import plan_route; print(plan_route('F7', 'F4', ['F6', 'F5']))"

**Done when:** the printed list starts at F7, ends at F4, moves one cell at a time and avoids F6 and F5.

### Stage 3: rescue everyone and come home (levels 2 and 4)
**Where:** `mission(api)`.

1. Remember which cell you are in (you start at `api.home`).
2. For every survivor: get the route with `plan_route(here, their_cell, api.obstacles)` and fly through its cells one by
   one with `api.fly_to_cell`.
3. On the survivor's cell, hover long enough to rescue them (`hold=...`).
4. After the last one, follow a route back to `api.home` and call `api.land()`.

**Done when:** the checklist shows `[x] level 2` and no "NO-FLY cells entered" line. (Level 4 gets its tick after
stage 4, because it also needs the right order.)

**Your route is clear but the drone still hits a building?** Your gains let it drift while turning. Fly slower (try
`speed=0.5`), or go back and improve your Task 2b gains.

### Stage 4: critical survivors first (levels 3 and 4)
**Where:** `plan_order(survivors)`, then use it in `mission(api)`.

1. Return a list with **all critical survivors first**, then the stable ones.
2. In `mission(api)`, loop over `plan_order(api.survivors)` instead of `api.survivors`.

**Done when:** levels 3 and 4 are ticked.

### Stage 5: beat the battery (level 5)

    source ~/wintercamp_26_ros2/env.sh
    cd tasks/task3
    python3 task3.py --level 5

Now the battery is limited, and your working mission will probably run out. Make it cheaper. Ideas to explore:

- **Order:** within the critical group and within the stable group, which order gives the shortest trip? There are not
  many possibilities, so your program can try them all.
- **Route:** must the drone really visit every cell of the route? Where can it safely fly straight?
- **Speed:** flying costs battery for every second **and** more at high speed. Try several speeds.
- **Hovering:** do not hover longer than a rescue needs. How close to the survivor must you really be?
- **Gains:** a drone that overshoots flies further than it needs to.

Change one thing at a time and compare the `route`, `flight time` and `battery left` numbers.

**Done when:** `[x] level 5` is shown.

## If something goes wrong
| Message | Meaning |
|---|---|
| `No Task 2b gains found yet` | do a Task 2b TEST run first |
| `Not finished yet -> TODO: ...` | that function still has its `raise NotImplementedError` line |
| `crashed (hit a building)` | check `task3_path.png`; fix the route, or fly slower |
| `battery ran out` | on level 5, make the mission cheaper (stage 5) |
| `rescued` count too low | hover longer, or get closer to the survivor |
| the flight ends with "landed home: no" | fly back to `api.home` before `api.land()` |

## What to submit
1. `mission.py`
2. `result_3_<your name>.json` from the `results` folder
3. `saved_gains.json` from `tasks/task3` (if it is missing, send your `result_2b` file)
4. a screen recording of the run with `--viewer`

The result file keeps a record of **every run you make**, with what happened and the hints you were shown, and marks your
best run. Do not delete it between runs.
