# PID Control: What You Need for Task 2

**Aeromodelling Club, IIT BHU: Drone Rescue Camp**

This sheet teaches the ideas behind [Task 2a](TASK_2A.md) and [Task 2b](TASK_2B.md). You need no earlier control
theory.

---

## 1. The problem
You want the drone at **1.5 m**. A sensor tells you where it **is**. Fifty times every second you must decide how hard
to push.

        target ──► (−) ──► CONTROLLER ──► motors ──► drone ──┐
                    ▲                                        │
                    └──────────── sensor: where is it? ◄─────┘

This is **closed loop** control: you keep measuring and correcting. The opposite, **open loop**, means "give this much
throttle and hope". Open loop fails as soon as anything changes: weaker motors, a package, a gust of wind.

## 2. Words you will meet
| Word | Meaning |
|---|---|
| **setpoint** or **target** | where you want to be |
| **measurement** | where the sensor says you are |
| **error** | target − measurement |
| **output** | the correction the controller sends to the motors |
| **gain** | a number that decides how strongly a term reacts: Kp, Ki, Kd |
| **dt** | time between two updates: 0.02 s here |

For height: a **positive** error means the drone is **below** the target, so a positive output must give **more**
thrust.

---

## 3. P: proportional, "how far away am I?"

    P = Kp × error

The further away you are, the harder you push. It behaves like a **spring**.

- **Small Kp:** lazy. It may not reach the target, or not even lift off.
- **Large Kp:** quick and strong, but it arrives too fast, flies past, comes back, and swings.

**Why P alone swings:** at the target the error is zero, so P stops pushing. But the drone is still moving, so it
carries on past.

**Why P alone can stop short:** suppose the motors are weak and need an extra push just to hover. P only pushes when
there is an error. So the drone settles **below** the target, exactly where the P push makes up the shortfall. This gap
is the **steady-state error**. A larger Kp makes it smaller but never zero.

## 4. D: derivative, "how fast am I closing in?"

    D = Kd × (change in error ÷ dt)

D looks at speed. When you are rushing towards the target, the error is shrinking fast, so D pushes **against** you. It
behaves like a **brake**, or a shock absorber.

- **Too little Kd:** bouncing continues.
- **Right amount:** the drone arrives and stops.
- **Too much Kd:** slow and sluggish. With sensor noise and delay it can even become shaky.

D **cannot** remove the steady-state error: when the drone sits still, the error is not changing, so D is zero.

## 5. I: integral, "how long have I been wrong?"

    integral = integral + error × dt
    I = Ki × integral

I adds up the error over time. As long as any gap remains, the sum keeps growing and the push keeps increasing, until
the gap closes. It is the controller's **memory**.

- It fixes steady problems: weak motors, a package on board, a draining battery, a steady breeze.
- **Too small Ki:** the drone returns to the target very slowly.
- **Too large Ki:** it overshoots and wobbles slowly.

**Integral windup:** if the drone is held away from the target for a long time (for example while still on the ground),
the sum becomes huge and later causes a big overshoot. The cure is to **limit** how much the I term may push. The
controller you are given already does this.

## 6. All three together

    output = Kp × error  +  Ki × (sum of error × dt)  +  Kd × (rate of change of error)
             ─ present ─    ──────── past ────────       ─── where it is heading ───

---

## 7. Try it yourself in 40 lines
This is a toy drone that moves only up and down. It needs nothing but Python. Save it as `toy_pid.py` and run
`python3 toy_pid.py`. **Its gain numbers are not the slider numbers of the task**: only the behaviour carries over.

```python
KP, KI, KD = 4.0, 0.0, 0.0          # change these and run again

MASS, G, DT = 0.8, 9.81, 0.02
TARGET = 1.5
WEAK = 0.90                         # the motors give only 90 % of what we expect

z, speed = 0.0, 0.0                 # start on the ground, not moving
integral, previous_error = 0.0, None
highest = 0.0

for step in range(int(30 / DT) + 1):
    t = step * DT
    error = TARGET - z

    integral += error * DT
    if KI > 0:                                          # stop windup: limit the I push
        integral = max(-3 / KI, min(3 / KI, integral))
    rate = 0.0 if previous_error is None else (error - previous_error) / DT
    previous_error = error

    output = KP * error + KI * integral + KD * rate     # the PID controller

    thrust = max(0.0, WEAK * (MASS * G) + output)       # newtons
    if t >= 20:                                         # at 20 s a 100 g package lands on it
        weight = (MASS + 0.1) * G
        mass = MASS + 0.1
    else:
        weight, mass = MASS * G, MASS
    acceleration = (thrust - weight - 0.2 * speed) / mass
    speed += acceleration * DT
    z += speed * DT
    if z < 0:                                           # the floor
        z, speed = 0.0, 0.0
    highest = max(highest, z)

    if step % 50 == 0:                                  # print once per second
        print(f"t={t:4.0f} s   height={z:5.2f} m   " + "#" * int(z * 20))

print(f"highest point: {highest:.2f} m    final height: {z:.2f} m    target: {TARGET} m")
```

