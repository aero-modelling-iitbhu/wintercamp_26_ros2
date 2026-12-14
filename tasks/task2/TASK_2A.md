# Task 2a: Hold the Height (Altitude PID)

**Aeromodelling Club, IIT BHU: Week 2: ROS 2**

> 🔴 **RECORD YOUR SCREEN: it is part of your submission.** Record your **TEST run**, with the terminals and slider values visible, in one take.
> Start recording **before** you start the run. A submission without the recording is incomplete.
> **Only the TEST run needs to be recorded.** You do not record your practice and tuning.

## The story
Your rescue drone must take off, hover steadily at **1.5 m**, and keep hovering when a **100 g medical package** is
put on it. Its motors are weaker than expected, its battery slowly drains, its sensor is a little noisy, and the motors
respond with a small delay. You write the controller that copes with all of this.

## What you will learn
By the end you should be able to explain, in your own words:
1. what **P**, **I** and **D** each do,
2. why P alone keeps the drone bouncing,
3. why P and D together stop the bouncing but still leave the drone **below the target**,
4. why **I** is needed to reach the target and to handle the package,
5. what goes wrong when each gain is too large.

## The idea in one minute
`error = target height - measured height`. Your controller turns this error into a throttle command, 50 times a second.

| Term | It reacts to | Think of it as |
|---|---|---|
| P | the error right now | a spring pulling towards the target |
| I | the error added up over time | a memory that keeps pushing until the error is gone |
| D | how fast the error is changing | a brake |

## Your job: tune, not code
The controller and all other code are **provided and working**. You do not edit any file. You only move the three
sliders (Kp, Ki, Kd) until the drone flies well, and you explain why your choices work. If you are curious, read
`tasks/task2/pid_controller.py` to see what the sliders control.

## Setup (do this once)
You need **Ubuntu 22.04** with **ROS 2 Humble** already installed. Open a terminal and run these one by one:

    sudo apt update
    sudo apt install -y git
    cd ~
    git clone https://github.com/aero-modelling-iitbhu/wintercamp_26_ros2.git
    cd wintercamp_26_ros2
    bash setup.sh                  # installs what is needed and builds the project; asks for your password
    python3 set_name.py            # type your full name: it goes into your result file

`setup.sh` takes a few minutes and needs an internet connection. At the end it should print `rescue_core OK`.

Check that everything is in place:

    source ~/wintercamp_26_ros2/env.sh
    ros2 pkg list | grep rescue    # should show rescue_msgs and rescue_sim

### Getting updates
If the mentors announce a change:

    cd ~/wintercamp_26_ros2
    git pull
    cd ros_ws && source /opt/ros/humble/setup.bash && colcon build && cd ..

## Step 1: start the simulator
Open **three terminals**. In each one first run:

    source ~/wintercamp_26_ros2/env.sh

Then one command per terminal:

    ros2 run rescue_sim sim_node --ros-args -p task:=2a -p viewer:=true     # 1: simulator and 3-D window
    ros2 run rescue_sim controller_node --ros-args -p task:=2a              # 2: the PID controller
    ros2 run rescue_sim tuner --ros-args -p task:=2a                        # 3: sliders and graph

Closing the 3-D window or the tuner window ends all three programs.

## Step 2: practise and tune
Press **Practice (fixed target)**. The drone starts on the ground. **Restart** begins the flight again.
Practice mode removes the delay, noise and battery drain so you can see each term clearly. The motors are still weak.
No result file is written.

**The test drone is harder to fly than the practice drone:** its motors and sensor react later. Gains that are very
large may look fine in practice and wobble in the test.

On the graph the line is drawn from left to right and the whole flight stays visible until you start a new one. When the
line reaches the right edge, the time axis gets wider.

Before each change, say what you **expect** to happen. Change one slider at a time.

| Stage | Do this | Watch for |
|---|---|---|
| 1: P only | Try a small Kp, then larger ones | Does it keep swinging? Around which height? |
| 2: P + D | Keep Kp, raise Kd slowly | The swing dies away. Does it reach 1.5 m? |
| 3: P + I + D | Raise Ki slowly | The gap to the target closes |
| Package | Press **Add / remove 100 g package** | How far does it sag? How fast does it recover? |

### How to adjust each gain
Tune in this order: **Kp, then Kd, then Ki.**

