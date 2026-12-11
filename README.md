# Week 2: ROS 2 - Aeromodelling Club IIT BHU

An earthquake has hit a town. A drone must (1) find the survivors in a photo, (2) learn to hold
itself steady, and (3) fly a rescue mission. MuJoCo physics + ROS 2 Humble, Ubuntu 22.04, no GPU needed.

## Setup (students)
    git clone https://github.com/aero-modelling-iitbhu/wintercamp_26_ros2.git
    cd wintercamp_26_ros2
    bash setup.sh
    python3 set_name.py
Then, in every terminal you use: `source env.sh` (from the repo folder).

## Tasks
| Task | Where | Run |
|---|---|---|
| 1 Find the survivors (OpenCV) | `tasks/task1/task1.py` | `cd tasks/task1 && python3 check_task1.py` |
| 2a Altitude PID (tune only) | provided `tasks/task2/pid_controller.py` | `cd tasks/task2 && python3 task2a.py --stage 1` |
| 2b X, Y and Z PID (tune only) | same provided controller | `python3 task2b.py --stage 1` |
| 3 (bonus) Rescue run | `tasks/task3/` | `cd tasks/task3 && python3 task3.py --level 1` |
| 3b (bonus) Live rescue in ROS 2 | `tasks/task3b/` | 3 terminals: `sim_node -p task:=3b`, `controller_node -p task:=3b`, `python3 tasks/task3b/mission_node.py` |

