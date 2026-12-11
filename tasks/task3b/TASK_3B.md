# Task 3b (Bonus): The Live Rescue

**Aeromodelling Club, IIT BHU: Week 2: ROS 2**

> 🔴 **RECORD YOUR SCREEN: it is part of your submission.** Record your final run, with **all three terminals and the 3-D window** visible, in one take.
> Start recording **before** you start the run. A submission without the recording is incomplete.

## The story
Until now every task was a separate exercise. In Task 3b you put them together and fly a **real, live rescue**: the
drone finds the survivors in a photo (Task 1), flies with the gains you tuned (Task 2b), and follows a route around the
buildings (Task 3).

This task is **optional**. It is for students who enjoyed Task 2 and Task 3 and want to see how a robot's programs talk
to each other, as they do in real drones and robots.

The arena is not the Task 3 arena, so you cannot reuse its cell list: your code must read the photo.

New to ROS 2? Read [ROS2_BASICS.md](../ROS2_BASICS.md) first: it explains nodes, topics, publishers and subscribers.

## What you need first
| From | What | If you do not have it |
|---|---|---|
| Task 1 | a working `find_survivors` in `tasks/task1/task1.py` | pass `truth:=true` (see "If you are stuck") |
| Task 2b | one TEST run that took off and did not crash | do it first: your gains are found automatically |
| Task 3 | `plan_order` and `plan_route` in `tasks/task3/mission.py` (levels 1 to 4) | the node flies straight lines, which hit buildings |

## The big idea: three programs, three terminals

    terminal 1  sim_node          the world: drone, arena, judge        (given)
    terminal 2  controller_node   keeps the drone on target, with YOUR gains   (given)
    terminal 3  mission_node      decides where to fly                  (YOU WRITE THIS)

They talk through **topics**. A topic is a named channel. Programs **publish** messages to it, or **subscribe** to hear
them.

    sim_node ──/drone/state──►  mission_node      "I am at (x, y, z)"
    mission_node ──/mission/waypoint──► sim_node  "fly to (x, y, z)"
    sim_node ──/drone/state──►  controller_node ──/drone/rc_command──► sim_node

You write **only one file: `tasks/task3b/mission_node.py`**.

## Setup
    cd ~/wintercamp_26_ros2
    git pull
    cd ros_ws && source /opt/ros/humble/setup.bash && colcon build && cd ..

(The build is needed once: there is a new message type, `Waypoint`.)

## How to run
Open three terminals. In **each** of them:

    source ~/wintercamp_26_ros2/env.sh

Then, one in each:

    ros2 run rescue_sim sim_node --ros-args -p task:=3b -p viewer:=true     # 1
    ros2 run rescue_sim controller_node --ros-args -p task:=3b              # 2
    python3 tasks/task3b/mission_node.py                                    # 3

Start them in this order. Terminal 2 prints which Task 2b gains it is using. Terminal 1 starts the mission clock when
your node publishes its first waypoint, and prints every rescue. When the flight ends, terminal 1 prints a checklist and
writes your **result file** `result_3b_<your name>.json` and `task3b_path.png` in the folder where it was started.

Terminal 1 also prints **HINTS** while you fly (for example if a waypoint is inside a building, or the drone waits too long with
no new command) and a list of **mistakes with hints** when the flight ends. Read them first.

To fly again, press Ctrl+C in all three terminals and start them again.

## Where you write code
Open `mission_node.py`. Search for **TODO**. There are three blocks, and each has hints:

| Block | What you write |
|---|---|
| **TODO 1** (in `__init__`) | the publisher for waypoints and the subscription to `/drone/state` |
| **TODO 2** (`send_waypoint`) | build a `Waypoint` message and publish it |
| **TODO 3** (`on_state`) | the state machine: GO, HOVER, HOME |

Everything else is written for you: reading the photo with **your** `find_survivors`, ordering and routing with **your**
`plan_order` and `plan_route`, and the takeoff.

After each TODO, **delete the line** `raise NotImplementedError(...)`, then run again.

## The stages
Do them in order. After each one, run all three terminals.

### Stage 1: say hello to ROS (TODO 1)
Fill TODO 1. Terminal 3 should now start without an error, and the plan is printed:
`plan ready: 29 stops`. Open a **fourth** terminal and look around:

    ros2 topic list
    ros2 topic echo /drone/state
    ros2 topic echo /mission/info

### Stage 2: the first command (TODO 2)
Fill `send_waypoint`. The drone takes off (the takeoff state is already written). Check that your messages arrive:

    ros2 topic echo /mission/waypoint

### Stage 3: fly the route (TODO 3a and 3b)
The state machine decides what to do on every `/drone/state` message:

    IDLE ─► TAKEOFF ─► GO ─► HOVER ─► GO ─► ... ─► HOME ─► LAND
                       ▲___________|

- **GO:** are we close enough to the stop? Then start hovering.
- **HOVER:** is this stop finished? (Over a survivor: has the rescue been announced on `/mission/rescued`? On an ordinary stop: nothing to wait for.) Then fly to the next stop, or head home if there are none left.

**Done when:** terminal 1 prints `RESCUED ...` lines.

### Stage 4: come home and land (TODO 3c)
When the drone is near home, send a waypoint with **z = 0**. The simulator switches the drone off and reports.

**Done when:** the checklist shows level 2 and a result file is written.

### Stage 5: make it good
Levels 3 and 4 need the right order and no building hit, which come from your Task 3 code. For **level 5**, the battery
is limited. Restart the simulator with:

    ros2 run rescue_sim sim_node --ros-args -p task:=3b -p level:=5 -p viewer:=true

Things you can change in the SETTINGS at the top of `mission_node.py`: `SPEED`, `MAX_HOVER_S`, `TOL_STOP`, `TOL_RESCUE`.

## The levels
| Level | What it needs |
|---|---|
| 1 | reach at least one survivor |
| 2 | rescue all 7 and land on the home pad |
| 3 | ...and every critical survivor before any stable one |
| 4 | ...and never enter a building or ruin cell |
| 5 | ...and finish within the battery limit (`level:=5`) |

## If you are stuck
| Problem | What to try |
|---|---|
| Your Task 1 is not finished | add `--ros-args -p truth:=true` to terminal 3. The cells are given to you, and this is written in your result file. |
| `could not make the plan: NotImplementedError` | the Task 1 or Task 3 function it names is not finished |
| `No Task 2b gains found yet` (terminal 2) | do a TEST run in Task 2b first |
| the drone hits a building | check `task3b_path.png`. Fly slower, or fix `plan_route` |
| a survivor is visited but not rescued | the drone is still wobbling over them: raise `MAX_HOVER_S`, lower `SPEED`, or improve your 2b gains |
| terminal 3 says `TODO ...` and stops | you still have a `raise NotImplementedError` line to delete |
| nothing happens | `ros2 topic list`: are all three programs running, in the same kind of terminal (with `env.sh`)? |

## What to submit
1. `mission_node.py`
2. `result_3b_<your name>.json` from `~/wintercamp_26_ros2` (where terminal 1 was started)
3. `result_2b_<your name>.json` (or `saved_gains.json`)
4. a screen recording of the three terminals and the 3-D window

The result file keeps a record of **every run you make**, with what happened and the hints you were shown, and marks your
best run. Do not delete it between runs.