**Kp (the spring)**
1. Start small and raise it in steps.
2. Raise it until the drone lifts well and swings around a height not far below the target.
3. Too small: it is lazy, stays far below, or does not lift. Too large: it swings wildly.

**Kd (the brake)**
1. Keep your Kp and raise Kd in steps.
2. Raise it until the swinging dies out quickly and the drone barely overshoots.
3. Too small: it keeps bouncing. Too large: it creeps up slowly and feels sluggish.
4. Kd will **not** close the gap below the target. That is expected.

**Ki (the memory)**
1. Keep Kp and Kd, switch to stage 3 and raise Ki in small steps.
2. Ki must be **high enough that the drone comes back to the target by itself**: after take-off, and again after the
   package lands, without you touching any slider.
3. Check it with the package button. The drone will sag; it should climb back to 1.5 m on its own. If it stays low or
   crawls back very slowly, Ki is too small. Raise it a little and try again.
4. Too large: it overshoots and wobbles slowly. Lower Ki a little, or add some Kd.
5. Ki high enough to come back, but no higher than needed.

Once your gains are set, **leave them alone**. A good controller handles the package without help.

### Quick fixes
| If you see | Try |
|---|---|
| It never lifts, or stays far below | more Kp (and I in stage 3) |
| It bounces for a long time | more Kd |
| It is slow and sluggish | less Kd |
| It stays a little below the target | more Ki (stage 3) |
| It overshoots or wobbles slowly after adding Ki | less Ki, or a bit more Kd |

## Step 3: the test run
Record **only this run**. Tune first without recording, and **write down your Kp, Ki and Kd**. The sliders start at zero
whenever the tuner is opened, so before the test run set them to your chosen values.

Set your final gains, select **stage 3**, start your screen recording, press **TEST run**, and **do not touch the
sliders** until it finishes. The test lasts **60 seconds**; the package lands on the drone at **35 s**.
When it ends, a result file `result_2a_<your name>.json` is written in the project folder,
`~/wintercamp_26_ros2` (**not** in `results/`).

**The key requirement:** when the package lands, the drone must return to the target height **automatically**.

## Hints: watch the first terminal
**You get your hints in terminal 1** (the one running `sim_node`). When a **test run** finishes, it prints lines starting
with `->` that tell you in plain words what went wrong and what to try, for example that the drone overshot (look at Kd),
that it stayed off target (that is the job of I), or that it recovered too slowly from the package.
It also tells you where your result file was saved.

**During practice** you also get hints there: leave the sliders still for about 10 seconds and a line starting with
`hint` describes what the drone is doing. It asks you a question; finding the answer is your job.

After each test run: read the hints, change **one** slider, and run again.

## Targets to aim for
| Measurement | Meaning | Target |
|---|---|---|
| Crash | | none |
| Overshoot | how far it shoots above 1.5 m on take-off | under 12 % |
| Settling time | when it stays within 10 cm of 1.5 m | within 6 s |
| Steady error | average gap just before the package | under 2 cm |
| Package recovery | time to get back within 10 cm | within 10 s |

## How you are scored
Your marks depend on **how close your Kp, Ki and Kd are to the required values**. The mentors know the gains that fly this drone
best; you have to find them.

**Tuning time does not change your marks.** It is used only as a **tie-breaker**: if two students have the same score,
the one who tuned in less time is ranked higher. The clock starts when you first press **Practice** and runs while the
simulator is open, until you press **TEST run** for the result you submit.

So tune with a plan: change one slider at a time and read the hints. Your result file keeps a record of every test run (the gains you tried and what happened) and marks your best one, so do not delete it.

## What to submit
1. `result_2a_<your name>.json`
2. a screen recording, in one take, that shows the terminals, the sliders with their values, and the whole test run.

## If something goes wrong
| Problem | What to do |
|---|---|
| `Package 'rescue_sim' not found` | Run `source ~/wintercamp_26_ros2/env.sh` in that terminal |
| `ros_ws is not built yet` | Run `bash setup.sh` again and read the first error |
| The tuner says there is no data from the simulator | Check terminal 1; press Ctrl+C there and start it again |
| The 3-D window does not open | Press Ctrl+C in terminal 1 and start it again |
| The drone behaves strangely, as if two controllers are fighting | Close all terminals, run `pkill -f rescue_sim`, and start again |
| `git pull` complains about local changes | Run `git status` and ask a mentor |