Live tuning with sliders and plots (ROS 2). Open three terminals; in each run `source ~/wintercamp_26_ros2/env.sh` first (use your clone's path).
The PID controller is provided; students only tune it. Use (replace `2a` with `2b` for Task 2b):

    ros2 run rescue_sim sim_node --ros-args -p task:=2a -p viewer:=true     # terminal 1: simulator + 3-D window
    ros2 run rescue_sim controller_node --ros-args -p task:=2a              # terminal 2: runs the PID controller
    ros2 run rescue_sim tuner --ros-args -p task:=2a                        # terminal 3: sliders + plots

Press **Practice (fixed target)**, move the sliders, watch; **Restart** puts the drone back. No gains file to edit.
Practice mode starts on the ground and is the textbook drone (no lag, delay, drag or battery sag): P alone keeps swinging, each bit of D damps
it a little more, and the target never moves. **TEST run** is the real challenge (lag, noise, sag, package
drop / gusts) and writes the result file. Gains from practice may need a little adjusting there.
Tasks: `2a` altitude | `2b` position hold with two wind gusts (a test run that does not crash saves your gains for Task 3).
In `2b` there are separate sliders for X, Y and Z and one graph of the error (target - position) of all three. In 2b
practice the helper holds any axis whose Kp is still 0, so students can tune one axis at a time.
One-command alternative: `ros2 launch rescue_sim rescue.launch.py task:=2a`.

Grid convention (everywhere): columns A-L left to right, rows 1-12 top to bottom, e.g. `E4`.

## Layout
    rescue_core/   pure-Python library: arena generator + renderer, MuJoCo drone, scenarios, scoring
    ros_ws/src/    rescue_msgs (messages), rescue_sim (sim_node, controller_node, tuner GUI, launch)
    tasks/         student boilerplate and checkers
    mentor/        reference solutions, hidden-image/hidden-seed scoring, leaderboard (NOT for students)

## What students send
Run `python3 set_name.py` once. A finished graded run writes a result file with the student's name.
**Where the file is saved depends on the task:**

| Task | Result file | Where to find it |
|---|---|---|
| 1 | `result_1_<name>.json` | `~/wintercamp_26_ros2/results/` |
| 2a (TEST run in the tuner) | `result_2a_<name>.json` | `~/wintercamp_26_ros2/` |
| 2b (TEST run in the tuner) | `result_2b_<name>.json` | `~/wintercamp_26_ros2/` |
| 3 | `result_3_<name>.json` | `~/wintercamp_26_ros2/results/` |
| 3b | `result_3b_<name>.json` | `~/wintercamp_26_ros2/` |

(Use your clone's path. Terminal 1 also prints where it saved the file.)
Students send you: the result file(s), their code for Tasks 1 and 3 (`task1.py`, `mission.py` + `saved_gains.json`), and a screen
recording for Tasks 2 and 3. Task 1 needs no recording. Task 2 is tuning only, so no code is needed there.
Result files hold measurements (found/missed survivors, overshoot, settling time, steady-state error,
bronze/silver/gold criteria met, and for Task 2 the gains and tuning time). Tasks 1 and 3 are graded by hand.

## Mentors
    python3 mentor/make_task1_assets.py --hidden        # practice images + hidden image (mentor/private/, keep private)
    python3 mentor/results_table.py submitted/ > table.csv                 # all students' measurements in one table
    python3 mentor/verify_result.py result_2a_NAME.json tasks/task2/pid_controller.py   # checksum + deterministic re-run
    python3 mentor/run_task1_hidden.py NAME/task1.py                       # what their code finds on the hidden image
    python3 mentor/run_task2_reference.py 2a|2b tasks/task2/pid_controller.py NAME/gains_2x.json   # fly gains on a hidden noise seed
A result file has a checksum, but students can read the code, so it only catches casual edits. `verify_result.py`
re-runs the recorded gains. Command-line runs reproduce exactly; live tuner runs differ slightly (ROS timing).
The screen recording is the second check. Change `HIDDEN_SEED` / `RESCUE_HIDDEN_SEED` / `RESCUE_NOISE_SEED` before the camp.

## Flight model (for mentors)
The drone has a built-in attitude stabiliser (angle mode): roll/pitch commands (1000-2000, 1500 neutral)
are angle setpoints and throttle is thrust. Students tune only the position loops. Positive output always
moves the drone in the positive axis direction. Imperfections: 0.1 s motor lag, 0.06 s sensor delay, noise,
battery sag (-8% thrust over 150 s), a 0.10 kg package drop (2a), two wind gusts (2b). Targets are fixed.
Sliders and gains files use tuning units: the controller gets ki = 0.4 x slider and kd = 0.25 x slider, so I and D
are gentle to tune (`GAIN_SCALE` in `rescue_core/control.py`).
Constant disturbances (weak motors in 2a, a side breeze in 2b) leave an offset that P and D cannot remove: I is needed.
Closing the 3-D window or the tuner window ends all three programs.
Task 2a TEST runs use extra motor lag and sensor delay (`TEST_DELAY` in `rescue_core/scenarios.py`). Task 2b is kept
easier: normal delay, and bronze needs 10 s of steady hover. X, Y and Z each have
their own limits (`rescue_core/scoring.py`).

Task 2 score (mentors): result files record the final gains and the time spent tuning. A script in the private
`mentor/` folder scores them against the required gains, which are deliberately not in this repository.

## Task 3b (bonus)
ROS 2 concepts for the whole week: `tasks/ROS2_BASICS.md`.
Live version of Task 3 over ROS 2 topics. The student writes only `tasks/task3b/mission_node.py` (3 TODO blocks: publisher and
subscriber, `send_waypoint`, the state machine). It reuses their own Task 1 `find_survivors`, Task 3 `plan_order` and
`plan_route`, and Task 2b gains (found automatically by `controller_node -p task:=3b`). Everyone flies the same arena
(`ARENA_3B_SEED` in `rescue_core/live_mission.py`, different from Task 3's); the judge runs inside `sim_node`, which writes
`result_3b_<name>.json`. `-p level:=5` limits the battery (120 units); `-p truth:=true` on the node gives the survivors (recorded
in the result). Mentors: `mentor/reference_mission_node.py` (built by `mentor/make_reference_node.py`) is the solved file;
mark on a hidden arena with `-p seed:=<n> -p hazy:=true -p level:=5` on `sim_node`.

## Task 3 (bonus)
Uses the student's Task 2b gains automatically (each test run that does not crash saves
`tasks/task3/saved_gains.json`; bronze is not required). Students edit `tasks/task3/mission.py`
(`plan_order`, `plan_route`, `mission(api)`) and run `python3 task3.py --level 1..5`. Levels 1-4 use a roomy battery;
level 5 uses the tight limit. Mentors: `mentor/run_task3.py mission.py pid_controller.py saved_gains.json` re-runs a
submission on a hidden arena; `results_table.py` includes the Task 3 columns.

## Status
Done and tested in an Ubuntu 22.04 + ROS 2 Humble container: arena generator, Task 1 + checker,
MuJoCo drone, Task 2a/2b (headless and live ROS 2), measurements, result files, mentor scripts. Club logo is in.
Task 3 (bonus mission on the student's own 2b gains, levels 1-5) is built and verified with the reference mission
(`mentor/reference_mission.py`: 7/7, critical first, no no-fly entries, ~10% battery left at level 5).
Not done / not tested (no worksheets or quiz: dropped on purpose): the tuner GUI and 3-D viewer on a real screen, `setup.sh` and the pinned OpenCV version on a clean laptop and on an
ARM64 VM, spinning rotors.
