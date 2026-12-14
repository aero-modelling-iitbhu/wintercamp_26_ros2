# Task 2b: Hold Your Position (X, Y and Z PID)

**Aeromodelling Club, IIT BHU: Week 2: ROS 2**

> 🔴 **RECORD YOUR SCREEN: it is part of your submission.** Record your **TEST run**, with the terminals and all slider values visible, in one take.
> Start recording **before** you start the run. A submission without the recording is incomplete.

## The story
Your rescue drone must take off, fly to a fixed point at **2 m** height and **hold it** while a side breeze pushes on it
and two strong **wind gusts** hit it. Now you control all three directions: **X**, **Y** and **Z** (height).

## The two wind gusts
During the **test run** the wind hits your drone **twice**:

| Gust | When (after take-off) | Pushes towards | Lasts |
|---|---|---|---|
| **Gust 1** | about 40 s | +X and -Y | 4 s |
| **Gust 2** | about 62 s | -X and +Y (roughly the opposite way) | 4 s |

On the graph the X and Y lines jump away from zero and come back. When a gust stops you may see a smaller jump the
other way, because the I term was still pushing against the wind. Practice mode has **no gusts**: only the steady
breeze.

## What you will learn
By the end you should be able to explain, in your own words:
1. why each axis needs its **own** P, I and D gains,
2. what an **error graph** tells you,
3. why a steady breeze leaves an offset that only **I** removes,
4. how a good controller recovers from a sudden gust,
5. how the axes affect each other (tilting to move sideways costs some lift).

## Your job: tune, not code
The controller and all other code are **provided and working**. You do not edit any file. You move the sliders
(Kp, Ki, Kd for X, for Y and for Z) until the drone holds its position well, and you explain why your choices work.

## Setup
If you did Task 2a, you are already set up; just get the latest version:

    cd ~/wintercamp_26_ros2
    git pull
    cd ros_ws && source /opt/ros/humble/setup.bash && colcon build && cd ..

If not (you need **Ubuntu 22.04** with **ROS 2 Humble** installed):

    sudo apt update
    sudo apt install -y git
    cd ~
    git clone https://github.com/aero-modelling-iitbhu/wintercamp_26_ros2.git
    cd wintercamp_26_ros2
    bash setup.sh
    python3 set_name.py            # type your full name: it goes into your result file

## Step 1: start the simulator
Close any programs from Task 2a first. Open **three terminals**. In each one first run:

    source ~/wintercamp_26_ros2/env.sh

Then one command per terminal:

    ros2 run rescue_sim sim_node --ros-args -p task:=2b -p viewer:=true     # 1: simulator and 3-D window
    ros2 run rescue_sim controller_node --ros-args -p task:=2b              # 2: the PID controller
    ros2 run rescue_sim tuner --ros-args -p task:=2b                        # 3: sliders and graph

Closing the 3-D window or the tuner window ends all three programs.

## Reading the graph
The graph shows **error = target - position** against time, with one line each for X, Y and Z.

| What you see | Meaning |
|---|---|
| a line on the dashed **zero** line | that axis is exactly on target |
| a line above or below zero and staying there | a steady offset |
| a line crossing zero again and again | that axis is swinging |
| the dotted lines | the bronze limit of each axis, in the same colour as its line |

The line is drawn from left to right and the whole flight stays visible until you start a new one. When the line reaches
the right edge, the time axis gets wider.

For Z, a **positive** error means the drone is **below** the target.

## Step 2: practise and tune
Press **Practice (fixed target)**. The drone starts on the ground. **Restart** begins the flight again.
Practice mode removes the delay and battery drain so you can see each term clearly. The weak motors and the side
breeze are still there. No result file is written.

**The test drone is a little harder to fly than the practice drone:** it has motor delay, sensor delay and battery
drain, and the two gusts.

**The helper:** in practice, any axis whose **Kp is 0** is flown by a helper, and the tuner says
`helper is holding: ...`. As soon as you raise Kp on that axis, it is yours. So you can tune one axis at a time.

Tune in this order: **Z first, then X, then Y.** For each axis go **Kp, then Kd, then Ki.**

**Kp (the spring)**
1. Start small and raise it in steps until the drone moves firmly towards the target and swings around it.
2. Too small: it is lazy and stays far away. Too large: it swings wildly.

