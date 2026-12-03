"""
PID CONTROLLER                          Aeromodelling Club IIT BHU

This controller is PROVIDED and complete - you do not need to edit it.  Your job is to TUNE it.
Read it, though: it is only a few lines, and it is exactly what the three sliders control.

Task 2a uses it for altitude (z).  Task 2b uses the same class for x and y (each axis gets its own gains).

How the drone is commanded:  the sim adds the output to 1500 (neutral).
    z : output  > 0  -> more thrust -> drone climbs
    x : output  > 0  -> drone accelerates toward +x
    y : output  > 0  -> drone accelerates toward +y

THE THREE TERMS
   error = target - measured
   P  (proportional): push in proportion to how far away you are.
   I  (integral):     add up the error over time - remembers a constant push
                      (weak motors, a package on board, a drained battery, a steady wind).
   D  (derivative):   react to how FAST the error changes - the "brake".
"""


class PIDController:
    def __init__(self):
        # Gains are set by the tuner sliders / gains file.
        self.kp = 0.0
        self.ki = 0.0
        self.kd = 0.0
        self.integral_limit = 150.0  # the most the I term may push (stops "integral windup")
        self.reset()

    def reset(self):
        self.integral = 0.0          # running sum of error * dt
        self.prev_error = None       # error from the previous tick
        self.d_smooth = 0.0          # smoothed rate of change of the error
        self.last_terms = (0.0, 0.0, 0.0)

    def update(self, target, measured, dt):
        """Called 50 times per second.  Returns the control output (rc units)."""
        error = target - measured

        # P: proportional to the error now
        p = self.kp * error

        # I: the error added up over time, clamped so it cannot grow without limit
        self.integral += error * dt
        if self.ki > 0:
            limit = self.integral_limit / self.ki
            self.integral = max(-limit, min(limit, self.integral))
        i = self.ki * self.integral

        # D: how fast the error is changing (smoothed, because the sensor is a little noisy)
        rate = 0.0 if self.prev_error is None else (error - self.prev_error) / dt
        self.prev_error = error
        self.d_smooth += 0.3 * (rate - self.d_smooth)
        d = self.kd * self.d_smooth

        self.last_terms = (p, i, d)
        return p + i + d
