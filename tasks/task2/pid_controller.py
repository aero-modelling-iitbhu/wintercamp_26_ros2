"""
PID CONTROLLER                          Aeromodelling Club IIT BHU

You write this ONE class.  Task 2a uses it for altitude (z).  Task 2b reuses
the same class for x and y (each axis gets its own gains).

How the drone is commanded:  the sim adds your output to 1500 (neutral).
    z : output  > 0  -> more thrust -> drone climbs
    x : output  > 0  -> drone accelerates toward +x
    y : output  > 0  -> drone accelerates toward +y
(No sign tricks: positive output always moves the drone in the positive direction.)

THE THREE TERMS
   error = target - measured
   P  (proportional): push in proportion to how far away you are.
   I  (integral):     add up the error over time - remembers a constant push
                       (a heavier drone, a drained battery, a steady wind).
   D  (derivative):   react to how FAST the error changes - the "brake".

Write the three TODOs, then tune with the tuner (see README).
"""


class PIDController:
    def __init__(self):
        # Gains are set for you by the tuner / gains file.  Don't hard-code them here.
        self.kp = 0.0
        self.ki = 0.0
        self.kd = 0.0

        self.integral = 0.0          # running sum of error * dt
        self.prev_error = None       # error from the previous tick
        self.integral_limit = 150.0  # TODO 2 uses this (see below)

        self.last_terms = (0.0, 0.0, 0.0)   # (P, I, D) contributions - shown in the plots

    def reset(self):
        self.integral = 0.0
        self.prev_error = None

    def update(self, target, measured, dt):
        """Called 50 times per second.  Return the control output (rc units)."""
        error = target - measured

        # TODO 1 - P term:   p = kp * error
        p = 0.0

        # TODO 2 - I term:   add error*dt to self.integral, then  i = ki * self.integral.
        #   WATCH OUT for "integral windup": if the error stays large for a while (for
        #   example while climbing from the ground) the integral grows huge and causes a
        #   big overshoot later.  Clamp self.integral so that ki*integral stays within
        #   +- self.integral_limit.   (Hint: if self.ki > 0, limit = integral_limit / ki.)
        i = 0.0

        # TODO 3 - D term:   d = kd * (error - prev_error) / dt.
        #   On the very first call prev_error is None - treat the derivative as 0.
        #   Don't forget to store prev_error for the next call!
        #   Later (worksheet): the sensor is noisy and D amplifies noise.  How could
        #   you smooth it?  (Hint: blend the new derivative with the previous one.)
        d = 0.0

        self.last_terms = (p, i, d)
        return p + i + d