The row of `#` is a graph on its side: longer means higher.

### Experiments
| Run | KP | KI | KD | Look for |
|---|---|---|---|---|
| 1 | 4 | 0 | 0 | swinging, around a height **below** 1.5 m |
| 2 | 12 | 0 | 0 | faster swings, smaller gap |
| 3 | 4 | 0 | 3 | smooth, but stays below the target, and sinks more at 20 s |
| 4 | 4 | 2 | 3 | reaches the target and recovers from the package |
| 5 | 4 | 12 | 3 | too much I: overshoot and slow wobble |

Before each run, **write down what you expect**. Then compare.

---

## 8. Reading a response graph

| Term | Meaning | Mostly affected by |
|---|---|---|
| **rise time** | how quickly it first gets near the target | Kp |
| **overshoot** | how far it goes past, in percent of the step | Kp up, Kd down, Ki up |
| **oscillation** | swinging back and forth | too little Kd, or too much Kp |
| **settling time** | when it stays close to the target | all three |
| **steady-state error** | the gap that remains | Ki |
| **recovery time** | how long to return after a disturbance | Ki and Kp |

Task 2a shows **height** against time. Task 2b shows **error** against time for X, Y and Z, so there the goal is for
every line to reach **zero** and stay there.

---

## 9. How to tune
1. **All gains zero.**
2. **Raise Kp** until the drone moves firmly to the target and swings around it.
3. **Raise Kd** until the swinging dies out quickly.
4. **Raise Ki** until the remaining gap closes by itself in reasonable time.
5. **Fine tune**, one gain at a time.

Good habits:
- change **one** thing at a time,
- make big changes first (double or halve), small ones later,
- **write down** every set of gains and what happened,
- if it gets worse, go back to your last good set.

| Symptom | Try |
|---|---|
| does not lift, or is very lazy | more Kp |
| swings for a long time | more Kd, or less Kp |
| slow, creeping | less Kd |
| rests beside the target | more Ki |
| slow wobble after adding Ki | less Ki, or more Kd |
| fast shaking, or a crash with large gains | lower Kp and Kd |

---

## 10. Why the real thing is harder
| Effect | What it does to your controller |
|---|---|
| **delay** (sensor and motors) | you react to old information, so large gains start to oscillate |
| **noise** | D reacts strongly to jitter, so it is usually smoothed |
| **limits** | motors have a maximum; asking for more does nothing |
| **battery sag** | thrust slowly drops, and I must make up for it |
| **disturbances** | a package or a gust that you cannot predict |

This is why gains that look perfect in practice mode may need changing for the test run.

## 11. From one axis to three
A drone holds its position with **three separate controllers**:

| Axis | Output changes | Note |
|---|---|---|
| Z (height) | throttle | works against gravity |
| X | tilt forward or back | the drone must lean to move |
| Y | tilt left or right | the same |

Leaning to move sideways means a little less thrust points upwards, so the axes affect each other. Each needs its own
gains.

---

## 12. The controller you will be tuning
Open [pid_controller.py](pid_controller.py). It is the same idea as above, with two practical additions: a limit on the
I push, and smoothing on D. You do not need to change it.

## Read or watch more
- MATLAB Tech Talks, *Understanding PID Control* (videos by Brian Douglas). Start with
  [Part 1: What Is PID Control?](https://www.youtube.com/watch?v=aF_PLYw11K4). It builds the idea with very little maths.
  The [whole playlist](https://www.youtube.com/playlist?list=PLn8PRpmsu08pQBgjxYFXSsODEF3Jqmm-y) goes further.
- University of Michigan, *Control Tutorials: Introduction to PID Controller Design* (more mathematical)

Now go to [Task 2a](TASK_2A.md).