**Kd (the brake)**
1. Keep Kp and raise Kd in steps until the swinging dies out quickly.
2. Too small: it keeps bouncing. Too large: it creeps and feels sluggish.
3. Kd will **not** remove a steady offset. That is expected.

**Ki (the memory)**
1. Keep Kp and Kd and raise Ki in small steps.
2. Ki must be **high enough that the drone comes back to the target by itself**: after flying there, and again after
   a gust, without you touching any slider.
3. Too large: it overshoots and wobbles slowly. Lower Ki a little, or add some Kd.

Your Task 2a gains are a good starting point for **Z**. X and Y behave differently, so do not just copy them.
Write down all nine numbers: the sliders start at zero each time you restart the tuner.

### Quick fixes
| If you see | Try (on that axis) |
|---|---|
| The drone does not climb | more Z Kp, then Z Ki |
| One line keeps crossing zero | more Kd, or less Kp |
| One line stays beside zero | more Ki |
| Slow wobble after adding Ki | less Ki, or more Kd |
| A gust pushes it very far | more Kp and Kd |

## Step 3: the test run
Set all nine sliders, start your screen recording, press **TEST run**, and **do not touch the sliders** until it
finishes. In the test **all three axes are yours** (no helper after the climb on X and Y, none at all on Z), and the
motor delay, sensor delay and battery drain are back. The test lasts **90 seconds**:

1. take-off (X and Y are helped only until the drone is up),
2. fly to the point and **hold** it,
3. **gust 1** about 40 s after take-off,
4. **gust 2** about 62 s after take-off.

When it ends, a result file `result_2b_<your name>.json` is written in the project folder,
`~/wintercamp_26_ros2` (**not** in `results/`).

## Hints: watch the first terminal
**You get your hints in terminal 1** (the one running `sim_node`). When a **test run** finishes, it prints lines starting
with `->` that tell you which level you reached, which axis is still off, and what to try.
It also tells you where your result file was saved.

**During practice** you also get hints there: leave the sliders still for about 10 seconds and lines starting with
`hint` describe what each axis is doing. They ask you a question; finding the answer is your job.

After each test run: read the hints, change **one** slider, and run again.

## Levels to reach
Every axis has **its own limits**, and a level counts only when **all three** axes meet theirs.

| Level | You must | X | Y | Z |
|---|---|---|---|---|
| **Bronze** | stay this close, all axes together, for 10 s in a row during the hold, and finish without crashing | 0.25 m | 0.30 m | 0.15 m |
| **Silver** | bronze, and be back this close within 6 s after gust 1 | 0.30 m | 0.35 m | 0.20 m |
| **Gold** (push) | silver, and never be pushed further than this by either gust | 0.90 m | 0.80 m | 0.40 m |
| **Gold** (settle) | ... and stay this close again from 5 s after gust 2 | 0.22 m | 0.27 m | 0.12 m |

**Your gains go to Task 3 automatically:** every test run that does not crash saves them. Better gains make the bonus
mission easier to fly.

## How you are scored
Your marks depend on **how close your gains are (all nine count) to the required values**. The mentors know the gains that fly this drone
best; you have to find them.

**Tuning time does not change your marks.** It is used only as a **tie-breaker**: if two students have the same score,
the one who tuned in less time is ranked higher. The clock starts when you first press **Practice** and runs while the
simulator is open, until you press **TEST run** for the result you submit.

So tune with a plan: change one slider at a time and read the hints. Your result file records your tuning time and the
number of practice and test runs. It also keeps a record of every test run (the gains you tried and what happened) and marks your best one, so do not delete it.

## What to submit
1. `result_2b_<your name>.json`
2. a screen recording, in one take, that shows the terminals, all the sliders with their values, and the whole test run.

## If something goes wrong
| Problem | What to do |
|---|---|
| `Package 'rescue_sim' not found` | Run `source ~/wintercamp_26_ros2/env.sh` in that terminal |
| The tuner says there is no data from the simulator | Check terminal 1; press Ctrl+C there and start it again |
| The 3-D window does not open | Press Ctrl+C in terminal 1 and start it again |
| The drone behaves strangely, as if two controllers are fighting | Close all terminals, run `pkill -f rescue_sim`, and start again |
| `git pull` complains about local changes | Run `git status` and ask a mentor |
